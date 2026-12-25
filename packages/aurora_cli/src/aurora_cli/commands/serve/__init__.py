"""启动本机 ctx API，等待取消并释放连接。"""

import asyncio
import logging

from aurora_core.ids import Id

from ...declarations import CONFIG, CommandContext, builtin_commands


def _id_array(value: object, *, default: tuple[Id, ...] = (), error: str) -> list[Id]:
    if value is None:
        return list(default)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(error)
    return [Id(item) for item in value]


async def dispatch(
    context: CommandContext,
    port: int = 10270,
    keys: object = None,
    endpoints: object = None,
    read_only_keys: object = None,
    token_env: str | None = None,
    allowed_origins: object = None,
    allowed_hosts: object = None,
) -> None:
    """keys 开放读写和订阅，read_only_keys 仅开放读取和订阅；两者不得重叠。"""
    from aurora_api.access import AccessPolicy, token_from_env
    from aurora_api.server import serve

    access_values = {}
    for name, value in (("allowed_origins", allowed_origins), ("allowed_hosts", allowed_hosts)):
        if value is not None:
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise ValueError(f"--{name.replace('_', '-')} 须为字符串 JSON 数组")
            access_values[name] = tuple(value)
    access = AccessPolicy(token=token_from_env(token_env), **access_values)

    allowed = _id_array(keys, default=(CONFIG,), error="--keys 须为完整状态 ID 的 JSON 数组")
    readonly = _id_array(read_only_keys, error="--read-only-keys 须为完整状态 ID 的 JSON 数组")
    selected = _id_array(endpoints, error="--endpoints 须为产品端点 ID 的 JSON 数组")
    async with serve(
        context.registry, keys=allowed, read_only_keys=readonly, port=port, endpoints=selected, access=access
    ) as url:
        logging.getLogger(__name__).info("ctx API 已监听 %s，Ctrl+C 停止", url)
        await asyncio.Event().wait()


def plugin():
    return builtin_commands(__name__, {"serve": dispatch})
