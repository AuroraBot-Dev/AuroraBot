"""配置注册协议及状态声明辅助方法。"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from aurora_core._meta import STATE_KEYS
from aurora_core.ctx import StateKey
from aurora_core.ids import Id
from aurora_core.registry import RegistryEntry

from ._meta import CONFIGS
from .schema import ConfigSchema
from .templates import ConfigTemplate


@dataclass(frozen=True)
class ConfigSpec:
    """每份 TOML 对应一个状态地址，check 在结构校验后检查同组配置间的关系。"""

    state: Id
    template: ConfigTemplate
    schema: ConfigSchema
    check: Callable[[Mapping[Id, object]], None] | None = None

    def state_key(self) -> StateKey:
        """配置状态随宿主加载，直接写入 ctx 时沿用同一份结构校验。"""
        return StateKey(self.schema.validate, persistent=False)

    def targets(self, identity: Id) -> dict[Id, object]:
        """为清单中的配置 ID 和状态 ID 提供成对的实现。"""
        return {identity: self, self.state: self.state_key()}


def config_entries(identity: Id, spec: ConfigSpec, *, provider: str) -> tuple[RegistryEntry, ...]:
    """同时声明配置和非持久状态，文件加载与运行期状态写入共用结构校验。"""
    return (
        RegistryEntry(identity, "config", spec, provider, register_to=CONFIGS),
        RegistryEntry(
            spec.state,
            "state_key",
            spec.state_key(),
            provider,
            register_to=STATE_KEYS,
        ),
    )


class ConfigReceiver:
    def rejection_reason(self, entry: RegistryEntry) -> str | None:
        if entry.kind != "config" or not isinstance(entry.target, ConfigSpec):
            return "配置声明必须为 config 类型的 ConfigSpec"
        return None
