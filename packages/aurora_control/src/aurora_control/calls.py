"""执行插槽的临时调用帧。输入、输出与状态共享同一个非持久 ctx 地址。"""

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Any, cast

from aurora_core._meta import CTX_CALL
from aurora_core.ctx import Context
from aurora_core.hooks import HookConnection
from aurora_core.invocation import invoke_callable

if TYPE_CHECKING:
    from .execution import ExecutionPlug, ExecutionRequest


class MissingCallOutput(ValueError):
    """显式调用帧未提交结果，区别于显式返回 None。"""


class CallFrame:
    """当前调用的输入副本与输出位置。调用结束后该地址失效。"""

    def __init__(self, ctx: Context, request: "ExecutionRequest", plug: "ExecutionPlug"):
        self.request = request
        self._ctx = ctx
        self._location = {
            "definition_id": str(plug.definition_id),
            "instance_id": plug.instance_id,
            "run_id": request.run_id,
            "execution_id": request.execution_id,
        }

    def _read(self) -> dict[str, Any]:
        return cast(dict[str, Any], self._ctx.get(CTX_CALL, location=self._location))

    def _write(self, record: dict[str, Any]) -> None:
        self._ctx.set(CTX_CALL, record, location=self._location)

    @property
    def input(self) -> Mapping[str, Any]:
        return self._read()["input"]

    @property
    def output(self) -> Any:
        return self._read()["output"]

    @output.setter
    def output(self, value: object) -> None:
        record = self._read()
        record["output"] = value
        self._write(record)

    async def _invoke(
        self, handler: "CallHandler", port: str, source: HookConnection | None, inputs: dict[str, object]
    ) -> object:
        if handler.check_ready is not None:
            handler.check_ready()
        if self._ctx.list(key=CTX_CALL, location=self._location):
            raise ValueError("该执行身份已有在途调用")
        self._write(
            {
                "parent_execution_id": self.request.parent_execution_id,
                "slot_instance": source.slot_instance if source else None,
                "slot": str(source.slot) if source else None,
                "plug": port,
                "input": inputs,
                "status": "running",
            }
        )
        try:
            await handler(self)
            record = self._read()
            if "output" not in record:
                raise MissingCallOutput("调用结束时未写入输出")
            self._write({**record, "status": "completed"})
            return record["output"]
        except BaseException as error:
            status = "cancelled" if isinstance(error, asyncio.CancelledError) else "failed"
            self._write({**self._read(), "status": status})
            raise
        finally:
            self._ctx.delete(CTX_CALL, location=self._location)


@dataclass(frozen=True)
class CallHandler:
    """用同一调用帧驱动具名参数函数或显式读写帧的函数。"""

    ctx: Context
    target: Callable[..., object]
    use_frame: bool
    check_ready: Callable[[], None] | None = None

    async def __call__(self, frame: CallFrame) -> None:
        if self.use_frame:
            result = await invoke_callable(self.target, frame)
            if result is not None:
                raise TypeError("显式调用帧模式只允许通过 frame.output 写入结果")
        else:
            frame.output = await invoke_callable(partial(self.target, **frame.input))
