"""用模拟群聊来源和假模型验收双 Bot 的消费、同名 Agent、记忆与重启隔离。"""

import asyncio
import json
import sqlite3
import tomllib
from collections.abc import Callable
from io import StringIO
from pathlib import Path
from typing import Any, cast

import pytest
import tomli_w
from aurora_bot.backup import backup_bot, restore_bot
from aurora_bot.bots import BotRecord, create_bot, load_bot
from aurora_bot.cadence.state import CHECKPOINT
from aurora_bot.cadence.timing import CadenceTiming
from aurora_bot.runtime import AUTONOMY_TRACE, MESSAGES
from aurora_control import ExecutionRequest
from aurora_core import Id
from aurora_core.discovery import Plugin
from aurora_core.registry import RegistryEntry
from aurora_host import Host, read_assembly
from aurora_memory.store import MemoryStore
from aurora_model import ChatRequest
from aurora_model.registry import ADAPTERS, ModelAdapter
from aurora_model.testing import FakeModel, FakeReply
from aurora_world import SOURCES, SourceInstance, SourceSpec

from tests.fixtures.bot import json_content

pytestmark = pytest.mark.usefixtures("bot_home")

FULL_ASSEMBLY = Path(__file__).resolve().parents[1] / "fixtures/full.toml"
PLUGIN = "dev.botiso"
CHAT = Id("dev.botiso:adapters/chat")
EMBEDDING = Id("dev.botiso:adapters/embedding")
CHOICE = Id("dev.botiso:adapters/choice")
SOURCE = Id("dev.botiso:sources/group")


class ManualClock:
    """可推进时间并唤醒 cadence 与计划等待任务，不依赖真实睡眠。"""

    def __init__(self) -> None:
        self.now = 1000.0
        self.waiters: list[tuple[float, asyncio.Future[None]]] = []
        self.timing = CadenceTiming(lambda: self.now, self.sleep, lambda low, high: low, lambda: self.now)

    def sleep(self, delay: float) -> asyncio.Future[None]:
        timer = asyncio.get_running_loop().create_future()
        item = (self.now + delay, timer)
        self.waiters.append(item)
        timer.add_done_callback(lambda _: self.waiters.remove(item) if item in self.waiters else None)
        return timer

    def advance(self, seconds: float) -> None:
        self.now += seconds
        for due, timer in list(self.waiters):
            if due <= self.now and not timer.done():
                timer.set_result(None)


class GroupChat:
    """多个 Bot 各自订阅的同一模拟群聊，向每个活跃订阅者投递相同消息。"""

    def __init__(self) -> None:
        self.subscribers: list = []

    def subscribe(self, emit) -> None:
        self.subscribers.append(emit)

    def unsubscribe(self, emit) -> None:
        if emit in self.subscribers:
            self.subscribers.remove(emit)

    def publish(self, message_id: str, payload: dict) -> None:
        assert self.subscribers
        for emit in list(self.subscribers):
            emit(message_id=message_id, payload=payload)


class ChoiceStub:
    def __init__(self) -> None:
        self.values: list[str] = []
        self.requests: list[dict] = []

    async def choose(self, request: dict) -> str:
        self.requests.append(json.loads(json.dumps(request, ensure_ascii=False)))
        return self.values.pop(0) if self.values else "observe"

    async def aclose(self) -> None:
        pass


class FakeEmbedding:
    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    async def aclose(self) -> None:
        pass


def write_toml(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tomli_w.dumps(value), encoding="utf-8")


async def until(predicate) -> None:
    async with asyncio.timeout(3):
        while not predicate():
            await asyncio.sleep(0)


def latest_user_text(request: ChatRequest) -> str:
    for message in reversed(request["messages"]):
        if message["role"] == "user":
            content = message["content"]
            return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    return ""


def rows(path: Path, query: str) -> list[tuple]:
    with sqlite3.connect(path) as database:
        return database.execute(query).fetchall()


class BotNode:
    """封装一个 Bot 数据目录上的完整装配、假模型与可控时钟。"""

    def __init__(
        self,
        record: BotRecord,
        chat: GroupChat,
        workspace_root: Path,
        *,
        clock: ManualClock | None = None,
        configure: bool = True,
    ) -> None:
        self.record, self.root, self.chat = record, record.root, chat
        self.workspace_root = workspace_root
        self.clock = clock or ManualClock()
        self.models: list[FakeModel] = []
        self.choices = ChoiceStub()
        self.embedding = FakeEmbedding()
        self.respond: Callable[[ChatRequest], FakeReply] = lambda _request: FakeReply(("ok",))
        self.host: Host | None = None
        self.stopped = True
        if configure:
            self._configure()

    def _configure(self) -> None:
        document = tomllib.loads(FULL_ASSEMBLY.read_text(encoding="utf-8"))
        document["plugins"].append(PLUGIN)
        config = self.root / "config"
        write_toml(config / "assembly.toml", document)
        write_toml(
            config / "org.aurora.model/profiles.toml",
            {
                "primary": {"adapter": str(CHAT), "model": "fake"},
                "embedding": {"adapter": str(EMBEDDING), "model": "fake"},
                "decision": {"adapter": str(CHOICE), "model": "fake"},
            },
        )
        write_toml(
            config / "org.aurora.model/bindings.toml",
            {"reasoning": "primary", "cadence": "decision"},
        )
        write_toml(config / "org.aurora.mcp/plugin.config.toml", {"schema_version": 2, "servers": {}})
        write_toml(
            config / "org.aurora.world/plugin.config.toml",
            {"sources": [{"source": str(SOURCE), "source_id": "group"}]},
        )
        write_toml(
            config / "org.aurora.bot/cadence.toml",
            {"decision": {"active_seconds": 5.0, "idle_seconds": 60.0}},
        )

    def _plugin(self) -> Plugin:
        async def create_chat(config, *, api_key=None):
            model = FakeModel(lambda request: self.respond(request))
            self.models.append(model)
            return model

        async def create_embedding(config, *, api_key=None):
            return self.embedding

        async def create_choice(config, *, api_key=None):
            return self.choices

        chat = self.chat

        async def create_source(*, source_id, emit, config, resources):
            async def start() -> None:
                chat.subscribe(emit)

            async def stop() -> None:
                chat.unsubscribe(emit)

            async def close() -> None:
                chat.unsubscribe(emit)

            return SourceInstance(start, stop, close)

        return Plugin(
            PLUGIN,
            (
                RegistryEntry(CHAT, "adapter", ModelAdapter("chat", create_chat), PLUGIN, register_to=ADAPTERS),
                RegistryEntry(
                    EMBEDDING,
                    "adapter",
                    ModelAdapter("embedding", create_embedding),
                    PLUGIN,
                    register_to=ADAPTERS,
                ),
                RegistryEntry(CHOICE, "adapter", ModelAdapter("choice", create_choice), PLUGIN, register_to=ADAPTERS),
                RegistryEntry(SOURCE, "source", SourceSpec(create_source), PLUGIN, register_to=SOURCES),
            ),
        )

    async def start(self) -> None:
        self.host = Host.create(
            read_assembly(self.root / "config/assembly.toml"),
            (self._plugin(),),
            self.root,
            workspace_root=self.workspace_root,
        )
        self.host.graph.instances["cadence"].instance._timing = self.clock.timing
        control = self.host.graph.instances["control"].instance
        control.now = self.clock.timing.now
        control.sleep = self.clock.sleep
        self.stopped = False
        await self.host.start()

    async def stop(self) -> None:
        if self.host is not None and not self.stopped:
            await self.host.stop()
            self.stopped = True

    @property
    def runtime(self):
        assert self.host is not None
        return self.host.graph.instances["runtime"].instance.runtime

    @property
    def records(self):
        assert self.host is not None
        return self.host.graph.instances["records"].instance

    @property
    def memory(self):
        assert self.host is not None
        return self.host.graph.instances["memory"].instance

    @property
    def control(self):
        assert self.host is not None
        return self.host.graph.instances["control"].instance

    def checkpoint(self) -> dict:
        assert self.host is not None
        try:
            return cast(dict, self.host.ctx.get(CHECKPOINT, location={"instance_id": "main"}))
        except KeyError as error:
            raise AssertionError("cadence 尚未写入消费状态") from error

    def trace(self) -> list[dict]:
        assert self.host is not None
        value = cast(dict, self.host.ctx.get(AUTONOMY_TRACE, location={"instance_id": "main"}))
        return value["entries"]

    def model_requests(self) -> str:
        return json.dumps([model.requests for model in self.models], ensure_ascii=False)

    async def advance(self, seconds: float = 100.0) -> None:
        await until(lambda: bool(self.clock.waiters))
        self.clock.advance(seconds)

    async def wait_settled(self, receipts: int) -> None:
        await until(lambda: len(self.checkpoint()["receipts"]) == receipts and self.runtime.current is None)

    def memory_rows(self) -> list[tuple]:
        return rows(
            self.root / "namespaces/ns-org.aurora.memory/memory.sqlite3",
            "SELECT owner, memory_id, text FROM memories",
        )

    def event_rows(self) -> list[tuple]:
        return rows(
            self.root / "namespaces/ns-org.aurora.world/events.sqlite3",
            "SELECT message_id FROM events ORDER BY sequence",
        )


def create_node(data_root: Path, name: str, chat: GroupChat, workspace_root: Path) -> BotNode:
    record = create_bot(data_root, name, preset="simple", output=StringIO())
    return BotNode(record, chat, workspace_root)


def test_two_bots_share_event_source_with_independent_consumption_and_wakeup(tmp_path):
    private = "Bob 到期后写入的私有记忆"

    async def scenario():
        data, chat = tmp_path / "data", GroupChat()
        alice = create_node(data, "Alice", chat, tmp_path)
        bob = create_node(data, "Bob", chat, tmp_path)
        alice.choices.values = ["observe", "attend_events"]
        bob.choices.values = ["attend_events", "attend_events"]
        alice.respond = lambda _request: FakeReply(("Alice 已处理第一条",))

        def bob_respond(request: ChatRequest) -> FakeReply:
            current = latest_user_text(request)
            if "planned_wakeup" in current:
                return FakeReply(
                    tool_calls=(
                        {"id": "verify", "name": "bot_status", "arguments": {}},
                        {
                            "id": "remember-wake",
                            "name": "memory_write",
                            "arguments": {
                                "memory_id": "follow-up",
                                "expected_revision": "",
                                "text": private,
                                "source": "群聊计划验收",
                            },
                        },
                        {"id": "finish-wake", "name": "bot_finish", "arguments": {}},
                    )
                )
            if "cadence_decision" in current:
                if "第一条群消息" in current:
                    return FakeReply(
                        tool_calls=(
                            {
                                "id": "wake",
                                "name": "wake_schedule",
                                "arguments": {
                                    "wake_id": "follow-up",
                                    "expected_revision": 0,
                                    "text": "回来继续回复群消息",
                                    "delay_seconds": 500,
                                },
                            },
                            {"id": "finish", "name": "bot_finish", "arguments": {}},
                        )
                    )
                return FakeReply(("Bob 已处理第二条",))
            return FakeReply(("ok",))

        bob.respond = bob_respond
        await alice.start()
        await bob.start()
        try:
            chat.publish("m1", {"kind": "chat", "text": "第一条群消息"})
            assert len(chat.subscribers) == 2
            assert [record.message_id for record in alice.records.read()] == ["m1"]
            assert [record.message_id for record in bob.records.read()] == ["m1"]

            await alice.advance()
            await until(lambda: alice.checkpoint()["observation"] is not None)
            silent = next(item for item in alice.trace() if item["id"] == alice.checkpoint()["observation"]["id"])
            assert silent["choice"] == "observe" and silent["disposition"] == "observed"
            event = alice.records.read()[0]
            assert any(
                reference["kind"] == "world_event"
                and reference.get("record_id") == event.record_id
                and reference.get("journal_id") == event.position.journal_id
                for reference in silent["references"]
            )
            assert silent["admissions"] == silent["wakes"] == silent["actions"] == []
            assert "receipt" not in silent
            assert alice.checkpoint()["receipts"] == [] and alice.checkpoint()["event_position"] is None
            assert all(not model.requests for model in alice.models)

            await alice.advance()
            await alice.wait_settled(1)
            alice_state = alice.checkpoint()
            assert alice_state["position"]["sequence"] == 1
            assert alice_state["event_position"]["sequence"] == 1
            assert "第一条群消息" in alice.model_requests()
            bob_state = bob.checkpoint()
            assert bob_state["position"] is None and bob_state["event_position"] is None
            assert bob_state["receipts"] == []

            alice.control.execute("autonomy", {"paused": True}, ExecutionRequest("pause"), "pause")
            assert alice.control.state()["paused"] is True

            await bob.advance()
            await bob.wait_settled(1)
            bob_state = bob.checkpoint()
            assert bob_state["event_position"]["sequence"] == 1
            assert bob.control.state()["wakes"][0]["status"] == "scheduled"
            assert "第一条群消息" in bob.model_requests()
            receipt = bob_state["receipts"][-1]
            submitted = next(item for item in bob.trace() if item["id"] == receipt["decision"]["id"])
            assert submitted["choice"] == "attend_events" and submitted["disposition"] == "submitted"
            assert submitted["receipt"] == {key: receipt[key] for key in ("guidance_id", "sequence", "run_id")}
            assert {**submitted["receipt"], "shared": False} in submitted["admissions"]
            assert any(item["wake_id"] == "follow-up" and item["status"] == "scheduled" for item in submitted["wakes"])

            chat.publish("m2", {"kind": "chat", "text": "第二条群消息"})
            await until(lambda: len(alice.records.read()) == 2 and len(bob.records.read()) == 2)
            alice.clock.advance(100)
            await asyncio.sleep(0)
            assert alice.checkpoint() == alice_state
            assert len(alice.choices.requests) == 2

            await bob.advance()
            await bob.wait_settled(2)
            bob_state = bob.checkpoint()
            assert bob_state["position"]["sequence"] == 2
            assert bob_state["event_position"]["sequence"] == 2
            assert alice.checkpoint() == alice_state
            assert "第二条群消息" in bob.model_requests()

            await bob.advance(500)
            await until(
                lambda: bob.control.state()["wakes"][0]["status"] == "submitted" and bob.runtime.current is None
            )
            assert "planned_wakeup" in bob.model_requests()
            assert "planned_wakeup" not in alice.model_requests()
            assert alice.checkpoint() == alice_state
            wake = bob.control.state()["wakes"][0]
            history = bob.trace()
            origin = next(entry for entry in history if entry["id"] == submitted["id"])
            assert origin["receipt"] == submitted["receipt"]
            traced_wake = next(
                item for item in origin["wakes"] if item["wake_id"] == "follow-up" and item["status"] == "submitted"
            )
            assert traced_wake["revision"] == wake["revision"]
            assert traced_wake["due_at"] == wake["due_at"]
            assert traced_wake["run_id"] == wake["writer"]["run_id"] == receipt["run_id"]
            assert traced_wake["call_id"] == wake["writer"]["call_id"]
            assert traced_wake["receipt"] == wake["receipt"]
            wake_run = traced_wake["receipt"]["run_id"]
            admission = next(
                item for item in origin["admissions"] if item["guidance_id"] == traced_wake["receipt"]["guidance_id"]
            )
            assert {key: admission[key] for key in ("guidance_id", "sequence", "run_id")} == traced_wake["receipt"]
            actions = [item for item in origin["actions"] if item["run_id"] == wake_run]
            other_entries = [entry for entry in history if entry["id"] != origin["id"]]
            assert not any(wake["wake_id"] == "follow-up" for entry in other_entries for wake in entry["wakes"])
            assert not any(
                item["run_id"] == wake_run
                for entry in other_entries
                for name in ("admissions", "actions")
                for item in entry[name]
            )
            assert {item["name"] for item in actions} >= {"bot_status", "memory_write"}
            assert bob.host is not None
            evidence = bob.host.graph.instances["actions"].instance
            for action in actions:
                recorded = json.loads(evidence.read(action["run_id"], action["call_id"])["text"])
                assert recorded["instance_id"] == "main"
                for key in ("run_id", "turn_id", "call_id", "name", "outcome"):
                    assert action[key] == recorded[key]
            memory_action = next(item for item in actions if item["name"] == "memory_write")
            assert memory_action["outcome"] == "completed"
            memory = bob.memory.store.read(memory_action["memory"]["memory_id"])
            assert memory_action["memory"] == {key: memory[key] for key in ("memory_id", "revision")}
            assert memory["text"] == private
            assert bob.memory_rows() == [("main", "follow-up", private)]
            assert alice.memory_rows() == []
            alice_history = alice.trace()
            assert next(item for item in alice_history if item["id"] == silent["id"]) == silent
            assert not any(action.get("memory") for entry in alice_history for action in entry["actions"])
            assert origin["id"] not in {entry["id"] for entry in alice_history}
            assert not any(wake["wake_id"] == "follow-up" for entry in alice_history for wake in entry["wakes"])
            assert not any(
                item["run_id"] in {receipt["run_id"], wake_run}
                for entry in alice_history
                for name in ("admissions", "actions")
                for item in entry[name]
            )
            encoded = json.dumps([alice_history, history], ensure_ascii=False)
            for body in (private, "第一条群消息", "第二条群消息", "回来继续回复群消息", "群聊计划验收"):
                assert body not in encoded
            assert private not in alice.model_requests()

            await alice.stop()
            await bob.stop()
            alice = BotNode(alice.record, chat, tmp_path, clock=alice.clock, configure=False)
            bob = BotNode(bob.record, chat, tmp_path, clock=bob.clock, configure=False)
            await alice.start()
            await bob.start()
            assert alice.trace()[: len(alice_history)] == alice_history
            assert bob.trace()[: len(history)] == history
            assert bob.memory.store.read(memory["memory_id"]) == memory
            assert alice.memory_rows() == []
            assert all(not model.requests for node in (alice, bob) for model in node.models)
        finally:
            await alice.stop()
            await bob.stop()
        assert alice.event_rows() == [("m1",), ("m2",)]
        assert bob.event_rows() == [("m1",), ("m2",)]

    asyncio.run(scenario())


def test_same_main_agent_keeps_private_memory_and_world_data_per_bot(tmp_path):
    private = "Alice 的私有代号是 Aurora-77"

    async def scenario():
        data, chat = tmp_path / "data", GroupChat()
        alice = create_node(data, "Alice", chat, tmp_path)
        bob = create_node(data, "Bob", chat, tmp_path)
        observations = []

        def alice_respond(request: ChatRequest) -> FakeReply:
            if not any(message["role"] == "tool" for message in request["messages"]):
                return FakeReply(
                    tool_calls=(
                        {
                            "id": "remember",
                            "name": "memory_write",
                            "arguments": {
                                "memory_id": "secret",
                                "expected_revision": "",
                                "text": private,
                                "source": "Alice 私有",
                            },
                        },
                    )
                )
            observations.append(json_content(request["messages"][-1]))
            return FakeReply(("已记住",))

        def bob_respond(request: ChatRequest) -> FakeReply:
            if not any(message["role"] == "tool" for message in request["messages"]):
                return FakeReply(
                    tool_calls=(
                        {
                            "id": "search",
                            "name": "memory_search",
                            "arguments": {"query": "私有代号是什么", "top_k": 3},
                        },
                    )
                )
            observations.append(json_content(request["messages"][-1]))
            return FakeReply(("没有找到相关记忆",))

        alice.respond = alice_respond
        bob.respond = bob_respond
        await alice.start()
        await bob.start()
        try:
            chat.publish("shared", {"kind": "chat", "text": "同一群事件"})
            assert (await alice.runtime.submit("记住私有信息").run.wait()).status == "completed"
            assert observations[0]["value"]["text"] == private
            found = await alice.memory.store.search("Aurora-77")
            assert found["items"][0]["text"] == private

            assert (await bob.runtime.submit("检索能看到的记忆").run.wait()).status == "completed"
            assert observations[1]["value"] == {"items": []}
            assert private not in bob.model_requests()
            assert "Aurora-77" not in bob.model_requests()
        finally:
            await alice.stop()
            await bob.stop()

        assert alice.memory_rows() == [("main", "secret", private)]
        assert bob.memory_rows() == []
        assert private.encode("utf-8") not in (bob.root / "framework/ctx.json").read_bytes()
        assert not any(private.encode("utf-8") in path.read_bytes() for path in bob.root.rglob("*") if path.is_file())
        assert alice.event_rows() == [("shared",)]
        assert bob.event_rows() == [("shared",)]
        assert (alice.root / "namespaces/ns-org.aurora.world/events.sqlite3").is_file()
        assert (bob.root / "namespaces/ns-org.aurora.world/events.sqlite3").is_file()
        assert (alice.root / "namespaces/ns-org.aurora.memory/memory.sqlite3").is_file()
        assert (bob.root / "namespaces/ns-org.aurora.memory/memory.sqlite3").is_file()

    asyncio.run(scenario())


def test_restart_preserves_bot_identity_cursor_plan_and_memory_while_peer_runs(tmp_path, monkeypatch):
    private = "Alice 重启后仍保留的秘密"
    writes = []
    original_write = MemoryStore.write

    async def write(store, memory_id, text, source, expected_revision):
        writes.append(memory_id)
        return await original_write(store, memory_id, text, source, expected_revision)

    monkeypatch.setattr(MemoryStore, "write", write)

    async def scenario():
        data, chat = tmp_path / "data", GroupChat()
        alice = create_node(data, "Alice", chat, tmp_path)
        bob = create_node(data, "Bob", chat, tmp_path)
        alice.choices.values = ["attend_events", "attend_events", "attend_events", "attend_events"]
        bob.choices.values = ["attend_events", "attend_events", "attend_events", "attend_events"]

        def alice_respond(request: ChatRequest) -> FakeReply:
            current = latest_user_text(request)
            if current == "中断动作":
                return FakeReply(
                    tool_calls=tuple(
                        {
                            "id": identity,
                            "name": "memory_write",
                            "arguments": {
                                "memory_id": identity,
                                "expected_revision": "",
                                "text": identity,
                                "source": "中断验收",
                            },
                        }
                        for identity in ("unconfirmed", "not-started")
                    )
                )
            if "planned_wakeup" in current:
                return FakeReply(
                    tool_calls=(
                        {
                            "id": "wake-once",
                            "name": "memory_write",
                            "arguments": {
                                "memory_id": "wake-once",
                                "expected_revision": "",
                                "text": "原计划已唤醒",
                                "source": "计划验收",
                            },
                        },
                        {"id": "finish-wake", "name": "bot_finish", "arguments": {}},
                    )
                )
            if "cadence_decision" in current and "第一条共享消息" in current:
                return FakeReply(
                    tool_calls=(
                        {
                            "id": "remember",
                            "name": "memory_write",
                            "arguments": {
                                "memory_id": "private",
                                "expected_revision": "",
                                "text": private,
                                "source": "Alice 私有",
                            },
                        },
                        {
                            "id": "plan",
                            "name": "wake_schedule",
                            "arguments": {
                                "wake_id": "later",
                                "expected_revision": 0,
                                "text": "稍后继续",
                                "delay_seconds": 100000,
                            },
                        },
                        {"id": "finish", "name": "bot_finish", "arguments": {}},
                    )
                )
            return FakeReply(("Alice 已处理",))

        alice.respond = alice_respond
        bob.respond = lambda _request: FakeReply(("Bob 已处理",))
        nodes: list[BotNode] = []

        async def start(node: BotNode) -> BotNode:
            await node.start()
            nodes.append(node)
            return node

        await start(alice)
        await start(bob)
        try:
            chat.publish("m1", {"kind": "chat", "text": "第一条共享消息"})
            await alice.advance()
            await alice.wait_settled(1)
            assert alice.memory_rows() == [("main", "private", private)]
            assert alice.control.state()["wakes"][0]["status"] == "scheduled"
            await bob.advance()
            await bob.wait_settled(1)
            assert alice.checkpoint()["event_position"]["sequence"] == 1
            assert bob.checkpoint()["event_position"]["sequence"] == 1

            await bob.memory.store.write("bob-private", "Bob 私有", "Bob", "")
            bob.control.schedule(
                {
                    "wake_id": "bob-later",
                    "expected_revision": 0,
                    "text": "Bob 的原计划",
                    "delay_seconds": 200000,
                },
                ExecutionRequest("bob-plan"),
                "schedule",
            )
            bob_state, bob_plan = bob.checkpoint(), bob.control.state()
            bob_memory = bob.memory.store.read("bob-private")
            assert alice.host is not None
            evidence = alice.host.graph.instances["actions"].instance

            def fail_confirmation(request, result):
                raise sqlite3.OperationalError("动作确认不可用")

            with monkeypatch.context() as patch:
                patch.setattr(evidence, "finish", fail_confirmation)
                interrupted = alice.runtime.submit("中断动作")
                assert (await interrupted.run.wait()).status == "failed"
            uncertain_memory = alice.memory.store.read("unconfirmed")
            assert writes.count("unconfirmed") == 1 and "not-started" not in writes
            context = cast(dict, alice.host.ctx.get(MESSAGES, location={"instance_id": "main"}))
            assert context["pending"]["run_id"] == interrupted.run.run_id
            original, plan, history = alice.record, alice.control.state(), alice.trace()
            config = {
                path.relative_to(alice.root): path.read_bytes()
                for path in (alice.root / "config").rglob("*")
                if path.is_file()
            }
            await alice.stop()
            snapshot = json.loads((alice.root / "framework/ctx.json").read_text(encoding="utf-8"))
            saved_context = next(entry["value"] for entry in snapshot["entries"] if entry["id"] == str(MESSAGES))
            assert saved_context["pending"] == context["pending"]
            evidence_path = Path("namespaces/ns-org.aurora.bot/actions.sqlite3")
            action_query = "SELECT run_id, call_id, evidence FROM actions ORDER BY sequence"
            saved_actions = rows(alice.root / evidence_path, action_query)
            outcomes = {
                call_id: json.loads(record)["outcome"]
                for run_id, call_id, record in saved_actions
                if run_id == interrupted.run.run_id
            }
            assert outcomes == {"unconfirmed": "unknown", "not-started": "not_executed"}
            archive = tmp_path / "alice-backup"
            assert backup_bot(data, original.bot_id, archive) == original
            migrated = restore_bot(tmp_path / "migrated", archive)
            assert (migrated.bot_id, migrated.display_name) == (original.bot_id, original.display_name)
            assert migrated.root == tmp_path / "migrated" / original.bot_id
            assert load_bot(original.root) == original
            assert (original.root / "framework/ctx.json").read_bytes() == (
                migrated.root / "framework/ctx.json"
            ).read_bytes()
            assert all((migrated.root / path).read_bytes() == content for path, content in config.items())
            assert rows(original.root / evidence_path, action_query) == saved_actions
            assert rows(migrated.root / evidence_path, action_query) == saved_actions
            assert not bob.stopped and len(chat.subscribers) == 1
            assert bob.checkpoint() == bob_state and bob.control.state() == bob_plan
            assert bob.memory.store.read("bob-private") == bob_memory
            chat.publish("m2", {"kind": "chat", "text": "Alice 停止期间的消息"})
            await until(lambda: [record.message_id for record in bob.records.read()] == ["m1", "m2"])
            await bob.advance()
            await bob.wait_settled(2)
            assert bob.checkpoint()["event_position"]["sequence"] == 2
            assert [record.message_id for record in bob.records.read()] == ["m1", "m2"]

            restored = BotNode(migrated, chat, tmp_path, clock=alice.clock, configure=False)
            restored.respond = alice_respond
            restored.choices.values = ["attend_events", "attend_events", "attend_events"]
            alice = await start(restored)
            assert alice.host is not None
            assert load_bot(alice.root) == alice.record
            assert alice.memory.store.read("private")["text"] == private
            assert alice.memory.store.read("unconfirmed") == uncertain_memory
            assert alice.control.state() == plan and alice.trace() == history
            assert (
                cast(dict, alice.host.ctx.get(MESSAGES, location={"instance_id": "main"}))["pending"]
                == saved_context["pending"]
            )
            assert all(not model.requests for model in alice.models)
            assert writes.count("unconfirmed") == 1 and "not-started" not in writes
            cp = alice.checkpoint()
            assert cp["position"]["sequence"] == 1 and cp["event_position"]["sequence"] == 1
            assert len(cp["receipts"]) == 1
            assert [record.message_id for record in alice.records.read()] == ["m1"]

            chat.publish("m3", {"kind": "chat", "text": "双方恢复后的消息"})
            await until(lambda: len(alice.records.read()) == 2 and len(bob.records.read()) == 3)
            await alice.advance()
            await alice.wait_settled(2)
            assert cast(dict, alice.host.ctx.get(MESSAGES, location={"instance_id": "main"}))["pending"] is None
            assert alice.memory.store.read("unconfirmed") == uncertain_memory
            assert writes.count("unconfirmed") == 1 and "not-started" not in writes
            await bob.advance()
            await bob.wait_settled(3)
            assert alice.checkpoint()["event_position"]["sequence"] == 2
            assert bob.checkpoint()["event_position"]["sequence"] == 3

            await bob.stop()
            chat.publish("m4", {"kind": "chat", "text": "Bob 停止期间的消息"})
            await until(lambda: len(alice.records.read()) == 3)
            await alice.advance()
            await alice.wait_settled(3)
            assert alice.checkpoint()["event_position"]["sequence"] == 3
            assert [record.message_id for record in alice.records.read()] == ["m1", "m3", "m4"]

            bob_restored = BotNode(bob.record, chat, tmp_path, clock=bob.clock, configure=False)
            bob_restored.respond = lambda _request: FakeReply(("Bob 已处理",))
            bob_restored.choices.values = ["attend_events", "attend_events"]
            bob = await start(bob_restored)
            assert load_bot(bob.root) == bob.record
            assert bob.memory.store.read("bob-private") == bob_memory
            assert bob.control.state() == bob_plan
            assert bob.checkpoint()["event_position"]["sequence"] == 3
            assert [record.message_id for record in bob.records.read()] == ["m1", "m2", "m3"]

            chat.publish("m5", {"kind": "chat", "text": "双方再次同时在线"})
            await until(lambda: len(alice.records.read()) == 4 and len(bob.records.read()) == 4)
            await alice.advance()
            await alice.wait_settled(4)
            await bob.advance()
            await bob.wait_settled(4)
            assert alice.checkpoint()["event_position"]["sequence"] == 4
            assert bob.checkpoint()["event_position"]["sequence"] == 4
            assert private not in bob.model_requests()
            assert writes.count("private") == 1

            await alice.advance(plan["wakes"][0]["due_at"] - alice.clock.now)
            await until(
                lambda: alice.control.state()["wakes"][0]["status"] == "submitted" and alice.runtime.current is None
            )
            assert writes.count("wake-once") == 1
            submitted_plan = alice.control.state()
            wake = submitted_plan["wakes"][0]
            assert wake["due_at"] == plan["wakes"][0]["due_at"] and wake["writer"] == plan["wakes"][0]["writer"]
            origin = next(entry for entry in alice.trace() if entry["id"] == history[0]["id"])
            assert any(item.get("receipt") == wake["receipt"] for item in origin["wakes"])
            assert any(
                action["run_id"] == wake["receipt"]["run_id"]
                and action["call_id"] == "wake-once"
                and action["outcome"] == "completed"
                for action in origin["actions"]
            )
            checkpoint, history = alice.checkpoint(), alice.trace()
            saved_actions = rows(alice.root / evidence_path, action_query)
            wake_evidence = next(
                json.loads(record)
                for run_id, call_id, record in saved_actions
                if run_id == wake["receipt"]["run_id"] and call_id == "wake-once"
            )
            assert wake_evidence["outcome"] == "completed"
            assert wake_evidence["result"]["value"] == alice.memory.store.read("wake-once")
            await alice.stop()
            restarted = BotNode(alice.record, chat, tmp_path, clock=alice.clock, configure=False)
            restarted.respond = alice_respond
            alice = await start(restarted)
            assert load_bot(alice.root) == migrated
            assert alice.checkpoint() == checkpoint and alice.trace() == history
            assert alice.control.state() == submitted_plan
            await alice.advance(100)
            assert all(not model.requests for model in alice.models)
            assert (await alice.runtime.submit("恢复后的新输入").run.wait()).status == "completed"
            assert writes.count("wake-once") == writes.count("private") == writes.count("unconfirmed") == 1
            assert "not-started" not in writes
            assert rows(alice.root / evidence_path, action_query) == saved_actions
            assert alice.memory.store.read("unconfirmed") == uncertain_memory
            assert bob.control.state() == bob_plan
            assert bob.memory.store.read("bob-private") == bob_memory
            assert bob.checkpoint()["event_position"]["sequence"] == 4
            assert all((alice.root / path).read_bytes() == content for path, content in config.items())
            assert load_bot(original.root) == original
            assert json.loads((original.root / "framework/ctx.json").read_text(encoding="utf-8")) == snapshot
        finally:
            for node in reversed(nodes):
                await node.stop()

        assert {identity for _, identity, _ in alice.memory_rows()} == {"private", "unconfirmed", "wake-once"}
        assert bob.memory_rows() == [("main", "bob-private", "Bob 私有")]
        assert alice.event_rows() == [("m1",), ("m3",), ("m4",), ("m5",)]
        assert bob.event_rows() == [("m1",), ("m2",), ("m3",), ("m5",)]

    asyncio.run(scenario())
