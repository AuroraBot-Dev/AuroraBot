"""默认 Bot 集成测试共用的离线模型、回显工具与配置。"""

import asyncio
import json
import tomllib
from importlib.resources import files

from aurora_bot.runtime import AGENTS
from aurora_control import ExecutionPlug, component_entries
from aurora_core import plug as declare_plug
from aurora_core.bootstrap import bootstrap
from aurora_core.discovery import load_plugins, register_plugins
from aurora_core.ids import Id
from aurora_core.lifecycle import install_lifecycle_slots
from aurora_core.registry import RegistryEntry
from aurora_model.config import BINDINGS
from aurora_model.config import CONFIG as MODEL_CONFIG
from aurora_model.contract import Message
from aurora_model.registry import ADAPTERS, ModelAdapter
from aurora_model.testing import FakeModel, FakeReply
from aurora_tools.contract import ToolDefinition
from aurora_tools.execution import TOOLS, ToolInstance, ToolSpec

from tests.fixtures.bot_graph import FixtureHost

ADAPTER = Id("dev.assembly:adapters/fake")
TOOL = Id("dev.assembly:tools/echo")
COMPONENT = Id("dev.assembly:handlers/echo")


def json_content(message: Message) -> dict:
    """读取模型请求里预期为 JSON 文本的消息。"""
    content = message["content"]
    assert isinstance(content, str)
    return json.loads(content)


def observation(request):
    """解析模型请求中第一条用户消息的 JSON 观察。"""
    return json.loads(next(message["content"] for message in request["messages"] if message["role"] == "user"))


def settings(*, tools=True):
    return {
        "instance_id": "main",
        "model_role": "reasoning",
        "tools": [{"tool": str(TOOL), "instance_id": "echo", "config": {"prefix": "工具:"}}] if tools else [],
    }


def seed(host: FixtureHost, *, tools=True, credential=False, model="first"):
    host.bot_options = settings(tools=tools)
    profile = {"adapter": str(ADAPTER), "model": model}
    if credential:
        profile["credential"] = "MODEL_TEST_KEY"
    host.ctx.set(MODEL_CONFIG, {"primary": profile, "secondary": {"adapter": str(ADAPTER), "model": "second"}})
    host.ctx.set(BINDINGS, {"reasoning": "primary"})


def setup(
    root,
    *,
    behavior="normal",
    capabilities=None,
    secret="runtime-secret",
    extra_plugins=(),
    assembly_options=None,
    extra_components=None,
) -> FixtureHost:
    """创建独立宿主，模型和工具的调用记录随宿主保留。"""
    registry = bootstrap()
    base = tomllib.loads(files("aurora_bot").joinpath("presets/simple.toml").read_text(encoding="utf-8"))["plugins"]
    selected = load_plugins(
        explicit=extra_plugins,
        enabled=tuple(
            dict.fromkeys(
                [
                    *base,
                    "aurora_bot.notes",
                    "aurora_bot.actions",
                    "aurora_bot.self_control",
                    "aurora_bot.world_view",
                    "aurora_world.records",
                    *(p.name for p in extra_plugins),
                ]
            )
        ),
    )
    register_plugins(registry, selected)
    install_lifecycle_slots(registry)
    host = FixtureHost(registry, root, workspace_root=root)
    close_attempts = []

    class Client(FakeModel):
        async def aclose(self):
            close_attempts.append("model")
            if behavior == "close_failure" and len(close_attempts) == 1:
                raise RuntimeError("模型关闭失败")
            await super().aclose()
            host.events.append("model.closed")

    async def model_factory(config, *, api_key=None):
        host.model_calls.append((config, api_key))
        host.events.append("model.created")

        def respond(request):
            if (
                behavior == "quiet"
                or not request.get("tools")
                or any(message["role"] == "tool" for message in request["messages"])
            ):
                return FakeReply((config.model,))
            return FakeReply(tool_calls=({"id": "echo-1", "name": "echo", "arguments": {"text": "你好"}},))

        client = Client(respond, capabilities=capabilities)
        host.clients.append(client)
        return client

    async def tool_factory(*, ctx, storage, instance_id, owner, resources, config):
        host.events.append("tool.created")

        @declare_plug(f"{COMPONENT}/execute")
        async def execute(call):
            assert isinstance(call, dict)
            host.events.append("tool.executed")
            if behavior == "tool_failure":
                raise RuntimeError("验收工具失败")
            if behavior in ("wait", "tool_timeout"):
                try:
                    host.tool_entered.set()
                    await asyncio.Event().wait()
                finally:
                    host.events.append("tool.cancelled")
            return config["prefix"] + call["arguments"]["text"]

        async def close():
            host.events.append("tool.closed")
            storage.set("dev.assembly", "last_close", instance_id)
            ctx.set(AGENTS, "工具最后写入", location={"instance_id": "main", "part": "last_close"})

        return ToolInstance(
            ExecutionPlug.from_function(COMPONENT, execute, ctx=ctx, instance_id=instance_id),
            close,
        )

    async def placeholder(request):
        raise AssertionError("应调用工厂创建的实例")

    registry.register(
        RegistryEntry(ADAPTER, "adapter", ModelAdapter("chat", model_factory), "test", register_to=ADAPTERS)
    )
    registry.register_many(component_entries(COMPONENT, placeholder, placeholder, provider="test"))
    definition: ToolDefinition = {
        "name": "echo",
        "description": "回显",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
    }
    registry.register(
        RegistryEntry(TOOL, "tool", ToolSpec(COMPONENT, definition, factory=tool_factory), "test", register_to=TOOLS)
    )
    host.initialize_fixture(selected, secret=secret, options=assembly_options, components=extra_components)
    if any(plugin.name == "aurora_world.records" for plugin in extra_plugins):
        from aurora_world import WorldRecords

        host.bot.world_records = WorldRecords(host.ctx, host.storage)
    return host
