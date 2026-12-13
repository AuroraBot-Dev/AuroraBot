"""仅在当前工作区查询已安装清单与显式选定的装配。"""

import hashlib
import json
import os
import sys
import tomllib
from pathlib import Path

import tomlkit
from aurora_config.templates import checked_path
from aurora_core.lifecycle import CLEAN, CONFIG, PREPARE, START, STOP
from aurora_host.assembly import AssemblyPlan
from aurora_host.catalog import installed_plugins
from aurora_host.inspection import describe_plan
from tomlkit.exceptions import TOMLKitError

ROOT = Path(__file__).resolve().parents[3]
PRESETS = "packages/aurora_bot/src/aurora_bot/presets"


def preview(source: str, changes: list[dict]) -> str:
    """只修改指定的选项和绑定，保留源文件中的具名地址、注释和连接。"""
    document = tomlkit.parse(source)
    instances = document["instances"]
    for change in changes:
        name, kind = change["name"], change["kind"]
        if kind == "add":
            if name in instances:
                raise ValueError(f"实例已存在：{name}")
            instances[name] = {"plugin": change["plugin"], "component": change["component"]}
            continue
        spec = instances[name]
        role, value = change["role"], change["value"]
        if kind == "option" and isinstance(value, (str, int, float)):
            spec.setdefault("options", {})[role] = value
        elif kind == "bind":
            if value is None:
                del spec["resources"][role]
            else:
                ref = tomlkit.inline_table()
                ref.update({"instance": value["instance"], "export": value["export"]})
                spec.setdefault("resources", {})[role] = ref
        else:
            raise ValueError(f"不支持的改动：{kind}")
    result = document.as_string()
    describe_plan(AssemblyPlan.parse(tomllib.loads(result)))
    return result


def query(selection: str, request: dict | None = None) -> dict:
    files = {
        "default": f"{PRESETS}/default.toml",
        "simple": f"{PRESETS}/simple.toml",
        "onboarding": "examples/onboarding/plugin.config.tomls/assembly.toml",
    }
    if custom := os.getenv("AURORA_EDITOR_ASSEMBLY"):
        files["custom"] = custom

    snapshot = {
        "root": str(ROOT),
        "python": sys.executable,
        "lifecycle": [str(phase) for phase in (CONFIG, PREPARE, START, STOP, CLEAN)],
        "files": files,
        "plugins": {},
    }
    try:
        snapshot["plugins"] = installed_plugins()
    except (OSError, KeyError, ValueError, TypeError) as error:
        snapshot["error"] = f"{sys.executable}\n{error}"
        return snapshot
    if selection == "catalog":
        return snapshot
    if not (source := files.get(selection)):
        snapshot["error"] = "未指定该装配文件"
        return snapshot
    try:
        path = checked_path(ROOT / source)
        if not path.is_relative_to(ROOT) or path.suffix != ".toml" or not path.is_file():
            raise ValueError("只允许工作区内已有的 TOML 装配文件")
        content = path.read_bytes()
        revision = hashlib.sha256(content).hexdigest()
        text = content.decode("utf-8-sig")
        if request is not None:
            if request["revision"] != revision:
                raise ValueError("装配文件已变更，请先核对草稿并刷新工作区")
            return {"toml": preview(text, request["changes"])}
        # 保留解析器提供的行列信息，装配校验与具名地址展开交给宿主。
        data = tomllib.loads(text)
        plan = describe_plan(AssemblyPlan.parse(data))
        json.dumps(plan["instances"], default=str, allow_nan=False)
        snapshot["plan"] = {**plan, "plugins": list(plan["plugins"])}
        snapshot["revision"] = revision
    except (OSError, KeyError, ValueError, TypeError, RecursionError, TOMLKitError) as error:
        snapshot["error"] = f"{source}\n{error}"
    return snapshot


if __name__ == "__main__":
    request = json.load(sys.stdin) if "--preview" in sys.argv else None
    print(json.dumps(query(sys.argv[1], request), ensure_ascii=False, default=str, allow_nan=False))
