"""为借用单一产品服务的工具创建独立执行插头。"""

from dataclasses import dataclass
from typing import Any, cast

from aurora_control import ExecutionPlug, ExecutionRequest, StateBinding
from aurora_core import Id
from aurora_core.ctx import Context
from aurora_tools.contract import ToolCall
from aurora_tools.execution import ToolFactory, ToolInstance


@dataclass
class ServiceTool:
    """工具只借用指定服务，执行方法和公开插头 ID 由各插件提供。"""

    ctx: Context
    input_state: StateBinding
    output_state: StateBinding
    service: Any
    action: str | None = None

    @classmethod
    def factory(cls, component: Id, resource: str, action: str | None = None) -> ToolFactory:
        async def create(*, ctx, storage, instance_id, input_state, output_state, owner, resources, config):
            tool = cls(ctx, input_state, output_state, resources[resource], action)
            states = {"input": input_state, "output": output_state}
            return ToolInstance(ExecutionPlug(component, tool.execute, states, instance_id=instance_id))

        return create

    async def execute(self, request: ExecutionRequest) -> None:
        raise NotImplementedError

    def read_call(self, request: ExecutionRequest, *integer_fields: str) -> ToolCall:
        """仅将指定参数中值为整数的 JSON 浮点数还原为 int。"""
        call = cast(ToolCall, self.input_state.get(self.ctx, request))
        if not integer_fields:
            return call
        arguments = dict(call["arguments"])
        for name in integer_fields:
            value = arguments.get(name)
            if type(value) is float and value.is_integer():
                arguments[name] = int(value)
        return {**call, "arguments": arguments}
