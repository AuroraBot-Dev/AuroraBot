"""内置控制插件：显式连接实例，以 ctx 共享业务数据。"""

from aurora_core.components import ComponentFactory, InstanceExport, bind_by_name
from aurora_core.ctx import StateKey
from aurora_core.discovery import Plugin
from aurora_core.hooks import HookSlot

from . import _meta
from ._meta import CONTROL_STATE
from .calls import CallFrame, MissingCallOutput
from .components import Branch, Controller, LoopLimitExceeded, Parallel, Serial, While
from .execution import (
    ExecutionLink,
    ExecutionPlug,
    ExecutionRequest,
    ExecutionSlot,
    InstanceStateBinding,
    StateBinding,
    _accept_execution,
    component_entries,
    execution_slot_entry,
)


def _factory(component, *, parameters=(), bind=None):
    def create(*, ctx, hooks, instance_id, states, options):
        slot = ExecutionSlot(
            component.definition_id, hooks, instance_id=instance_id, states=states, slot_id=component.children_id
        )
        return component(ctx, slot, **{name: options[name] for name in parameters})

    def export(instance):
        plug = instance.plug
        return InstanceExport(plugs={plug.execute_id: plug}, slots={instance.slot.children_id: instance.slot})

    return ComponentFactory(create, export, plugs=(component.execute,), bind=bind)


def plugin() -> Plugin:
    """导出四种控制组件，分支选择与循环条件借用显式资源。"""
    targets = {CONTROL_STATE: StateKey(persistent=False), _meta.CONTROL_EXECUTE: Controller.execute}
    for component in (Controller, Serial, Branch, While, Parallel):
        targets[component.definition_id] = component
        targets[component.children_id] = HookSlot(_accept_execution)
    return _meta.control_plugin(
        targets=targets,
        components={
            "serial": _factory(Serial),
            "branch": _factory(Branch, bind=bind_by_name),
            "while": _factory(While, parameters=("max_iterations",), bind=bind_by_name),
            "parallel": _factory(Parallel, parameters=("concurrency",)),
        },
    )


__all__ = [
    "CONTROL_STATE",
    "Branch",
    "CallFrame",
    "Controller",
    "ExecutionLink",
    "ExecutionPlug",
    "ExecutionRequest",
    "ExecutionSlot",
    "InstanceStateBinding",
    "LoopLimitExceeded",
    "MissingCallOutput",
    "Parallel",
    "Serial",
    "StateBinding",
    "While",
    "component_entries",
    "execution_slot_entry",
    "plugin",
]
