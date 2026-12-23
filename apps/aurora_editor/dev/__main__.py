"""在当前工作区查询装配、预览草稿和编辑已绑定的项目资产。"""

import asyncio
import json
import os
import sys
import tomllib
from pathlib import Path

from assets import asset_files, edit_asset, fingerprint
from aurora_config.templates import checked_path
from aurora_host.assembly import AssemblyPlan
from aurora_host.catalog import installed_plugins
from aurora_host.configuration import select_assembly
from aurora_host.inspection import describe_plan
from draft import PHASES, preview, rehearse
from tomlkit.exceptions import TOMLKitError

ROOT = Path(__file__).resolve().parents[3]
PRESETS = "packages/aurora_bot/src/aurora_bot/presets"


def query(selection: str, action: str, request: dict | None = None) -> dict:
    files = {
        "default": f"{PRESETS}/default.toml",
        "simple": f"{PRESETS}/simple.toml",
        "onboarding": "examples/onboarding/plugin.config.tomls/assembly.toml",
    }
    if custom := os.getenv("AURORA_EDITOR_ASSEMBLY"):
        files["custom"] = custom
    project = ROOT / "data"
    if (project / "config/host.toml").is_file():
        files["project"] = "data/config/host.toml"

    snapshot = {
        "root": str(ROOT),
        "python": sys.executable,
        "lifecycle": list(PHASES),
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
        if selection == "project":
            checked_path(ROOT / source)
            source = select_assembly(project).relative_to(ROOT).as_posix()
            files[selection] = source
        path = checked_path(ROOT / source)
        if not path.is_relative_to(ROOT) or path.suffix != ".toml" or not path.is_file():
            raise ValueError("只允许工作区内已有的 TOML 装配文件")
        content = path.read_bytes()
        revision = fingerprint(path, content)
        text = content.decode("utf-8-sig")
        if request is not None and request["revision"] != revision:
            raise ValueError("装配文件已变更，请先核对草稿并刷新工作区")
        if action == "--preview" and request is not None:
            result, plan = preview(text, request["changes"])
            if "rehearsal" in request:
                options = request["rehearsal"]
                return {"frames": asyncio.run(rehearse(plan, options["owner"], options.get("fail")))}
            return {"toml": result}
        # 保留解析器提供的行列信息，装配校验与具名地址展开交给宿主。
        data = tomllib.loads(text)
        assembly = AssemblyPlan.parse(data)
        plan = describe_plan(assembly)
        directory = project / "config" if selection == "project" else path.parent
        assets = asset_files(ROOT, directory, assembly, templates=selection in ("default", "simple"))
        if action == "--asset" and request is not None:
            return edit_asset(assets[request["instance"]], path, request)
        snapshot["assets"] = {name: asset.describe(ROOT) for name, asset in assets.items()}
        json.dumps(plan["instances"], default=str, allow_nan=False)
        snapshot["plan"] = {**plan, "plugins": list(plan["plugins"])}
        snapshot["revision"] = revision
    except (OSError, KeyError, ValueError, TypeError, RecursionError, TOMLKitError) as error:
        snapshot["error"] = f"{source}\n{error}"
    return snapshot


if __name__ == "__main__":
    action = sys.argv[2] if len(sys.argv) > 2 else ""
    request = json.load(sys.stdin) if action else None
    print(json.dumps(query(sys.argv[1], action, request), ensure_ascii=False, default=str, allow_nan=False))
