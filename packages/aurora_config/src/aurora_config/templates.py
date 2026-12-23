"""配置模板定位与宿主引导共用的 TOML 文件操作。"""

import tomllib
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path, PurePosixPath

import tomlkit
from aurora_core.ids import validate_namespace


@dataclass(frozen=True)
class ConfigTemplate:
    """包资源为 plugin.config.toml 或 plugin.config.tomls/ 下的 TOML 相对路径。"""

    package: str
    resource: str = "plugin.config.toml"
    owner: str | None = None

    def __post_init__(self) -> None:
        path = PurePosixPath(self.resource)
        if (
            not self.package
            or "\\" in self.resource
            or path.is_absolute()
            or any(part in ("", ".", "..") or ":" in part for part in self.resource.split("/"))
            or path.suffix != ".toml"
            or not (
                self.resource == "plugin.config.toml"
                or (len(path.parts) > 1 and path.parts[0] == "plugin.config.tomls")
            )
        ):
            raise ValueError("配置模板必须指向包内 plugin.config.toml 或 plugin.config.tomls/ 下的 TOML 文件")
        if self.owner is not None:
            validate_namespace(self.owner)

    def source(self):
        package = files(self.package)
        if package.joinpath("plugin.config.toml").is_file() and package.joinpath("plugin.config.tomls").is_dir():
            raise ValueError(f"配置模板不能同时提供 plugin.config.toml 与 plugin.config.tomls：{self.package}")
        source = package.joinpath(*PurePosixPath(self.resource).parts)
        if not source.is_file():
            raise ValueError(f"配置模板不存在：{self.package}/{self.resource}")
        return source

    def initialize(self, path: Path) -> None:
        """仅将模板的业务部分写入缺失文件，保留注释和原有排版。"""
        if checked_path(path).exists():
            return
        content = self.source().read_bytes()
        try:
            document = tomlkit.parse(content.decode("utf-8-sig"))
        except (ValueError, tomlkit.exceptions.TOMLKitError):
            raise ValueError(f"TOML 配置模板无法解析：{self.package}/{self.resource}") from None
        if isinstance(document.get("__ui__"), dict):
            del document["__ui__"]
            content = document.as_string().encode("utf-8")
        copy_missing(path, content)

    def presentation(self) -> dict:
        """只从发行模板读取展示提示，忽略未知属性和不支持的值。"""
        try:
            template = tomllib.loads(self.source().read_text(encoding="utf-8-sig"))
        except (ValueError, RecursionError):
            return {}
        ui = template.get("__ui__", {})
        if not isinstance(ui, dict):
            return {}
        named_tables = ui.get("named_tables") is True
        declared = ui.get("fields")
        fields = {}
        if declared is None and not named_tables:
            fields = {
                key: {}
                for key, value in template.items()
                if "." not in key and isinstance(value, (str, bool, int, float))
            }
        elif isinstance(declared, dict):
            for key, field in declared.items():
                if isinstance(field, str):
                    fields[key] = {"title": field}
                elif isinstance(field, dict):
                    fields[key] = _text_fields(field, ("title", "description", "widget"))
        if not ui and not fields:
            return {}
        return {
            "ui": {
                **_text_fields(ui, ("title", "description", "group")),
                "named_tables": named_tables,
                "fields": fields,
            }
        }


def _text_fields(source: dict, names: tuple[str, ...]) -> dict[str, str]:
    return {name: source[name] for name in names if isinstance(source.get(name), str)}


def checked_path(path: Path) -> Path:
    """拒绝配置文件及父目录中的路径重定向。"""
    path = path.absolute()
    if path.resolve() != path:
        raise ValueError(f"配置路径存在重定向：{path}")
    return path


def read_toml(path: Path) -> dict:
    checked_path(path)
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeError):
        raise ValueError(f"TOML 配置无法解析：{path}") from None


def copy_missing(path: Path, content: bytes) -> None:
    checked_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        pass
