"""命令声明接收与 argv 转换；业务执行目标由公共操作 ID 引用。"""

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, TextIO

from aurora_core.discovery import Plugin
from aurora_core.ids import Id
from aurora_core.registry import DefinitionRegistry, RegistryEntry

from ._meta import COMMANDS, CONFIG, HOST_DEFINITIONS

if TYPE_CHECKING:
    from aurora_host import AssemblyPlan, Host

__all__ = [
    "COMMANDS",
    "CONFIG",
    "Command",
    "CommandContext",
    "CommandReceiver",
    "builtin_commands",
    "command_plugin",
    "read_command",
]

ARGUMENT_TYPES = frozenset({"string", "integer", "json", "id", "location", "flag"})
ALLOWED_SPEC_FIELDS = frozenset({"help", "operation", "arguments", "executor", "runtime", "passthrough"})
ALLOWED_ARGUMENT_FIELDS = frozenset({"name", "type", "option", "required"})


@dataclass(frozen=True)
class Command:
    """CLI 接收方校验后的描述，不要求声明方导入此类型。"""

    id: Id
    help: str
    operation: Id | None
    arguments: tuple[dict[str, Any], ...]
    executor: Callable[..., object] | None = None
    runtime: bool = True
    passthrough: str | None = None


@dataclass(frozen=True)
class CommandContext:
    """命令执行依赖；registry 在运行期已绑定 core 状态操作。"""

    root: Path
    output: TextIO
    registry: DefinitionRegistry
    commands: tuple[Command, ...]
    plan: "AssemblyPlan | None" = None
    assembly_file: Path | None = None
    host: "Host | None" = None


def command_plugin(
    provider: str, definitions: Mapping[str, Mapping[str, object]], *, namespace: str = "org.aurora.cli"
) -> Plugin:
    """为自包含命令包生成 core 插件清单，路径相对于 commands 域。"""
    return Plugin(
        provider,
        tuple(
            RegistryEntry(
                Id(f"{namespace}:commands/{name}"),
                "command",
                dict(spec),
                provider,
                register_to=COMMANDS,
            )
            for name, spec in definitions.items()
        ),
    )


def builtin_commands(provider: str, executors: Mapping[str, Callable[..., object]]) -> Plugin:
    """绑定宿主目录的命令定义与纯数据契约，执行函数由所属命令模块提供。"""
    import json
    from importlib.resources import files

    entries = []
    for identity, definition in HOST_DEFINITIONS.items():
        if definition.kind != "command" or definition.provider != provider:
            continue
        name = identity.local_path
        spec = json.loads(
            files("aurora_cli").joinpath("contracts/" + name.replace("/", "_") + ".json").read_text(encoding="utf-8")
        )
        if name in executors:
            spec["executor"] = executors[name]
        entries.append(definition.bind(spec))
    return Plugin(provider, tuple(entries))


def read_command(entry: RegistryEntry) -> Command:
    if entry.kind != "command" or not isinstance(entry.target, Mapping):
        raise TypeError("命令必须使用 command kind 和映射描述")
    spec = entry.target
    if set(spec) - ALLOWED_SPEC_FIELDS or not isinstance(spec.get("help"), str):
        raise ValueError("命令描述缺少 help 或包含不支持的字段")
    operation = Id(spec["operation"]) if "operation" in spec else None
    executor = spec.get("executor")
    if executor is not None and not callable(executor):
        raise TypeError("executor 必须为可调用对象")
    if (operation is None) == (executor is None):
        raise ValueError("命令必须且只能声明 operation 或 executor")
    runtime = spec.get("runtime", operation is not None)
    if type(runtime) is not bool:
        raise TypeError("runtime 必须为布尔值")
    if operation is not None and not runtime:
        raise ValueError("operation 命令需要运行期宿主")
    arguments = spec.get("arguments", [])
    if not isinstance(arguments, (list, tuple)):
        raise TypeError("命令 arguments 必须为列表或元组")
    names = set()
    for argument in arguments:
        if not isinstance(argument, dict) or set(argument) - ALLOWED_ARGUMENT_FIELDS:
            raise ValueError("参数仅支持 name、type、option、required")
        name = argument.get("name")
        if (
            not isinstance(name, str)
            or not name.isidentifier()
            or not name.isascii()
            or name in names
            or name == "help"
        ):
            raise ValueError("参数名称须为不重复的 ASCII 标识符，且不能为 help")
        names.add(name)
        if argument.get("type", "string") not in ARGUMENT_TYPES:
            raise ValueError(f"不支持的参数类型：{argument.get('type')}")
        if any(key in argument and type(argument[key]) is not bool for key in ("option", "required")):
            raise TypeError("option 和 required 必须为布尔值")
        if not argument.get("option", False) and argument.get("required", True) is False:
            raise ValueError("可选参数须使用 option=true")
        if argument.get("type") == "flag" and not argument.get("option", False):
            raise ValueError("flag 类型仅支持命名选项")
    passthrough = spec.get("passthrough")
    if "passthrough" in spec:
        if not isinstance(passthrough, str) or not passthrough.strip():
            raise ValueError("passthrough 必须为非空帮助文本")
        if "passthrough" in names:
            raise ValueError("透传命令不能同时声明名为 passthrough 的参数")
    return Command(
        entry.id,
        spec["help"],
        operation,
        tuple(deepcopy(arguments)),
        executor,
        runtime,
        passthrough,
    )


class CommandReceiver:
    def rejection_reason(self, entry: RegistryEntry) -> str | None:
        try:
            read_command(entry)
        except (TypeError, ValueError) as error:
            return str(error)
        return None
