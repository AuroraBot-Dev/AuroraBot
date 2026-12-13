"""通过默认装配验证每轮视图、离线工具结果、直接交流和宿主恢复。"""

import asyncio
import json
from dataclasses import replace
from typing import cast

import pytest
from aurora_bot.conversation import CONVERSATION, ConversationEndpoint
from aurora_bot.runtime import MESSAGES, WORK
from aurora_control import ExecutionPlug
from aurora_tools.execution import ToolInstance, ToolSpec
from aurora_world.configuration import plugin as configuration_plugin
from aurora_world.records import plugin as records_plugin
from aurora_world.sources import plugin as world_plugin

from tests.fixtures.bot import COMPONENT, TOOL, seed, setup
from tests.fixtures.bot_graph import bot_options, configure_bot


def view(request):
    return json.loads(next(message["content"] for message in request["messages"] if message["role"] == "user"))


@pytest.mark.parametrize("streaming", [False, True])
def test_tool_changes_refresh_view_without_persisting_snapshots_and_restore(tmp_path, streaming):
    async def scenario():
        plugins = (records_plugin(), world_plugin(), configuration_plugin())
        host = setup(tmp_path, extra_plugins=plugins)
        records = host.bot.world_records
        assert records is not None
        records.select("weather", "weather")

        async def factory(*, ctx, storage, instance_id, input_state, output_state, owner, resources, config):
            async def execute(request):
                call = input_state.get(ctx, request)
                records.append(source_id="workshop", message_id="checked", payload="检查完成")
                records.append(source_id="weather", message_id="after", payload={"temperature": 20})
                output_state.set(ctx, request, config["prefix"] + call["arguments"]["text"])

            return ToolInstance(
                ExecutionPlug(
                    COMPONENT, execute, {"input": input_state, "output": output_state}, instance_id=instance_id
                )
            )

        entry = host.registry.get(TOOL)
        spec = entry.target
        assert isinstance(spec, ToolSpec)
        host.registry.replace(replace(entry, target=ToolSpec(spec.component, spec.definition, factory=factory)))

        def configure():
            seed(host.ctx)
            configure_bot(
                host.ctx,
                {**cast(dict, bot_options(host.ctx)), "streaming": streaming, "system_prompt": "保持稳定的规则"},
            )

        await host.start(configure=configure)
        try:
            initial = records.append(source_id="workshop", message_id="alarm", payload="需要检查").record
            records.append(source_id="weather", message_id="before", payload={"temperature": 18})
            endpoint = host.registry.get(CONVERSATION).target
            assert isinstance(endpoint, ConversationEndpoint)
            status, receipt = await endpoint.handle(
                "conversationSubmit",
                {"session_id": endpoint.session_id, "instance_id": "main", "request_id": "direct", "text": "请检查"},
            )
            assert status == 200 and receipt["result"]["accepted"]
            run = host.bot.runtime.current
            assert run is not None and (await run.wait()).status == "completed"
            first, second = host.clients[0].requests
            assert first["messages"][0] == {"role": "system", "content": "保持稳定的规则"}
            assert view(first)["events"]["records"][0]["record_id"] == initial.record_id
            assert json.loads(view(first)["environment"]["records"][-1]["text"]) == {"temperature": 18}
            assert view(second)["events"]["records"][-1]["text"] == "检查完成"
            assert json.loads(view(second)["environment"]["records"][-1]["text"]) == {"temperature": 20}
            assert [message["role"] for message in second["messages"]] == [
                "system",
                "user",
                "user",
                "assistant",
                "tool",
            ]
            assert second["messages"][2]["content"] == "请检查"
            assistant, tool = second["messages"][-2:]
            assert "tool_calls" in assistant and "tool_call_id" in tool
            assert assistant["tool_calls"][0]["id"] == tool["tool_call_id"]
            history = cast(dict, host.ctx.get(MESSAGES, location={"instance_id": "main"}))
            assert [item["content"] for item in history["messages"] if item["role"] == "user"] == ["请检查"]
            assert all(dict(address.location).get("part") != "model_input" for address in host.ctx.list(key=WORK))
        finally:
            await host.stop()
        snapshot = (tmp_path / "framework/ctx.json").read_text(encoding="utf-8")
        assert "business_context" not in snapshot

        host = setup(tmp_path, extra_plugins=(records_plugin(), world_plugin(), configuration_plugin()))
        await host.start()
        try:
            assert not host.clients[0].requests
            assert host.ctx.get(MESSAGES, location={"instance_id": "main"}) == history
            assert (await host.bot.runtime.submit("继续查看").run.wait()).status == "completed"
            request = host.clients[0].requests[0]
            assert view(request)["events"]["records"][-1]["text"] == "检查完成"
            assert len([message for message in request["messages"] if message["role"] == "user"]) == 3
        finally:
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("with_world,enabled", [(False, True), (True, False)])
def test_direct_input_works_without_world_or_with_view_disabled(tmp_path, with_world, enabled):
    async def scenario():
        plugins = (records_plugin(), world_plugin(), configuration_plugin()) if with_world else ()
        host = setup(tmp_path, extra_plugins=plugins)

        def configure():
            seed(host.ctx, tools=False)
            configure_bot(host.ctx, {**cast(dict, bot_options(host.ctx)), "context_view": {"enabled": enabled}})

        await host.start(configure=configure)
        try:
            assert (await host.bot.runtime.submit("直接交流").run.wait()).status == "completed"
            assert host.clients[0].requests[0]["messages"] == [{"role": "user", "content": "直接交流"}]
            if not with_world:
                assert host.bot.world_records is None
                assert not (tmp_path / "namespaces/ns-org.aurora.world/events.sqlite3").exists()
        finally:
            await host.stop()

    asyncio.run(scenario())
