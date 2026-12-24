"""只编辑装配绑定的 Agent 与工具执行参数。文件位置和可编辑字段均来自配置声明。"""

import hashlib
import os
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import tomlkit
from aurora_agent.plugins.configuration import plugin as agent_configuration
from aurora_config.files import ConfigFile, configuration_files
from aurora_config.templates import checked_path
from aurora_core.bootstrap import bootstrap
from aurora_core.discovery import register_plugins
from aurora_host.assembly import AssemblyPlan
from aurora_tools.plugins.configuration import plugin as tools_configuration

LIMIT = 256 * 1024


@dataclass(frozen=True)
class Asset:
    source: ConfigFile
    path: Path
    template: bool

    def describe(self, root: Path) -> dict:
        return {
            "id": str(self.source.identity),
            "path": self.path.relative_to(root).as_posix(),
            "template": self.template,
            "exists": self.path.is_file(),
            **self.source.spec.template.presentation(),
        }


def asset_files(root: Path, directory: Path, plan: AssemblyPlan, *, templates: bool) -> dict[str, Asset]:
    """仅登记不依赖业务宿主、模型或外部服务的独立参数契约。"""
    registry = bootstrap()
    plugins = (agent_configuration(), tools_configuration())
    register_plugins(registry, (p for p in plugins if p.name in plan.plugins))
    by_address = {}
    for source in configuration_files(registry, directory, plan.instance_addresses):
        if templates:
            path = Path(str(source.spec.template.source()))
        else:
            path = source.path
        if not checked_path(path).is_relative_to(root):
            raise ValueError("资产文件必须位于当前工作区")
        by_address[(str(source.address.key), source.address.location)] = Asset(source, path, templates)
    assets = {}
    for name, spec in plan.instances.items():
        binding = spec["states"].get("config")
        if binding and binding["scope"] == "instance":
            address = (binding["key"], tuple(sorted(binding["location"].items())))
            if asset := by_address.get(address):
                assets[name] = asset
    return assets


def _read(path: Path) -> bytes:
    with checked_path(path).open("rb") as stream:
        content = stream.read(LIMIT + 1)
    if len(content) > LIMIT:
        raise ValueError("资产文件超过 256 KiB")
    return content


def replace_file(target: Path, content: bytes, original: bytes, verify: Callable[[], None]) -> None:
    """在同目录写入副本，替换前复核当前选择和磁盘版本。"""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=checked_path(target).parent, prefix=".aurora-editor-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        verify()
        with checked_path(target).open("rb") as stream:
            if stream.read(len(original) + 1) != original:
                raise ValueError("文件已变更，未覆盖磁盘版本")
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def fingerprint(path: Path, data: bytes) -> str:
    return hashlib.sha256(str(path).encode() + b"\0" + data).hexdigest()


def edit_asset(
    asset: Asset, assembly: Path, request: dict, *, check_selection: Callable[[], None] | None = None
) -> dict:
    """按字段覆盖 TOML，保留模板展示信息、注释和未编辑字段。"""
    path, spec = asset.path, asset.source.spec
    fields = spec.template.presentation()["ui"]["fields"]
    original = _read(path)

    def parse(data):
        values = tomllib.loads(data.decode("utf-8-sig"))
        if asset.template:
            values.pop("__ui__", None)
        spec.schema.validate(values)
        return {key: value for key, value in values.items() if key in fields}

    values = parse(original)
    if "changes" not in request:
        return {"values": values, "revision": fingerprint(path, original)}
    if request["assetRevision"] != fingerprint(path, original):
        raise ValueError("资产已被其他编辑器修改，请保留草稿并重新读取")
    changes = request["changes"]
    if not isinstance(changes, dict) or not changes.keys() <= fields.keys():
        raise ValueError("资产包含未声明的字段")
    document = tomlkit.parse(original.decode("utf-8-sig"))
    for key, value in changes.items():
        if value is None:
            document.pop(key, None)
        elif type(value) in (bool, float, int, str):
            document[key] = value
        else:
            raise ValueError("参数须为文本、数字或开关")
    content = document.as_string().encode("utf-8-sig" if original.startswith(b"\xef\xbb\xbf") else "utf-8")
    if len(content) > LIMIT:
        raise ValueError("资产文件超过 256 KiB")
    values = parse(content)

    def verify():
        if check_selection is not None:
            check_selection()
        if fingerprint(assembly, checked_path(assembly).read_bytes()) != request["revision"]:
            raise ValueError("装配已变更，未覆盖磁盘文件")

    replace_file(path, content, original, verify)
    return {"values": values, "revision": fingerprint(path, content)}
