"""声明配置文件的共同定位、校验与显式保存；保存不改变运行期 ctx。"""

import hashlib
import json
import os
import tempfile
import tomllib
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from aurora_core.ctx import StateAddress, StateKey, StateRecord
from aurora_core.ids import Id
from aurora_core.registry import DefinitionRegistry

from ._meta import CONFIGS
from .declarations import ConfigReceiver, ConfigSpec
from .templates import checked_path, read_toml


@dataclass(frozen=True)
class ConfigFile:
    identity: Id
    spec: ConfigSpec
    path: Path
    address: StateAddress

    def describe(self, directory: Path) -> dict:
        presentation = self.spec.template.presentation()
        if self.address.location and "ui" in presentation:
            ui = presentation["ui"]
            ui["title"] = f"{ui.get('title', self.path.stem)} · {dict(self.address.location)['config']}"
        return {
            "id": str(self.identity),
            "state": str(self.address.key),
            "path": self.path.relative_to(directory).as_posix(),
            **presentation,
        }


def configuration_files(
    registry: DefinitionRegistry, directory: Path, instance_addresses: frozenset[StateAddress] = frozenset()
) -> tuple[ConfigFile, ...]:
    """全局配置始终加载，按实际绑定的 config 地址补充独立文件。"""
    root = directory.resolve()
    sources = []
    destinations: set[str] = set()
    states: set[StateAddress] = set()
    identities: set[Id] = set()
    groups: dict[Id, list[str]] = {}
    for address in instance_addresses:
        if len(address.location) == 1 and address.location[0][0] == "config":
            groups.setdefault(address.key, []).append(address.location[0][1])
    for entry in registry.view(register_to=CONFIGS):
        reason = ConfigReceiver().rejection_reason(entry)
        if reason is not None:
            raise ValueError(f"{entry.id}：{reason}")
        spec = entry.target
        assert isinstance(spec, ConfigSpec)
        state = registry.get(spec.state)
        if state.kind != "state_key" or not isinstance(state.target, StateKey) or state.target.persistent:
            raise ValueError(f"配置目标必须为非持久状态：{spec.state}")
        template = spec.template
        template.source()
        relative = Path(template.owner or spec.state.namespace) / template.resource.removeprefix("plugin.config.tomls/")
        for group in (None, *sorted(groups.get(spec.state, []))):
            if group is None:
                address, identity, base = StateAddress(spec.state), entry.id, root
            else:
                if "/" in group:
                    raise ValueError(f"配置分组必须是单个 ID 段：{group}")
                identity = Id(f"{entry.id}/instances/{group}")
                address = StateAddress(spec.state, (("config", group),))
                base = root / "instances" / group
            target = checked_path(base / relative)
            destination = str(target).casefold()
            if destination in destinations or address in states or identity in identities:
                raise ValueError(f"配置文件、标识或状态地址重复：{identity}")
            destinations.add(destination)
            states.add(address)
            identities.add(identity)
            sources.append(ConfigFile(identity, spec, target, address))
    return tuple(sources)


def validate_configuration(sources: tuple[ConfigFile, ...], values: dict[Id, object]) -> tuple[StateRecord, ...]:
    records = []
    for source in sources:
        try:
            value = source.spec.schema.parse(values[source.identity])
        except (ValueError, TypeError) as error:
            raise ValueError(f"配置文件 {source.path}：{error}") from None
        records.append(StateRecord(source.address, value))
    groups = {}
    for record in records:
        groups.setdefault(record.address.location, {})[record.address.key] = record.value
    for source in sources:
        if source.spec.check is not None:
            try:
                source.spec.check(deepcopy(groups[()] | groups[source.address.location]))
            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(f"配置文件 {source.path} 的关联校验失败：{error}") from None
    return tuple(records)


def load_configuration(
    registry: DefinitionRegistry, directory: Path, instance_addresses: frozenset[StateAddress] = frozenset()
) -> tuple[StateRecord, ...]:
    """全部文件和配置关系通过校验才返回；只生成缺失的用户文件。"""
    sources = configuration_files(registry, directory, instance_addresses)
    values = {}
    for source in sources:
        source.spec.template.initialize(source.path)
        values[source.identity] = read_toml(source.path)
    return validate_configuration(sources, values)


class ConfigurationConflict(Exception):
    """读取后的任一声明配置已被修改，须重新读取再编辑。"""


class ConfigurationFiles:
    """同步保存使同一宿主请求串行；修订覆盖全部声明文件以保护关联校验。"""

    def __init__(
        self, registry: DefinitionRegistry, directory: Path, instance_addresses: frozenset[StateAddress] = frozenset()
    ) -> None:
        self.registry, self.directory = registry, directory.resolve()
        self.instance_addresses = instance_addresses

    def list(self) -> list[dict]:
        return [
            item.describe(self.directory)
            for item in configuration_files(self.registry, self.directory, self.instance_addresses)
        ]

    def _snapshot(self) -> tuple[tuple[ConfigFile, ...], dict[Id, bytes], str]:
        sources = configuration_files(self.registry, self.directory, self.instance_addresses)
        contents = {}
        for source in sources:
            with source.path.open("rb") as stream:
                content = stream.read(262145)
            if len(content) > 262144:
                raise ValueError("配置文件超过编辑大小上限")
            contents[source.identity] = content
        fingerprints = sorted((str(key), hashlib.sha256(value).hexdigest()) for key, value in contents.items())
        revision = hashlib.sha256(json.dumps(fingerprints).encode()).hexdigest()
        return sources, contents, revision

    def get(self, identity: Id) -> dict[str, str]:
        _, contents, revision = self._snapshot()
        return {"id": str(identity), "content": contents[identity].decode("utf-8-sig"), "revision": revision}

    def save(self, identity: Id, content: str, revision: str) -> dict:
        sources, contents, current = self._snapshot()
        if identity not in contents:
            raise KeyError(identity)
        if current != revision:
            raise ConfigurationConflict
        candidate = content.encode("utf-8")
        if len(candidate) > 262144:
            raise ValueError("配置文件超过编辑大小上限")
        contents[identity] = candidate
        values = {source.identity: tomllib.loads(contents[source.identity].decode("utf-8-sig")) for source in sources}
        validate_configuration(sources, values)
        target = next(source.path for source in sources if source.identity == identity)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".aurora-config-", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(candidate)
                stream.flush()
                os.fsync(stream.fileno())
            if self._snapshot()[2] != revision:
                raise ConfigurationConflict
            checked_path(target)
            os.replace(temporary, target)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return {"id": str(identity), "restart_required": True}
