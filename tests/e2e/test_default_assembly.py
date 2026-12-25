"""验证 TOML 配置驱动的默认装配、运行期资源所有权与宿主关闭。"""

import asyncio
import json
from io import StringIO
from pathlib import Path
from typing import cast

import httpx
import pytest
from aiohttp import ClientSession
from aurora_agent.plugins.model import plugin as model_plugin
from aurora_agent.react import AgentBusyError
from aurora_agent.react import plugin as react_plugin
from aurora_agent.react_defaults import plugin as defaults_plugin
from aurora_agent.runtime import RunHandle, Submission
from aurora_api.contract import describe_contract
from aurora_api.server import serve
from aurora_bot.cli import plugin as commands_plugin
from aurora_bot.conversation import CONVERSATION
from aurora_bot.conversation import plugin as conversation_plugin
from aurora_bot.conversation_contract import describe_conversation
from aurora_bot.operations import RUN_ACTIVATE, RUN_CANCEL, RUN_CONTROL, RUN_SUBMIT
from aurora_bot.runtime import AGENTS, RUN, WORK
from aurora_bot.runtime import plugin as runtime_plugin
from aurora_cli.commander import run_cli as execute_cli
from aurora_cli.parsing import root_parser
from aurora_config import plugin as configuration_plugin
from aurora_control import ExecutionPlug, ExecutionRequest, component_entries
from aurora_core._meta import CTX_CALL
from aurora_core.discovery import Plugin
from aurora_core.ids import Id
from aurora_core.invocation import invoke_operation
from aurora_core.json_data import JsonValue
from aurora_core.registry import RegistryEntry
from aurora_host import AssemblyPlan, Host
from aurora_model import ChatCapabilities, UnsupportedCapability
from aurora_model.config import BINDINGS
from aurora_model.config import CONFIG as MODEL_CONFIG
from aurora_model.configuration import plugin as model_configuration_plugin
from aurora_model.plugin import plugin as adapter_plugin
from aurora_model.supplier import plugin as litellm_plugin
from aurora_model.testing import FakeModel, FakeReply
from aurora_tools.execution import TOOLS, ToolSpec
from aurora_tools.execution import plugin as tools_plugin
from jsonschema import Draft202012Validator

from tests.fixtures.bot import COMPONENT, json_content, seed, settings, setup


@pytest.mark.parametrize("streaming,provider", [(False, "openai"), (True, "compatible")])
def test_litellm_default_assembly_tool_roundtrip_and_restore(tmp_path, monkeypatch, streaming, provider):
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from aurora_model.litellm import LiteLLMClient

    original = LiteLLMClient.__init__
    transports, requests = [], []

    def handle(request):
        value = json.loads(request.content)
        if provider == "compatible":
            assert request.url.host == "profile.test" and request.url.path == "/v1/chat/completions"
            assert value["model"] == "Qwen/custom-model"
            assert request.headers["authorization"] == "Bearer runtime-secret"
        assert value.get("stream", False) is streaming
        requests.append(value)
        observed = any(message["role"] == "tool" for message in value["messages"])
        message = {"role": "assistant", "content": "完成" if observed else None}
        if not observed:
            message["tool_calls"] = [
                {"id": "echo-1", "type": "function", "function": {"name": "echo", "arguments": '{"text":"你好"}'}}
            ]
        reason = "stop" if observed else "tool_calls"
        data = {
            "id": "test",
            "object": "chat.completion",
            "created": 1,
            "model": "gpt-4o-mini",
            "choices": [{"index": 0, "message": message, "finish_reason": reason}],
        }
        if not streaming:
            return httpx.Response(200, json=data)
        if not observed:
            message["tool_calls"][0]["index"] = 0
        data["object"] = "chat.completion.chunk"
        data["choices"] = [{"index": 0, "delta": message, "finish_reason": reason}]
        return httpx.Response(
            200,
            content=f"data: {json.dumps(data)}\n\ndata: [DONE]\n\n".encode(),
            headers={"content-type": "text/event-stream"},
        )

    def create_transport(self, config, **kwargs):
        original(self, config, transport=httpx.MockTransport(handle), **kwargs)
        transports.append(self._transport)

    monkeypatch.setattr(LiteLLMClient, "__init__", create_transport)

    async def scenario():
        host = setup(tmp_path)

        def configure():
            host.bot_options = {**settings(), "streaming": streaming}
            profile: dict[str, object] = {
                "adapter": "org.aurora.model:adapters/litellm/chat",
                "model": "openai/gpt-4o-mini",
                "credential": "MODEL_TEST_KEY",
            }
            if provider == "compatible":
                profile.update(
                    model="Qwen/custom-model",
                    provider="openai",
                    base_url="https://profile.test/v1",
                    capabilities={"streaming": True, "tool_calls": True},
                )
            host.ctx.set(
                MODEL_CONFIG,
                {"real": profile},
            )
            host.ctx.set(BINDINGS, {"reasoning": "real"})

        await host.start(configure=configure)
        try:
            assert requests == [] and host.bot.agent is not None and host.bot.defaults is not None
            execution = ExecutionRequest("sdk-roundtrip")
            host.bot.agent.inbox.set(host.ctx, execution, [{"id": "guide", "sequence": 1, "payload": "回显你好"}])
            await host.run(host.bot.activate, execution)
            messages = cast(dict, host.bot.defaults.context_state.get(host.ctx, execution))["messages"]
            observed = next(message for message in messages if message["role"] == "tool")
            assert json.loads(observed["content"])["value"] == "工具:你好"
            assert messages[-1]["content"] == "完成" and len(requests) == 2
            assert cast(dict, host.bot.agent.runtime.get(host.ctx, execution))["status"] == "completed"
            saved_profile = host.ctx.get(MODEL_CONFIG)
        finally:
            await host.stop()
        assert transports[0].is_closed
        assert "runtime-secret" not in (tmp_path / "framework" / "ctx.json").read_text(encoding="utf-8")
        restarted = setup(tmp_path)
        await restarted.start()
        try:
            assert len(requests) == 2 and restarted.bot.defaults is not None
            assert restarted.ctx.get(MODEL_CONFIG) == saved_profile
            assert (
                cast(dict, restarted.bot.defaults.context_state.get(restarted.ctx, execution))["messages"] == messages
            )
        finally:
            await restarted.stop()
        assert len(transports) == 2 and all(transport.is_closed() for transport in transports)

    asyncio.run(scenario())


async def run_cli(argv, *, plugins=(), output=None):
    options = root_parser().parse_args(argv)
    if options.data_dir is None or options.command[:1] == ["id"]:
        return await execute_cli(argv, plugins=(configuration_plugin(), *plugins), output=output)
    from aurora_host import read_assembly

    plan = read_assembly(options.data_dir / "config/assembly.toml")
    selected = tuple({p.name: p for p in (configuration_plugin(), *plugins)}.values())
    plan = AssemblyPlan(
        tuple(dict.fromkeys([*plan.plugins, *(p.name for p in selected)])),
        plan.instances,
        plan.connections,
        plan.collection_connections,
    )
    runtime = Host.create(plan, selected, options.data_dir, workspace_root=options.root)
    try:
        return await execute_cli(argv, runtime=runtime, output=output)
    finally:
        await runtime.stop()


def test_factory_creation_follows_restore_and_configure_and_start_does_not_activate(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        assert host.events == [] and host.bot.agent is None
        await host.start(configure=lambda: seed(host, credential=True))
        assert host.events == ["model.created", "tool.created"] and host.clients[0].requests == []
        assert host.model_calls[0][1] == "runtime-secret"
        assert host.bot.agent is not None and host.bot.defaults is not None
        request = ExecutionRequest("first")
        host.bot.agent.inbox.set(host.ctx, request, [{"id": "event", "sequence": 1, "payload": "开始"}])
        await host.run(host.bot.activate, request)
        messages = cast(dict, host.bot.defaults.context_state.get(host.ctx, request))["messages"]
        observed = json_content(next(message for message in messages if message["role"] == "tool"))
        assert observed["value"] == "工具:你好"
        await host.stop()
        assert host.events[-2:] == ["tool.closed", "model.closed"] and host.clients[0].closed
        snapshot = (tmp_path / "framework" / "ctx.json").read_text(encoding="utf-8")
        assert "runtime-secret" not in snapshot and "工具最后写入" in snapshot

        restored = setup(tmp_path)
        await restored.start(configure=lambda: restored.ctx.set(BINDINGS, {"reasoning": "secondary"}))
        assert restored.model_calls[0][0].model == "second" and restored.model_calls[0][1] is None
        assert restored.clients[0] is not host.clients[0] and restored.clients[0].requests == []
        assert restored.bot.agent is not None and restored.bot.defaults is not None
        assert cast(dict, restored.bot.defaults.context_state.get(restored.ctx, request))["messages"] == messages
        assert restored.bot.agent.progress.get(restored.ctx, request) == 1
        assert restored.bot.storage.get("dev.assembly", "last_close") == "main/tool/echo"
        assert restored.bot.defaults.states["model_output"].get(restored.ctx, request)
        await restored.stop()
        # 没有新激活的启动/关闭保留最近模型结果。
        saved = json.loads((tmp_path / "framework" / "ctx.json").read_text(encoding="utf-8"))
        assert any(entry["location"].get("part") == "model_output" for entry in saved["entries"])

    asyncio.run(scenario())


@pytest.mark.parametrize("identity", ["default", "default/model", "default/bot"])
@pytest.mark.parametrize("behavior", ["normal", "close_failure"])
def test_overlapping_instance_names_preserve_model_cleanup(tmp_path, identity, behavior, monkeypatch):
    async def scenario():
        host = setup(tmp_path, behavior=behavior)

        def configure():
            seed(host)
            host.bot_options["instance_id"] = identity

        store = host.bot.storage.snapshot_store()
        original_save = type(store).save

        def save(store, snapshot):
            assert host.clients[0].closed
            host.events.append("snapshot.saved")
            original_save(store, snapshot)

        monkeypatch.setattr(type(store), "save", save)
        await host.start(configure=configure)
        if behavior == "close_failure":
            with pytest.raises(RuntimeError, match="模型关闭失败"):
                await host.stop()
            assert host.state == "failed" and not host.clients[0].closed
            assert "snapshot.saved" not in host.events
        await host.stop()
        assert host.state == "stopped" and host.clients[0].closed and host.bot.client is None
        assert host.events[-3:] == ["tool.closed", "model.closed", "snapshot.saved"]
        assert host.events.count("tool.closed") == 1
        with pytest.raises(RuntimeError, match="关闭"):
            host.ctx.get(MODEL_CONFIG)

    asyncio.run(scenario())


def test_shutdown_cancels_inflight_tool_before_closing_resources(tmp_path):
    async def scenario():
        host = setup(tmp_path, behavior="wait")
        await host.start(configure=lambda: seed(host))
        task = asyncio.create_task(host.run(host.bot.activate, ExecutionRequest("cancel")))
        await host.tool_entered.wait()
        await host.stop()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert host.events[-3:] == ["tool.cancelled", "tool.closed", "model.closed"]
        assert host.clients[0].active_streams == 0
        with pytest.raises(RuntimeError, match="关闭"):
            await host.bot.activate(ExecutionRequest("late"))
        saved = json.loads((tmp_path / "framework" / "ctx.json").read_text(encoding="utf-8"))
        states = {entry["location"].get("part", entry["id"]): entry["value"] for entry in saved["entries"]}
        assert states[str(RUN)]["status"] == "cancelled"
        assert states["tool_results"]["status"] == "cancelled"

        restarted = setup(tmp_path, behavior="quiet")
        await restarted.start()
        assert restarted.clients[0].requests == []
        await restarted.run(restarted.bot.activate, ExecutionRequest("next"))
        assert restarted.bot.defaults is not None
        messages = cast(dict, restarted.bot.defaults.context_state.get(restarted.ctx, ExecutionRequest("next")))[
            "messages"
        ]
        observation = json_content(next(message for message in messages if message["role"] == "tool"))
        assert observation["status"] == "cancelled"
        await restarted.stop()

    asyncio.run(scenario())


def observe_children(ctx, parent):
    calls = []

    def observe(change):
        if change.action == "delete" and change.previous["slot_instance"] == parent:
            calls.append(dict(change.address.location)["instance_id"])

    ctx.subscribe(observe, key=CTX_CALL)
    return calls


def test_partial_tool_creation_failure_closes_owned_resources(tmp_path):
    async def scenario():
        host = setup(tmp_path)

        async def broken_factory(**kwargs):
            host.events.append("tool.failed")
            raise RuntimeError("工具创建失败")

        other_id = Id("dev.assembly:tools/broken")
        host.registry.register(
            RegistryEntry(
                other_id,
                "tool",
                ToolSpec(
                    COMPONENT,
                    {
                        "name": "broken",
                        "description": "失败夹具",
                        "parameters": {"type": "object"},
                    },
                    factory=broken_factory,
                ),
                "test",
                register_to=TOOLS,
            )
        )

        def configure():
            seed(host)
            host.bot_options["tools"].append({"tool": str(other_id), "instance_id": "broken", "config": {}})

        stopped = observe_children(host.ctx, "shutdown")
        with pytest.raises(RuntimeError, match="创建失败"):
            await host.start(configure=configure)
        assert stopped == []
        assert host.events == ["model.created", "tool.created", "tool.failed", "tool.closed", "model.closed"]
        assert host.clients[0].closed and host.state == "stopped"

    asyncio.run(scenario())


def test_failed_model_close_can_retry_without_reclosing_tools(tmp_path):
    async def scenario():
        host = setup(tmp_path, behavior="close_failure")
        await host.start(configure=lambda: seed(host))
        cleaned = observe_children(host.ctx, "cleanup")
        with pytest.raises(RuntimeError, match="模型关闭失败"):
            await host.stop()
        assert not host.clients[0].closed and host.bot.client is host.clients[0]
        assert host.bot_options and host.state == "failed"
        await host.stop()
        assert host.clients[0].closed and host.events.count("tool.closed") == 1 and host.state == "stopped"
        assert cleaned == ["runtime", "collection", "chat", "chat"]

    asyncio.run(scenario())


def test_capability_rejection_closes_created_model_before_tools(tmp_path):
    async def scenario():
        host = setup(tmp_path, capabilities=ChatCapabilities(streaming=False))
        with pytest.raises(UnsupportedCapability):
            await host.start(configure=lambda: seed(host))
        assert host.events == ["model.created", "model.closed"] and host.clients[0].closed

    asyncio.run(scenario())


def test_restore_marks_abandoned_run_without_automatic_activation(tmp_path):
    async def scenario():
        host = setup(tmp_path)

        def configure():
            seed(host, tools=False)

        await host.start(configure=configure)

        # 模拟进程遗留运行；下一次恢复须识别它没有对应任务。
        def leave_abandoned_state():
            host.ctx.set(
                RUN,
                {"status": "running", "run_id": "abandoned", "execution_id": "old"},
                location={"instance_id": "main"},
            )
            host.ctx.set(
                WORK,
                {"status": "running", "text": "部分输出"},
                location={"instance_id": "main", "part": "model_output", "run_id": "abandoned"},
            )
            host.ctx.set(WORK, {"keep": True}, location={"instance_id": "other", "part": "owned"})

        leave_abandoned_state()
        await host.stop()
        restored = setup(tmp_path)
        await restored.start()
        state = restored.ctx.get(RUN, location={"instance_id": "main"})
        assert isinstance(state, dict)
        assert state["status"] == "failed" and state["error"] == "InterruptedRun"
        assert restored.clients[0].requests == []
        assert restored.ctx.get(WORK, location={"instance_id": "other", "part": "owned"}) == {"keep": True}
        await restored.stop()

    asyncio.run(scenario())


def test_registered_assembly_runs_through_cli_host_without_bot_cli_dependency(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host))
        await host.stop()
        providers = Plugin(
            "testfactories", tuple(entry for entry in host.registry.entries() if entry.id.namespace == "dev.assembly")
        )
        output = StringIO()
        status = await run_cli(
            ["--data-dir", str(tmp_path), "ctx", "get", str(MODEL_CONFIG)],
            plugins=(
                adapter_plugin(),
                model_configuration_plugin(),
                litellm_plugin(),
                model_plugin(),
                react_plugin(),
                tools_plugin(),
                defaults_plugin(),
                runtime_plugin(),
                conversation_plugin(),
                commands_plugin(),
                providers,
            ),
            output=output,
        )
        assert status == 0 and json.loads(output.getvalue())["primary"]["model"] == "first"
        assert len(host.clients) == 2 and all(client.closed and not client.requests for client in host.clients)

    asyncio.run(scenario())


def gate_model(client, monkeypatch, *, cleanup=None):
    entered, release = asyncio.Event(), asyncio.Event()
    original = client._chunks
    first = True

    async def chunks(request):
        nonlocal first
        if first:
            first = False
            entered.set()
            try:
                await release.wait()
            finally:
                if cleanup is not None:
                    cleanup[0].set()
                    await cleanup[1].wait()
        async for chunk in original(request):
            yield chunk

    monkeypatch.setattr(client, "_chunks", chunks)
    return entered, release


def test_runtime_submission_receipts_sequences_and_repeated_activation(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        try:
            assert host.clients[0].requests == [] and host.bot.runtime.current is None
            payload: dict[str, JsonValue] = {"text": "第一条"}
            first = host.bot.runtime.submit(payload, sequence=3)
            payload["text"] = "外部修改"
            second = host.bot.runtime.submit("第二条")
            assert first.sequence == 3 and second.sequence == 4
            assert first.guidance_id != second.guidance_id
            assert first.run is second.run is host.bot.runtime.activate()
            before = host.ctx.snapshot()
            for sequence in (0, 3, 4, True):
                with pytest.raises(ValueError, match="序号"):
                    host.bot.runtime.submit("重复", sequence=sequence)
            with pytest.raises(ValueError):
                host.bot.runtime.submit(float("nan"))
            assert host.ctx.snapshot() == before
            result = await first.run.wait()
            assert result.status == "completed" and result.run_id == first.run.run_id
            assert host.bot.agent is not None and host.bot.defaults is not None
            messages = cast(dict, host.bot.defaults.context_state.get(host.ctx, ExecutionRequest("read")))["messages"]
            assert json.loads(messages[0]["content"]) == {"text": "第一条"}
            assert messages[1]["content"] == "第二条" and len(host.clients[0].requests) == 1
            assert await host.bot.runtime.cancel(first.run.run_id) is False
            third = host.bot.runtime.submit("下一次")
            assert third.sequence == 5 and third.run.run_id != first.run.run_id
            assert (await third.run.wait()).status == "completed"
            with pytest.raises(ValueError):
                host.bot.runtime.submit("已消费", sequence=5)
        finally:
            await host.stop()
        with pytest.raises(RuntimeError, match="关闭"):
            host.bot.runtime.activate()

    asyncio.run(scenario())


def test_runtime_live_guidance_and_cancelled_waiter_keep_current_run(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        entered, release = gate_model(host.clients[0], monkeypatch)
        try:
            first = host.bot.runtime.submit("先做这件事")
            await entered.wait()
            waiter = asyncio.create_task(first.run.wait())
            await asyncio.sleep(0)
            waiter.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiter
            second = host.bot.runtime.submit("补充信息")
            assert second.run is first.run and not first.run.done
            release.set()
            assert (await second.run.wait()).status == "completed"
            assert len(host.clients[0].requests) == 2
            assert host.clients[0].requests[-1]["messages"][-1]["content"] == "补充信息"
            assert host.bot.agent is not None
            assert host.bot.agent.progress.get(host.ctx, ExecutionRequest("read")) == 2
        finally:
            release.set()
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("boundary", ["finish", "completed"])
def test_runtime_submission_at_finish_boundary_gets_followup_run(tmp_path, boundary):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        followups, terminals = [], []

        def observe(change):
            state = change.value
            if change.address.key != RUN or not isinstance(state, dict):
                return
            if state["status"] in ("completed", "cancelled", "failed"):
                terminals.append((state["run_id"], state["status"]))
            match = state["status"] == "completed" if boundary == "completed" else state["phase"] == "finish"
            if match and not followups:
                followups.append(host.bot.runtime.submit("收尾期间的输入"))

        subscription = host.ctx.subscribe(observe, key=RUN)
        try:
            first = host.bot.runtime.submit("首次输入")
            assert (await first.run.wait()).status == "completed"
            assert len(followups) == 1 and followups[0].run.run_id != first.run.run_id
            assert (await followups[0].run.wait()).status == "completed"
            assert terminals == [(first.run.run_id, "completed"), (followups[0].run.run_id, "completed")]
            assert len(host.clients[0].requests) == 2
        finally:
            host.ctx.unsubscribe(subscription)
            await host.stop()

    asyncio.run(scenario())


def test_runtime_cancel_waits_for_cleanup_and_repeated_cancel_does_not_interrupt_it(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        cleaning, released = asyncio.Event(), asyncio.Event()
        entered, _ = gate_model(host.clients[0], monkeypatch, cleanup=(cleaning, released))
        try:
            submission = host.bot.runtime.submit("阻塞调用")
            await entered.wait()
            extra = host.bot.runtime.submit("取消时仍未消费的输入")
            first = asyncio.create_task(host.bot.runtime.cancel(submission.run.run_id))
            await cleaning.wait()
            assert not first.done() and not submission.run.done
            with pytest.raises(AgentBusyError, match="取消"):
                host.bot.runtime.submit("等待清理")
            second = asyncio.create_task(host.bot.runtime.cancel(submission.run.run_id))
            await asyncio.sleep(0)
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            assert not second.done()
            released.set()
            assert await second is True
            assert (await submission.run.wait()).status == "cancelled"
            assert host.clients[0].active_streams == 0
            assert host.bot.agent is not None
            assert [item["sequence"] for item in host.bot.agent.pending(ExecutionRequest("read"))] == [extra.sequence]
            assert host.bot.runtime.current is None
            resumed = host.bot.runtime.activate()
            assert resumed.run_id != submission.run.run_id
            assert (await resumed.wait()).status == "completed"
            assert await host.bot.runtime.cancel(submission.run.run_id) is False
        finally:
            released.set()
            await host.stop()

    asyncio.run(scenario())


def test_runtime_cancel_before_task_start_preserves_input_for_explicit_activation(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        try:
            submission = host.bot.runtime.submit("等待显式恢复")
            assert await host.bot.runtime.cancel(submission.run.run_id) is True
            assert (await submission.run.wait()).status == "cancelled"
            assert host.clients[0].requests == []
            assert host.bot.runtime.current is None
            assert (await host.bot.runtime.activate().wait()).status == "completed"
            assert len(host.clients[0].requests) == 1
        finally:
            await host.stop()

    asyncio.run(scenario())


def test_runtime_failure_retains_new_input_without_automatic_retry(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        entered, release = gate_model(host.clients[0], monkeypatch)

        def fail(request):
            raise ValueError("故障夹具")

        host.clients[0].respond = fail
        try:
            first = host.bot.runtime.submit("失败输入")
            await entered.wait()
            second = host.bot.runtime.submit("稍后处理")
            release.set()
            result = await first.run.wait()
            assert result.status == "failed" and result.error == "ValueError"
            assert first.run is second.run and host.bot.runtime.current is None
            assert len(host.clients[0].requests) == 1
            host.clients[0].respond = lambda request: FakeReply(("已恢复",))
            assert (await host.bot.runtime.activate().wait()).status == "completed"
            assert host.clients[0].requests[-1]["messages"][-1]["content"] == "稍后处理"
        finally:
            release.set()
            await host.stop()

    asyncio.run(scenario())


def test_runtime_host_shutdown_cancels_tool_then_closes_resources_and_restores_pending(tmp_path):
    async def scenario():
        host = setup(tmp_path, behavior="wait")
        await host.start(configure=lambda: seed(host))
        first = host.bot.runtime.submit("调用工具")
        await host.tool_entered.wait()
        queued = host.bot.runtime.submit("重启后处理")
        await host.stop()
        assert (await first.run.wait()).status == "cancelled"
        assert host.events[-3:] == ["tool.cancelled", "tool.closed", "model.closed"]
        assert host.clients[0].closed
        restored = setup(tmp_path, behavior="quiet")
        await restored.start()
        try:
            assert restored.clients[0].requests == [] and restored.bot.runtime.current is None
            with pytest.raises(ValueError):
                restored.bot.runtime.submit("重放", sequence=queued.sequence)
            assert (await restored.bot.runtime.activate().wait()).status == "completed"
            assert restored.bot.agent is not None
            assert restored.bot.agent.progress.get(restored.ctx, ExecutionRequest("read")) == queued.sequence
            messages = restored.clients[0].requests[0]["messages"]
            observation = json_content(next(message for message in messages if message["role"] == "tool"))
            assert observation["status"] == "cancelled"
        finally:
            await restored.stop()

    asyncio.run(scenario())


def test_runtime_prevents_mixing_manual_and_managed_owners(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        entered, release = gate_model(host.clients[0], monkeypatch)
        try:
            manual = asyncio.create_task(host.run(host.bot.activate, ExecutionRequest("manual")))
            await entered.wait()
            with pytest.raises(AgentBusyError, match="混用"):
                host.bot.runtime.submit("不能并行")
            release.set()
            await manual
            managed = host.bot.runtime.submit("正式入口")
            with pytest.raises(AgentBusyError, match="混用"):
                await host.bot.activate(ExecutionRequest("other"))
            assert (await managed.run.wait()).status == "completed"
        finally:
            release.set()
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("finish_error", [False, True])
def test_runtime_queued_cancellation_or_preceding_failure_keeps_input(tmp_path, finish_error):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        entered, release = asyncio.Event(), asyncio.Event()
        first_finish = True

        async def finish(request):
            nonlocal first_finish
            if first_finish:
                first_finish = False
                entered.set()
                await release.wait()
                if finish_error:
                    raise ValueError("收尾失败")

        identity = Id("dev.assembly:handlers/finish_gate")
        host.registry.register_many(component_entries(identity, finish, finish, provider="test"))
        assert host.bot.agent is not None
        host.bot.agent.slots["finish"].connect(ExecutionPlug(identity, finish))
        try:
            first = host.bot.runtime.submit("第一条")
            await entered.wait()
            followup = host.bot.runtime.submit("收尾后的输入")
            assert followup.run.run_id != first.run.run_id
            if not finish_error:
                assert await host.bot.runtime.cancel(followup.run.run_id) is True
                assert not first.run.done
            release.set()
            result = await first.run.wait()
            next_result = await followup.run.wait()
            if finish_error:
                assert result.status == "failed" and next_result.error == "PreviousRunFailed"
            else:
                assert result.status == "completed" and next_result.status == "cancelled"
            assert len(host.clients[0].requests) == 1 and host.bot.runtime.current is None
            assert host.bot.agent.pending(ExecutionRequest("read"))[0]["sequence"] == followup.sequence
            assert (await host.bot.runtime.activate().wait()).status == "completed"
            assert len(host.clients[0].requests) == 2
        finally:
            release.set()
            await host.stop()

    asyncio.run(scenario())


def test_runtime_late_cancel_does_not_change_completed_run(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        cancellations = []

        def observe(change):
            if isinstance(change.value, dict) and change.value.get("status") == "completed":
                cancellations.append(asyncio.create_task(host.bot.runtime.cancel(change.value["run_id"])))

        subscription = host.ctx.subscribe(observe, key=RUN)
        try:
            run = host.bot.runtime.submit("完成边界").run
            assert (await run.wait()).status == "completed"
            assert len(cancellations) == 1 and await cancellations[0] is False
            assert (await run.wait()).status == "completed"
        finally:
            host.ctx.unsubscribe(subscription)
            await host.stop()

    asyncio.run(scenario())


def test_runtime_rejects_reentrant_submission_without_losing_outer_input(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        checked = []

        def observe(change):
            if not checked:
                checked.append(True)
                with pytest.raises(RuntimeError, match="重入"):
                    host.bot.runtime.submit("重入")

        subscription = host.ctx.subscribe(observe, key=AGENTS, location={"instance_id": "main", "part": "inbox"})
        try:
            submitted = host.bot.runtime.submit("外层输入")
            assert (await submitted.run.wait()).status == "completed"
            assert checked == [True]
            assert [m["content"] for m in host.clients[0].requests[0]["messages"] if m["role"] == "user"] == [
                "外层输入"
            ]
        finally:
            host.ctx.unsubscribe(subscription)
            await host.stop()

    asyncio.run(scenario())


def test_runtime_cancelled_close_waiter_keeps_resource_cleanup_alive(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        cleaning, release = asyncio.Event(), asyncio.Event()
        entered, _ = gate_model(host.clients[0], monkeypatch, cleanup=(cleaning, release))
        run = host.bot.runtime.submit("等待取消").run
        await entered.wait()
        closing = asyncio.create_task(host.bot.runtime.close())
        await cleaning.wait()
        closing.cancel()
        with pytest.raises(asyncio.CancelledError):
            await closing
        assert not run.done and not host.clients[0].closed
        release.set()
        await host.bot.runtime.close()
        assert (await run.wait()).status == "cancelled"
        await host.stop()
        assert host.events[-1] == "model.closed" and host.clients[0].closed

    asyncio.run(scenario())


def test_public_run_operations_bind_to_started_bot_and_unbind_on_stop(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        for identity in (RUN_SUBMIT, RUN_ACTIVATE, RUN_CANCEL):
            entry = host.registry.get(identity)
            assert entry.kind == "operation" and callable(entry.target)
            assert entry.register_to == Id("org.aurora.core:registries/operations")
        with pytest.raises(LookupError, match="未绑定"):
            await invoke_operation(host.registry, RUN_SUBMIT, "尚未启动", instance_id="main")
        assert host.clients == []
        await host.start(configure=lambda: seed(host, tools=False))
        entered, release = gate_model(host.clients[0], monkeypatch)
        try:
            with pytest.raises(TypeError):
                await invoke_operation(host.registry, RUN_ACTIVATE)
            with pytest.raises(LookupError, match="未绑定"):
                await invoke_operation(host.registry, RUN_ACTIVATE, instance_id="missing")
            receipt = await invoke_operation(host.registry, RUN_SUBMIT, "公共入口", instance_id="main", sequence=1)
            assert isinstance(receipt, Submission)
            assert receipt.run is await invoke_operation(host.registry, RUN_ACTIVATE, instance_id="main")
            with pytest.raises(ValueError, match="序号"):
                await invoke_operation(host.registry, RUN_SUBMIT, "重复", instance_id="main", sequence=1)
            await entered.wait()
            assert await invoke_operation(host.registry, RUN_CANCEL, "unknown", instance_id="main") is False
            assert not receipt.run.done
            assert await invoke_operation(host.registry, RUN_CANCEL, receipt.run.run_id, instance_id="main") is True
            assert (await receipt.run.wait()).status == "cancelled"
            release.set()
            run = await invoke_operation(host.registry, RUN_ACTIVATE, instance_id="main")
            assert isinstance(run, RunHandle) and (await run.wait()).status == "completed"
            host.bot.owner.stop_accepting()
            with pytest.raises(RuntimeError, match="关闭"):
                await invoke_operation(host.registry, RUN_SUBMIT, "关闭后拒绝", instance_id="main")
        finally:
            release.set()
            await host.stop()
        with pytest.raises(LookupError, match="未绑定"):
            await invoke_operation(host.registry, RUN_CANCEL, "unknown", instance_id="main")

    asyncio.run(scenario())


@pytest.mark.parametrize("other_identity", ["main", "other"])
def test_public_run_operations_route_instances_without_overwriting_owner(tmp_path, monkeypatch, other_identity):
    async def scenario():
        first = setup(tmp_path / "a")
        second = setup(tmp_path / "b")
        # 显式共享分发服务，验证多个装配的选择和重复身份的启动清理。
        for identity in (RUN_CONTROL, RUN_SUBMIT, RUN_ACTIVATE, RUN_CANCEL):
            second.registry.replace(first.registry.get(identity))

        def configure_b():
            seed(second, tools=False)
            second.bot_options["instance_id"] = other_identity

        await first.start(configure=lambda: seed(first, tools=False))
        try:
            if other_identity == "main":
                with pytest.raises(ValueError, match="已经绑定"):
                    await second.start(configure=configure_b)
                assert second.clients[0].closed and not first.clients[0].closed
                run = await invoke_operation(first.registry, RUN_ACTIVATE, instance_id="main")
                assert isinstance(run, RunHandle) and (await run.wait()).status == "completed"
                return
            await second.start(configure=configure_b)
            entered_a, release_a = gate_model(first.clients[0], monkeypatch)
            entered_b, release_b = gate_model(second.clients[0], monkeypatch)
            try:
                run_a = await invoke_operation(first.registry, RUN_ACTIVATE, instance_id="main")
                run_b = await invoke_operation(first.registry, RUN_ACTIVATE, instance_id="other")
                assert isinstance(run_a, RunHandle) and isinstance(run_b, RunHandle)
                assert first.bot.runtime.current is run_a and second.bot.runtime.current is run_b
                await entered_a.wait()
                await entered_b.wait()
                assert await invoke_operation(first.registry, RUN_CANCEL, run_a.run_id, instance_id="other") is False
                assert not run_a.done and not run_b.done
                assert await invoke_operation(first.registry, RUN_CANCEL, run_b.run_id, instance_id="other") is True
                assert (await run_b.wait()).status == "cancelled" and not run_a.done
                release_a.set()
                assert (await run_a.wait()).status == "completed"
                await first.stop()
                with pytest.raises(LookupError):
                    await invoke_operation(second.registry, RUN_ACTIVATE, instance_id="main")
                next_run = await invoke_operation(second.registry, RUN_ACTIVATE, instance_id="other")
                assert isinstance(next_run, RunHandle) and (await next_run.wait()).status == "completed"
            finally:
                release_a.set()
                release_b.set()
                await second.stop()
        finally:
            await first.stop()

    asyncio.run(scenario())


def test_run_operations_are_visible_in_cli_without_starting_assembly(tmp_path, monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")
    output = StringIO()
    data = tmp_path / "unused"
    result = asyncio.run(
        run_cli(
            ["--data-dir", str(data), "id", "list"],
            plugins=(
                adapter_plugin(),
                model_configuration_plugin(),
                litellm_plugin(),
                model_plugin(),
                react_plugin(),
                tools_plugin(),
                defaults_plugin(),
                runtime_plugin(),
                conversation_plugin(),
                commands_plugin(),
            ),
            output=output,
        )
    )
    assert result == 0
    for identity in (RUN_SUBMIT, RUN_ACTIVATE, RUN_CANCEL):
        assert str(identity) in output.getvalue()
    assert not data.exists()


async def cli_setup(root, *, behavior="normal"):
    """为真实 CLI 宿主准备可恢复配置与离线工厂。"""
    host = setup(root, behavior=behavior)

    def configure():
        seed(host)
        if behavior == "tool_timeout":
            host.bot_options["tool_timeout"] = 0.01

    await host.start(configure=configure)
    await host.stop()
    host.clients.clear()
    host.events.clear()
    plugins = (
        adapter_plugin(),
        model_configuration_plugin(),
        litellm_plugin(),
        model_plugin(),
        react_plugin(),
        tools_plugin(),
        defaults_plugin(),
        runtime_plugin(),
        conversation_plugin(),
        commands_plugin(),
        Plugin("cli_fixture", tuple(entry for entry in host.registry.entries() if entry.provider == "test")),
    )
    argv = ["--data-dir", str(root), "--namespace", "org.aurora.bot"]
    return plugins, argv, host.clients, host.events, host.tool_entered


def test_bot_cli_submit_tool_loop_and_activate_restore(tmp_path):
    async def scenario():
        plugins, argv, clients, events, _ = await cli_setup(tmp_path)
        output = StringIO()
        assert (
            await run_cli([*argv, "run", "submit", "你好", "--instance-id", "main"], plugins=plugins, output=output)
            == 0
        )
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        receipt, result = records[0], records[-1]
        assert receipt["event"] == "accepted" and receipt["sequence"] == 1 and receipt["guidance_id"]
        assert result["event"] == "result" and result["status"] == "completed"
        assert {record["run_id"] for record in records} == {receipt["run_id"]}
        assert {record["instance_id"] for record in records} == {"main"}
        model = [record for record in records if record["event"] == "model"]
        assert "".join(record["delta"] for record in model) == "first"
        assert len({record["execution_id"] for record in model}) == 2
        assert any(record["tool_calls"] for record in model)
        assert any(message["role"] == "tool" for message in clients[0].requests[-1]["messages"])
        assert clients[0].closed and events[-2:] == ["tool.closed", "model.closed"]
        output = StringIO()
        assert await run_cli([*argv, "run", "activate", "--instance-id", "main"], plugins=plugins, output=output) == 0
        restored = [json.loads(line) for line in output.getvalue().splitlines()]
        assert restored[0]["run_id"] != receipt["run_id"] and "sequence" not in restored[0]
        assert restored[-1]["status"] == "completed" and clients[1].closed
        assert any(message["role"] == "tool" for message in clients[1].requests[0]["messages"])

    asyncio.run(scenario())


@pytest.mark.parametrize("failure", [False, True])
def test_bot_cli_streams_before_completion_and_reports_failure(tmp_path, monkeypatch, failure):
    from aurora_model import ModelError

    async def scenario():
        plugins, argv, clients, _, _ = await cli_setup(tmp_path)
        emitted, release = asyncio.Event(), asyncio.Event()

        class Output(StringIO):
            def write(self, text):
                count = super().write(text)
                if text.startswith("{") and json.loads(text).get("delta") == "前":
                    emitted.set()
                return count

        async def chunks(self, request):
            yield {"type": "text", "text": "前"}
            await release.wait()
            if failure:
                raise ModelError("测试失败")
            yield {"type": "text", "text": "后"}
            yield {"type": "finish", "reason": "stop"}

        monkeypatch.setattr(FakeModel, "_chunks", chunks)
        output = Output()
        task = asyncio.create_task(
            run_cli([*argv, "run", "submit", "测试", "--instance-id", "main"], plugins=plugins, output=output)
        )
        try:
            await asyncio.wait_for(emitted.wait(), timeout=5)
            assert not task.done() and clients[0].active_streams == 1
            release.set()
            assert await task == (1 if failure else 0)
            records = [json.loads(line) for line in output.getvalue().splitlines()]
            assert "".join(record["delta"] for record in records if record["event"] == "model") == (
                "前" if failure else "前后"
            )
            assert records[-1]["status"] == ("failed" if failure else "completed")
            assert records[-1]["error"] == ("ModelError" if failure else None)
            assert clients[0].closed and clients[0].active_streams == 0
        finally:
            release.set()
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())


def test_bot_cli_cancel_command_targets_current_host_run(tmp_path):
    from aurora_cli.declarations import command_plugin, read_command
    from aurora_cli.execution import execute_command

    async def scenario():
        plugins, argv, clients, events, entered = await cli_setup(tmp_path, behavior="wait")

        async def execute(context):
            submit = read_command(context.registry.get(Id("org.aurora.bot:commands/run/submit")))
            cancel = read_command(context.registry.get(Id("org.aurora.bot:commands/run/cancel")))
            task = asyncio.create_task(execute_command(submit, context, {"payload": "等待", "instance_id": "main"}))
            try:
                await asyncio.wait_for(entered.wait(), timeout=5)
                receipt = json.loads(context.output.getvalue().splitlines()[0])
                await execute_command(cancel, context, {"run_id": "unknown", "instance_id": "main"})
                assert not task.done()
                await execute_command(cancel, context, {"run_id": receipt["run_id"], "instance_id": "main"})
                assert await task == 130
            finally:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)

        extension = command_plugin(
            "cli_cancel", {"cancel_test": {"help": "同宿主取消", "runtime": True, "executor": execute}}
        )
        output = StringIO()
        assert (
            await run_cli([*argv, "org.aurora.cli:commands/cancel_test"], plugins=(*plugins, extension), output=output)
            == 0
        )
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        cancelled = [record["cancelled"] for record in records if record["event"] == "cancel"]
        assert cancelled == [False, True]
        assert [record["status"] for record in records if record["event"] == "result"] == ["cancelled"]
        assert events[-3:] == ["tool.cancelled", "tool.closed", "model.closed"] and clients[0].closed

    asyncio.run(scenario())


def test_bot_cli_interrupt_cancels_tool_and_persists_terminal(tmp_path):
    async def scenario():
        plugins, argv, clients, events, entered = await cli_setup(tmp_path, behavior="wait")
        output = StringIO()
        task = asyncio.create_task(
            run_cli([*argv, "run", "submit", "等待", "--instance-id", "main"], plugins=plugins, output=output)
        )
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            records = [json.loads(line) for line in output.getvalue().splitlines()]
            assert records[-1]["event"] == "result" and records[-1]["status"] == "cancelled"
            assert events[-3:] == ["tool.cancelled", "tool.closed", "model.closed"]
            assert clients[0].closed
            restored = setup(tmp_path)
            await restored.start()
            try:
                assert restored.bot.agent is not None
                state = cast(dict, restored.ctx.get(RUN, location={"instance_id": "main"}))
                assert state["status"] == "cancelled" and state["run_id"] == records[-1]["run_id"]
            finally:
                await restored.stop()
            resumed_output = StringIO()
            assert (
                await run_cli(
                    [*argv, "run", "activate", "--instance-id", "main"], plugins=plugins, output=resumed_output
                )
                == 0
            )
            resumed = [json.loads(line) for line in resumed_output.getvalue().splitlines()]
            assert resumed[-1]["status"] == "completed" and resumed[-1]["run_id"] != records[-1]["run_id"]
            assert events.count("tool.executed") == 1
            messages = clients[1].requests[0]["messages"]
            observations = [json_content(message) for message in messages if message["role"] == "tool"]
            assert len(observations) == 1 and observations[0]["status"] == "cancelled"
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())


def test_bot_cli_output_failure_releases_subscription_and_run(tmp_path):
    from aurora_bot.cli import submit
    from aurora_cli.declarations import CommandContext

    async def scenario():
        host = setup(tmp_path)
        subscriptions = []
        subscribe = host.ctx.subscribe

        def tracked(callback, **filters):
            handle = subscribe(callback, **filters)
            subscriptions.append(handle)
            return handle

        host.registry.replace(
            RegistryEntry(Id("org.aurora.core:operations/ctx/subscribe"), "operation", tracked, "test")
        )

        class BrokenOutput(StringIO):
            def write(self, text):
                raise BrokenPipeError("输出已关闭")

        await host.start(configure=lambda: seed(host))
        try:
            with pytest.raises(BrokenPipeError):
                await submit(CommandContext(tmp_path, BrokenOutput(), host.registry, ()), "测试", instance_id="main")
            assert host.bot.runtime.current is None
            assert len(subscriptions) == 1 and not host.ctx.unsubscribe(subscriptions[0])
            assert host.clients[0].active_streams == 0
        finally:
            await host.stop()

    asyncio.run(scenario())


def test_bot_cli_sigint_returns_130_after_stream_cleanup(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    launcher = """
import asyncio
import importlib
import json
import runpy
import signal
import sys
from pathlib import Path
from aurora_model.testing import FakeModel

source = runpy.run_path(sys.argv[1])
entry = importlib.import_module("aurora_cli.main")

class Output:
    def write(self, text):
        sys.stdout.write(text)
        if text.startswith("{") and json.loads(text).get("delta") == "部分输出":
            asyncio.get_running_loop().call_soon(signal.raise_signal, signal.SIGINT)
        return len(text)
    def flush(self):
        sys.stdout.flush()

async def chunks(self, request):
    yield {"type": "text", "text": "部分输出"}
    await asyncio.Event().wait()

async def run():
    plugins, argv, clients, events, _ = await source["cli_setup"](Path(sys.argv[2]))
    FakeModel._chunks = chunks
    try:
        return await source["run_cli"](
            [*argv, "run", "submit", "测试中断", "--instance-id", "main"], plugins=plugins, output=Output()
        )
    finally:
        assert clients[0].active_streams == 0 and clients[0].closed
        assert events[-2:] == ["tool.closed", "model.closed"]

entry.run_cli = run
raise SystemExit(entry.main())
"""
    result = subprocess.run(
        [sys.executable, "-c", launcher, str(Path(__file__).resolve()), str(tmp_path)],
        cwd=Path(__file__).resolve().parents[2],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        timeout=15,
    )
    assert result.returncode == 130, result.stderr
    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert records[-1]["status"] == "cancelled" and records[-1]["event"] == "result"
    assert any(record.get("delta") == "部分输出" for record in records)
    snapshot = json.loads((tmp_path / "framework" / "ctx.json").read_text(encoding="utf-8"))
    run = next(entry["value"] for entry in snapshot["entries"] if entry["id"] == str(RUN))
    assert run["status"] == "cancelled" and run["run_id"] == records[-1]["run_id"]


@pytest.mark.parametrize("behavior,code", [("tool_failure", "tool_failed"), ("tool_timeout", "timeout")])
def test_bot_cli_tool_errors_are_observed_and_survive_restart(tmp_path, behavior, code):
    async def scenario():
        plugins, argv, clients, events, _ = await cli_setup(tmp_path, behavior=behavior)
        output = StringIO()
        assert (
            await run_cli([*argv, "run", "submit", "执行工具", "--instance-id", "main"], plugins=plugins, output=output)
            == 0
        )
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        terminal = [
            record["state"] for record in records if record["event"] == "run" and record["state"]["status"] != "running"
        ]
        assert len(terminal) == 1 and terminal[0]["status"] == records[-1]["status"] == "completed"
        assert len(clients[0].requests) == 2
        messages = clients[0].requests[-1]["messages"]
        observation = json_content(next(message for message in messages if message["role"] == "tool"))
        assert observation["status"] == "failed" and observation["error"]["code"] == code
        assert events[-2:] == ["tool.closed", "model.closed"] and clients[0].closed
        if behavior == "tool_timeout":
            assert events.index("tool.cancelled") < events.index("tool.closed")
        restored_output = StringIO()
        assert (
            await run_cli([*argv, "run", "activate", "--instance-id", "main"], plugins=plugins, output=restored_output)
            == 0
        )
        restored_messages = clients[1].requests[0]["messages"]
        assert restored_messages[: len(messages)] == messages
        assert events.count("tool.executed") == 1
        assert json.loads(restored_output.getvalue().splitlines()[-1])["status"] == "completed"

    asyncio.run(scenario())


def test_conversation_http_receipts_validation_disconnect_and_restart(tmp_path):
    async def scenario():
        host = setup(tmp_path, behavior="wait")
        await host.start(configure=lambda: seed(host))
        contract = describe_contract(extensions=[describe_conversation()])
        Draft202012Validator.check_schema(contract)

        def validate(name, body):
            Draft202012Validator({"$defs": contract["$defs"], "$ref": f"#/$defs/{name}"}).validate(body)

        async with ClientSession() as session:
            try:
                async with (
                    serve(host.registry, keys=[], port=0) as url,
                    session.post(url + "/conversation/info", json={}) as response,
                ):
                    assert response.status == 404
                async with serve(host.registry, keys=[], endpoints=[CONVERSATION], port=0) as url:

                    async def call(action, payload, expected=200):
                        binding = contract["http"][f"conversation{action}"]
                        async with session.post(url + binding["path"], json=payload) as response:
                            assert response.status == expected, await response.text()
                            body = await response.json()
                        validate(f"Conversation{action}Response" if expected == 200 else "ErrorResponse", body)
                        return body.get("result", body.get("error"))

                    info = await call("Info", {})
                    assert info["instance_ids"] == ["main"]
                    scope = {"session_id": info["session_id"], "instance_id": "main"}
                    message = {**scope, "request_id": "one", "text": "开始"}
                    for invalid in (
                        {},
                        {**message, "text": " "},
                        {**message, "extra": 1},
                        {**message, "request_id": 7},
                    ):
                        await call("Submit", invalid, 400)
                    assert await call("Submit", {**message, "instance_id": "absent"}, 404)
                    first, duplicate = await asyncio.gather(call("Submit", message), call("Submit", message))
                    assert first == duplicate and first["accepted"] is True
                    await asyncio.wait_for(host.tool_entered.wait(), 2)
                    conflict = await call("Submit", {**message, "text": "不同内容"}, 409)
                    assert conflict["code"] == "request_conflict"
                    second = await call("Submit", {**message, "request_id": "two", "text": "运行中引导"})
                    assert first["run_id"] == second["run_id"] and first["guidance_id"] != second["guidance_id"]
                    assert (await call("Query", {**scope, "request_id": "one"}))["run_status"] == "pending"
                    assert (await call("Cancel", {**scope, "run_id": "unknown"}))["cancelled"] is False
                    await call("Cancel", {**scope, "instance_id": "absent", "run_id": first["run_id"]}, 404)
                    async with session.post(
                        url + "/conversation/submit", json=message, headers={"Origin": "http://localhost"}
                    ) as response:
                        assert response.status == 403
                # API 退出只停止观察，装配仍持有运行任务。
                assert host.bot.runtime.current is not None and not host.bot.runtime.current.done
                async with serve(host.registry, keys=[], endpoints=[CONVERSATION], port=0) as url:
                    assert await call("Submit", message) == first
                    assert (await call("Cancel", {**scope, "run_id": first["run_id"]}))["cancelled"] is True
                    assert "tool.cancelled" in host.events
                    assert (await call("Query", {**scope, "request_id": "one"}))["run_status"] == "cancelled"
                    assert (await call("Cancel", {**scope, "run_id": first["run_id"]}))["cancelled"] is False
            finally:
                await host.stop()
            restored = setup(tmp_path)
            await restored.start()
            try:
                async with serve(restored.registry, keys=[], endpoints=[CONVERSATION], port=0) as url:
                    new_info = await call("Info", {})
                    assert new_info["session_id"] != info["session_id"]
                    for action, data in (
                        ("Submit", message),
                        ("Query", {**scope, "request_id": "one"}),
                        ("Cancel", {**scope, "run_id": first["run_id"]}),
                    ):
                        assert (await call(action, data, 409))["code"] == "session_expired"
                    assert restored.clients[0].requests == [] and restored.bot.runtime.current is None
                    assert (
                        await call("Query", {**scope, "session_id": new_info["session_id"], "request_id": "one"}, 404)
                    )["code"] == "not_found"
                    assert restored.ctx.list(key=AGENTS)
            finally:
                await restored.stop()

    asyncio.run(scenario())


def test_typescript_direct_conversation_uses_real_bot_runtime(tmp_path):
    async def scenario():
        host = setup(tmp_path, behavior="wait")
        await host.start(configure=lambda: seed(host))
        process = None
        try:
            async with serve(host.registry, keys=[], endpoints=[CONVERSATION], port=0) as url:
                process = await asyncio.create_subprocess_exec(
                    "node",
                    str(Path(__file__).resolve().parents[1] / "fixtures/conversation_client_process.mjs"),
                    url,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                output, errors = await asyncio.wait_for(process.communicate(), 15)
                assert process.returncode == 0, errors.decode("utf-8")
                assert json.loads(output) == {"status": "cancelled"}
                assert host.bot.runtime.current is None
                assert host.events.count("tool.executed") == 1 and "tool.cancelled" in host.events
        finally:
            if process is not None and process.returncode is None:
                process.kill()
                await process.communicate()
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("outcome", ["completed", "failed", "cancelled"])
def test_compaction_failure_preserves_execution_failure_and_releases_ownership(tmp_path, monkeypatch, outcome):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host, tools=False))
        original = asyncio.CancelledError() if outcome == "cancelled" else ValueError("执行失败")
        cleanup = RuntimeError("清理失败")

        async def execute(request):
            if outcome != "completed":
                raise original

        def compact():
            raise cleanup

        with monkeypatch.context() as patch:
            patch.setattr(host.bot.agent, "_run", execute)
            patch.setattr(host.bot.owner, "_compact", compact)
            expected = cleanup if outcome == "completed" else original
            with pytest.raises(type(expected)) as raised:
                await host.bot.activate(ExecutionRequest("cleanup-test"))
            assert raised.value is expected
            if outcome != "completed":
                assert raised.value.__cause__ is cleanup
            assert not host.bot.owner._executing
        await host.stop()

    asyncio.run(scenario())
