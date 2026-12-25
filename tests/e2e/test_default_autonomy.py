"""将指南增量直接应用到真实 default，离线验收显式启用和重启。"""

import asyncio
import re
import tomllib
from io import StringIO
from pathlib import Path
from typing import cast

import pytest
import tomli_w
from aurora_bot.bots import create_bot
from aurora_bot.cadence.state import CHECKPOINT
from aurora_core import Id
from aurora_core.discovery import Plugin
from aurora_core.registry import RegistryEntry
from aurora_core.snapshots import JsonSnapshotStore
from aurora_host import Host, read_assembly
from aurora_model.contract import ModelKind
from aurora_model.registry import ADAPTERS, ModelAdapter
from aurora_model.testing import FakeModel, FakeReply

from tests.fixtures.cadence import Clock, Decisions, state, tick, until

GUIDE = Path(__file__).resolve().parents[2] / "apps/docsite/guide/context.md"
PLUGIN = "dev.default_autonomy"


@pytest.fixture
def autonomous_root(tmp_path, bot_home):
    return create_bot(tmp_path / "data", "Alice", preset="default", output=StringIO()).root


def write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tomli_w.dumps(document), encoding="utf-8")


def merge(target, changes):
    """按指南对既有字段做覆盖 / 新增，保留未涉及的 default 字段。"""
    for key, value in changes.items():
        if isinstance(value, dict):
            merge(target.setdefault(key, {}), value)
        else:
            target[key] = value


def configure(root):
    blocks = {
        block.splitlines()[0]: tomllib.loads(block)
        for block in re.findall(r"```toml\n(.*?)```", GUIDE.read_text(encoding="utf-8"), re.DOTALL)
        if block.startswith("# autonomy:")
    }
    assert len(blocks) == 5
    changes, additions, cadence, profiles, memory = blocks.values()
    path = root / "config/assembly.toml"
    assembly = tomllib.loads(path.read_text(encoding="utf-8"))
    assembly["plugins"].extend(changes.pop("plugins"))
    merge(assembly, changes)
    assembly["instances"].update(additions["instances"])
    assembly["connections"].extend(additions["connections"])
    assembly["plugins"].append(PLUGIN)
    write(path, assembly)
    profiles["primary"] = {"adapter": "dev.default_autonomy:adapters/chat", "model": "fake"}
    for name, kind in (("decision", "choice"), ("embedding", "embedding")):
        # 保留文档 profile 结构；离线适配器不读取真实供应商或密钥。
        assert profiles[name]["adapter"] == f"org.aurora.model:adapters/litellm/{kind}"
        profiles[name].update(adapter=f"dev.default_autonomy:adapters/{kind}", model="fake")
        profiles[name].pop("credential")
    write(root / "config/org.aurora.model/profiles.toml", profiles)
    write(root / "config/org.aurora.bot/cadence.toml", cadence)
    write(root / "config/org.aurora.memory/plugin.config.toml", memory)
    write(root / "config/org.aurora.mcp/plugin.config.toml", {"schema_version": 2, "servers": {}})
    write(root / "config/org.aurora.world/plugin.config.toml", {"sources": []})
    return assembly, profiles


def create_host(root):
    clock, decisions, models, closed = Clock(), Decisions(), [], []

    async def chat(config, *, api_key=None):
        def respond(request):
            if any(message["content"] == "保存离线事实" for message in request["messages"]) and not any(
                message["role"] == "tool" for message in request["messages"]
            ):
                return FakeReply(
                    tool_calls=(
                        {
                            "id": "write",
                            "name": "memory_write",
                            "arguments": {
                                "memory_id": "fact",
                                "text": "离线核实的事实",
                                "source": "本地验收",
                                "expected_revision": "",
                            },
                        },
                        {
                            "id": "schedule",
                            "name": "wake_schedule",
                            "arguments": {
                                "wake_id": "later",
                                "expected_revision": 0,
                                "delay_seconds": 3600,
                                "text": "稍后检查",
                            },
                        },
                        {"id": "pause", "name": "bot_autonomy", "arguments": {"paused": True}},
                    )
                )
            return FakeReply(("ok",))

        model = FakeModel(respond)
        models.append(model)
        return model

    async def choice(config, *, api_key=None):
        return decisions

    class Embedding:
        async def embed(self, texts):
            return [[1.0, 0.0] for _ in texts]

        async def aclose(self):
            closed.append("embedding")

    async def embedding(config, *, api_key=None):
        return Embedding()

    plugin = Plugin(
        PLUGIN,
        tuple(
            RegistryEntry(
                Id(f"dev.default_autonomy:adapters/{kind}"),
                "adapter",
                ModelAdapter(cast(ModelKind, kind), factory),
                PLUGIN,
                register_to=ADAPTERS,
            )
            for kind, factory in (("chat", chat), ("choice", choice), ("embedding", embedding))
        ),
    )
    host = Host.create(read_assembly(root / "config/assembly.toml"), (plugin,), root, workspace_root=root)
    host.graph.instances["cadence"].instance._timing = clock.timing
    return host, clock, decisions, models, closed


def test_documented_default_starts_and_preserves_decisions_control_and_memory(autonomous_root):
    async def scenario():
        configure(autonomous_root)
        saved = None
        for restart in (False, True):
            host, clock, decisions, models, closed = create_host(autonomous_root)
            await host.start()
            runtime = host.graph.instances["runtime"].instance.runtime
            control = host.graph.instances["control"].instance
            memory = host.graph.instances["memory"].instance.store
            try:
                if not restart:
                    host.graph.instances["records"].instance.append(
                        source_id="offline", message_id="one", payload="核对本地事项"
                    )
                    await tick(clock, host.ctx)
                    assert decisions.requests and state(host.ctx)["observation"]["disposition"] == "observed"
                    assert not models[0].requests
                    decisions.choice = "attend_events"
                    clock.now += 200
                    await tick(clock, host.ctx)
                    await until(lambda runtime=runtime: runtime.current is None)
                    assert len(state(host.ctx)["receipts"]) == 1 and models[0].requests
                    names = {tool["name"] for tool in models[0].requests[-1]["tools"]}
                    assert {"memory_write", "memory_search", "wake_schedule", "bot_autonomy"} <= names
                    result = await runtime.submit("保存离线事实").run.wait()
                    assert result.status == "completed"
                    written = memory.read("fact")
                    assert control.paused() and control.state()["wakes"][0]["status"] == "scheduled"
                    saved = (state(host.ctx), control.state(), written)
                else:
                    assert saved is not None
                    checkpoint, self_control, written = saved
                    assert state(host.ctx) == checkpoint
                    assert control.state() == self_control
                    assert memory.read(written["memory_id"])["revision"] == written["revision"]
                    assert (await memory.search(query="事实"))["items"][0]["memory_id"] == written["memory_id"]
                    assert not decisions.requests and not models[0].requests
            finally:
                await host.stop()
            assert decisions.closed and models[0].closed and closed == ["embedding"]

    asyncio.run(scenario())


@pytest.mark.parametrize("missing", ["choice", "view", "decision_profile", "embedding_profile"])
def test_documented_default_rejects_missing_configuration_before_background_work(autonomous_root, missing):
    assembly, profiles = configure(autonomous_root)
    if missing in ("choice", "view"):
        del assembly["instances"]["cadence"]["resources"][missing]
        write(autonomous_root / "config/assembly.toml", assembly)
    else:
        del profiles[missing.removesuffix("_profile")]
        write(autonomous_root / "config/org.aurora.model/profiles.toml", profiles)

    async def scenario():
        host, _, decisions, models, _ = create_host(autonomous_root)
        try:
            with pytest.raises(KeyError if missing.endswith("_profile") else ValueError):
                await host.start()
            assert not decisions.requests and all(not model.requests for model in models)
            assert host.graph.instances["cadence"].instance._worker is None
            assert all(
                item.address.key != CHECKPOINT
                for item in JsonSnapshotStore(autonomous_root / "framework/ctx.json").load()
            )
        finally:
            await host.stop()

    asyncio.run(scenario())
