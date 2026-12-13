"""读取集中装配配置，按显式组件导出建立生命周期连接。"""

import tomllib
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from aurora_config.schema import ConfigSchema
from aurora_config.templates import read_toml
from aurora_control import ExecutionPlug, ExecutionRequest, ExecutionSlot, InstanceStateBinding, StateBinding
from aurora_control.calls import CallHandler
from aurora_control.components import Serial, SerialProgress
from aurora_core.components import ComponentInstance, InstanceExport
from aurora_core.ctx import Context, StateAddress
from aurora_core.discovery import Plugin
from aurora_core.hooks import HookConnection, HookConnections
from aurora_core.ids import Id
from aurora_core.lifecycle import CLEAN, CONFIG, PREPARE, START, STOP, LifecycleComponent
from aurora_core.registry import DefinitionRegistry
from aurora_core.storage import StorageService

_ENDPOINT = {
    "type": "object",
    "required": ["instance", "id"],
    "additionalProperties": False,
    "properties": {"instance": {"type": "string", "minLength": 1}, "id": {"type": "string", "format": "aurora-id"}},
}
_RESOURCE = {
    "type": "object",
    "required": ["instance", "export"],
    "additionalProperties": False,
    "properties": {"instance": {"type": "string"}, "export": {"type": "string"}},
}
_STATE_ADDRESS = {
    "type": "object",
    "required": ["key", "scope"],
    "additionalProperties": False,
    "properties": {
        "key": {"type": "string", "format": "aurora-id"},
        "scope": {"enum": ["instance", "run"]},
        "location": {"type": "object", "additionalProperties": {"type": "string"}, "default": {}},
    },
}
ASSEMBLY_SCHEMA = ConfigSchema(
    {
        "type": "object",
        "required": ["schema_version", "plugins", "instances"],
        "additionalProperties": False,
        "properties": {
            "schema_version": {"const": 2},
            "plugins": {"type": "array", "items": {"type": "string", "minLength": 1}, "uniqueItems": True},
            "state_addresses": {"type": "object", "additionalProperties": _STATE_ADDRESS, "default": {}},
            "instances": {
                "type": "object",
                "additionalProperties": {
                    "type": "object",
                    "required": ["plugin", "component"],
                    "additionalProperties": False,
                    "properties": {
                        "plugin": {"type": "string"},
                        "component": {"type": "string"},
                        "options": {"type": "object", "default": {}},
                        "resources": {
                            "type": "object",
                            "default": {},
                            "additionalProperties": {
                                "oneOf": [_RESOURCE, {"type": "object", "additionalProperties": _RESOURCE}]
                            },
                        },
                        "states": {
                            "type": "object",
                            "default": {},
                            "additionalProperties": {
                                **_STATE_ADDRESS,
                                "type": ["object", "string"],
                                "minLength": 1,
                            },
                        },
                        "depends_on": {"type": "array", "items": {"type": "string"}, "default": []},
                    },
                },
            },
            "collection_connections": {
                "type": "array",
                "default": [],
                "items": {
                    "type": "object",
                    "required": ["collection", "slot"],
                    "additionalProperties": False,
                    "properties": {
                        "collection": {"type": "string"},
                        "slot": _ENDPOINT,
                        "priority": {"type": "integer", "default": 0},
                    },
                },
            },
            "connections": {
                "type": "array",
                "default": [],
                "items": {
                    "type": "object",
                    "required": ["plug", "slot"],
                    "additionalProperties": False,
                    "properties": {"plug": _ENDPOINT, "slot": _ENDPOINT, "priority": {"type": "integer", "default": 0}},
                },
            },
        },
    }
)


@dataclass(frozen=True)
class AssemblyPlan:
    """已校验的装配输入；实例化之前不运行组件方法。"""

    plugins: tuple[str, ...]
    instances: Mapping[str, Any]
    connections: Sequence[Mapping[str, Any]]
    collection_connections: Sequence[Mapping[str, Any]] = ()

    @classmethod
    def parse(cls, value: object) -> "AssemblyPlan":
        """在装配文件内展开具名状态地址，计划与运行图只使用完整地址。"""
        data = cast(dict[str, Any], ASSEMBLY_SCHEMA.parse(value))
        addresses = data["state_addresses"]
        for name, spec in data["instances"].items():
            for role, binding in spec["states"].items():
                if isinstance(binding, str):
                    if binding not in addresses:
                        raise ValueError(f"实例 {name} 的状态角色 {role} 引用了未声明的地址 {binding}")
                    spec["states"][role] = deepcopy(addresses[binding])
        return cls(tuple(data["plugins"]), data["instances"], data["connections"], data["collection_connections"])

    @property
    def instance_addresses(self) -> frozenset[StateAddress]:
        """仅收集实例实际绑定的固定地址，运行期地址由执行身份决定。"""
        return frozenset(
            _state_address(binding)
            for spec in self.instances.values()
            for binding in spec["states"].values()
            if binding["scope"] == "instance"
        )

    def assemble(self, plugins: Sequence[Plugin], services: Mapping[str, Any]) -> "RuntimeGraph":
        """先创建并显式导出所有实例，再绑定资源、连接方法与执行端口。"""
        services = dict(services, instance_addresses=self.instance_addresses)
        enabled = {plugin.name: plugin for plugin in plugins if plugin.name in self.plugins}
        instances: dict[str, ComponentInstance] = {}
        components = []
        connections = []
        members = {}

        def publish(collection, exports):
            members[collection] = exports
            for rule in self.collection_connections:
                if rule["collection"] != collection:
                    continue
                slot_ref = rule["slot"]
                slot = instances[slot_ref["instance"]].exports.slots[Id(slot_ref["id"])]
                for member in exports.values():
                    for plug in member.plugs.values():
                        link = slot.connect(plug, priority=rule["priority"])
                        connections.append(link.connection)

        for name, spec in self.instances.items():
            export = enabled[spec["plugin"]].components[spec["component"]]
            states = {}
            for role, binding in spec["states"].items():
                address = _state_address(binding)
                binding_type = InstanceStateBinding if binding["scope"] == "instance" else StateBinding
                states[role] = binding_type(address.key, address.location)
            options = spec["options"]
            if export.declaration.options is not None:
                options = ConfigSchema(export.declaration.options).parse(options)
            component = export.create(
                dict(services, publish_members=lambda members, owner=name: publish(owner, members)),
                instance_id=name,
                options=options,
                states=states,
            )
            instances[name] = component
            components.append(LifecycleComponent(name, tuple(spec["depends_on"]), component.exports.stop_accepting))

        for name, spec in self.instances.items():
            resources = _resolve_resources(instances, name, spec["resources"])
            instances[name].bind(resources)

        hooks: HookConnections = services["hooks"]
        lifecycle = _LifecycleCalls(hooks)
        for connection in self.connections:
            connections.append(_connect(instances, hooks, services["ctx"], lifecycle, connection))

        bindings = {
            name: {key: spec[key] for key in ("plugin", "component", "states", "resources")}
            for name, spec in self.instances.items()
        }
        return RuntimeGraph(instances, tuple(components), connections, members, bindings)


def _state_address(binding: Mapping[str, Any]) -> StateAddress:
    return StateAddress(Id(binding["key"]), tuple(sorted(binding["location"].items())))


def _resolve_resources(
    instances: Mapping[str, ComponentInstance], consumer: str, references: Mapping[str, Any]
) -> dict[str, object]:
    """按消费方声明区分单个资源和具名映射，查找失败时保留接线两端。"""

    def resolve(role: str, reference: Mapping[str, str]) -> object:
        provider, export = reference["instance"], reference["export"]
        try:
            return instances[provider].exports.resources[export]
        except KeyError as error:
            raise KeyError(f"找不到装配资源：{consumer}.resources.{role} → {provider}.{export}") from error

    maps = instances[consumer].declaration.resource_maps
    resources = {}
    for role, reference in references.items():
        if role in maps:
            resources[role] = {key: resolve(f"{role}[{key!r}]", item) for key, item in reference.items()}
        else:
            resources[role] = resolve(role, reference)
    return resources


class _LifecycleCalls:
    """按生命周期槽的归属实例配对配置与清理、准备与停止。"""

    def __init__(self, hooks: HookConnections) -> None:
        self.hooks = hooks
        self.run_id = f"lifecycle-{uuid4().hex}"
        self.partial: dict[tuple[str, Id], set[str]] = {}

    async def activate(
        self, link: HookConnection, port: ExecutionPlug, instance: object, resume: SerialProgress | None
    ) -> None:
        request = ExecutionRequest(self.run_id)
        if not isinstance(instance, Serial) or link.slot == START:
            await port(request, source=link)
            return
        progress = resume or SerialProgress()
        progress.selected = self.partial.get((link.slot_instance, link.slot))
        with instance.track(request, progress):
            try:
                await port(request, source=link)
            except BaseException:
                if link.slot in (CONFIG, PREPARE):
                    rollback = CLEAN if link.slot == CONFIG else STOP
                    owner = link.slot_instance
                    # 多入口没有唯一对应关系，保留各入口自己的收尾规则。
                    if len(self.hooks.for_slot(link.slot, owner)) == len(self.hooks.for_slot(rollback, owner)) == 1:
                        self.partial[owner, rollback] = progress.attempted
                raise


def _connect(
    instances: Mapping[str, ComponentInstance],
    hooks: HookConnections,
    ctx: Context,
    calls: _LifecycleCalls,
    connection: Mapping[str, Any],
) -> HookConnection:
    plug_ref, slot_ref = connection["plug"], connection["slot"]
    plug_id, slot_id = Id(plug_ref["id"]), Id(slot_ref["id"])
    target = instances[plug_ref["instance"]].exports.plugs[plug_id]
    owner = instances[slot_ref["instance"]]
    priority = connection["priority"]
    lifecycle = slot_id in (CONFIG, PREPARE, START, STOP, CLEAN)
    slot = None if lifecycle else owner.exports.slots[slot_id]
    if lifecycle or isinstance(slot, ExecutionSlot):
        if isinstance(target, ExecutionPlug):
            port = target
        else:
            interface = ctx.registry.get(plug_id).interface
            port = ExecutionPlug(
                interface if isinstance(interface, Id) else plug_id,
                CallHandler(ctx, target, use_frame=False),
                instance_id=plug_ref["instance"],
                port_id=plug_id,
            )
        if isinstance(slot, ExecutionSlot):
            return slot.connect(port, priority=priority).connection

        instance = instances[plug_ref["instance"]].instance
        resume = SerialProgress() if slot_id in (STOP, CLEAN) else None

        async def activate() -> None:
            await calls.activate(link, port, instance, resume)

        target = activate
    link = hooks.connect(
        slot_id,
        plug_id,
        slot_instance=slot_ref["instance"],
        handler_instance=plug_ref["instance"],
        target=target,
        priority=priority,
    )
    return link


@dataclass(frozen=True)
class RuntimeGraph:
    """本次装配的实际对象与生命周期组件；连接保存在同一宿主的 hooks 中。"""

    instances: Mapping[str, ComponentInstance]
    components: tuple[LifecycleComponent, ...]
    connections: list[HookConnection] = field(default_factory=list)
    members: dict[str, Mapping[str, InstanceExport]] = field(default_factory=dict)
    bindings: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)


def read_assembly(path: Path) -> AssemblyPlan:
    """在插件发现之前读取，错误保留文件来源。"""
    try:
        return AssemblyPlan.parse(read_toml(path.resolve()))
    except (ValueError, TypeError) as error:
        raise ValueError(f"装配配置 {path}：{error}") from None


def configuration_component(
    registry: DefinitionRegistry, ctx: Context, hooks: HookConnections, storage: StorageService
) -> LifecycleComponent:
    """程序化宿主显式选用配置服务预设；文件装配模式由自己的清单决定是否创建它。"""
    from aurora_config.service import plugin

    plan = AssemblyPlan.parse(
        tomllib.loads(files("aurora_config").joinpath("assembly.toml").read_text(encoding="utf-8"))
    )
    (component,) = plan.assemble(
        [plugin()], {"registry": registry, "ctx": ctx, "hooks": hooks, "storage": storage}
    ).components
    return component
