"""仅在当前工作区查询已安装清单与显式选定的装配。"""

import json
import os
import sys
import tomllib
from pathlib import Path

from aurora_config.templates import checked_path
from aurora_host.assembly import AssemblyPlan
from aurora_host.catalog import installed_plugins
from aurora_host.inspection import describe_plan

ROOT = Path(__file__).resolve().parents[3]
PRESETS = "packages/aurora_bot/src/aurora_bot/presets"


def query(selection: str) -> dict:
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
        # 保留解析器提供的行列信息，装配校验与具名地址展开交给宿主。
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        plan = describe_plan(AssemblyPlan.parse(data))
        json.dumps(plan["instances"], default=str, allow_nan=False)
        snapshot["plan"] = {**plan, "plugins": list(plan["plugins"])}
    except (OSError, ValueError, TypeError, RecursionError) as error:
        snapshot["error"] = f"{source}\n{error}"
    return snapshot


if __name__ == "__main__":
    print(json.dumps(query(sys.argv[1]), ensure_ascii=False, default=str, allow_nan=False))
