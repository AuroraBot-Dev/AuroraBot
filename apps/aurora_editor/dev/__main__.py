"""管理工作区 Bot，查询和编辑选中的装配与绑定资产。"""

import asyncio
import json
import os
import sys
import tomllib
from io import StringIO
from pathlib import Path

from aurora_bot.bots import BOT_ID_PATTERN, BotRecord, create_bot, list_bots, load_bot
from aurora_bot.preset import PRESETS
from aurora_config.templates import checked_path
from aurora_host.assembly import AssemblyPlan
from aurora_host.catalog import installed_plugins
from aurora_host.configuration import select_assembly
from aurora_host.inspection import describe_plan
from tomlkit.exceptions import TOMLKitError

if __package__:
    from .assets import asset_files, edit_asset, fingerprint, replace_file
    from .draft import PHASES, preview, rehearse
else:
    from assets import asset_files, edit_asset, fingerprint, replace_file
    from draft import PHASES, preview, rehearse

ROOT = Path(__file__).resolve().parents[3]
PRESET_DIR = "packages/aurora_bot/src/aurora_bot/presets"


def development_files() -> dict[str, str]:
    files = {preset: f"{PRESET_DIR}/{preset}.toml" for preset in PRESETS}
    files["onboarding"] = "examples/onboarding/plugin.config.tomls/assembly.toml"
    if custom := os.getenv("AURORA_EDITOR_ASSEMBLY"):
        files["custom"] = custom
    project = ROOT / "data"
    if (project / "config/host.toml").is_file():
        files["project"] = "data/config/host.toml"
    return files


def describe_bot(bot: BotRecord) -> dict[str, str]:
    return {"botId": bot.bot_id, "displayName": bot.display_name}


def bots(action: str, request: dict | None) -> dict:
    result = {} if action else {"bots": [], "presets": list(PRESETS), "files": development_files()}
    try:
        root = checked_path(ROOT / "data")
        # 发现与创建时均会扫描已有个体，读取元数据前拒绝目录及文件重定向。
        if root.is_dir():
            checked_path(root / "bot.toml")
            for child in root.iterdir():
                if not child.name.startswith(".") and (child / "bot.toml").is_file():
                    checked_path(child / "bot.toml")
        if not action:
            result["bots"] = [describe_bot(bot) for bot in list_bots(root)]
        elif action == "--create" and isinstance(request, dict):
            bot = create_bot(root, request["displayName"], preset=request["preset"], output=StringIO())
            result["bot"] = describe_bot(bot)
        else:
            raise ValueError("无效的 Bot 管理请求")
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, TOMLKitError) as error:
        result["error"] = str(error)
    return result


def bot_assembly(bot_id: str) -> tuple[BotRecord, Path]:
    if not BOT_ID_PATTERN.fullmatch(bot_id):
        raise ValueError("Bot ID 格式无效")
    root = ROOT / "data" / bot_id
    checked_path(root / "bot.toml")
    bot = load_bot(root)
    directory = root / "config"
    checked_path(directory / "host.toml")
    path = select_assembly(root)
    if not path.is_relative_to(directory) or ".." in path.parts:
        raise ValueError("装配文件必须位于所选 Bot 的配置目录")
    return bot, checked_path(path)


def query(selection: str, action: str = "", request: dict | None = None) -> dict:
    if selection == "bots":
        return bots(action, request)
    bot_id = selection.removeprefix("bot/") if selection.startswith("bot/") else None
    if action == "--save" and bot_id is None:
        return {"error": "仅允许保存所选 Bot 的装配"}
    if action and (action not in ("--asset", "--preview", "--save") or not isinstance(request, dict)):
        return {"error": "无效的装配请求"}
    files = {} if bot_id is not None else development_files()
    snapshot = {
        "root": str(ROOT),
        "python": sys.executable,
        "lifecycle": list(PHASES),
        "files": files,
        "plugins": {},
    }
    try:
        if not action:
            snapshot["plugins"] = installed_plugins()
    except (OSError, KeyError, ValueError, TypeError) as error:
        snapshot["error"] = f"{sys.executable}\n{error}"
        return snapshot
    if selection == "catalog":
        return snapshot
    source = files.get(selection, selection)
    try:
        if bot_id is not None:
            bot, path = bot_assembly(bot_id)
            snapshot["bot"] = describe_bot(bot)
            directory = bot.root / "config"
        elif selection not in files:
            raise ValueError("未指定该装配文件")
        elif selection == "project":
            checked_path(ROOT / source)
            path = checked_path(select_assembly(ROOT / "data"))
            directory = ROOT / "data/config"
        else:
            path = checked_path(ROOT / source)
            directory = path.parent
        if not path.is_relative_to(ROOT) or path.suffix != ".toml" or not path.is_file():
            raise ValueError("只允许工作区内已有的 TOML 装配文件")
        if bot_id is not None or selection == "project":
            source = path.relative_to(ROOT).as_posix()
            files[selection] = source
        content = path.read_bytes()
        revision = fingerprint(path, content)
        text = content.decode("utf-8-sig")
        if request is not None and request["revision"] != revision:
            raise ValueError("装配文件已变更，请先核对草稿并刷新工作区")

        def check_selection():
            if bot_id is not None and bot_assembly(bot_id)[1] != path:
                raise ValueError("Bot 的装配选择已变更，请刷新工作区")

        if action in ("--preview", "--save") and request is not None:
            if not isinstance(request["changes"], list):
                raise ValueError("装配改动需要列表")
            if action == "--save" and (set(request) != {"revision", "changes"} or not request["changes"]):
                raise ValueError("请提交装配版本和待保存的改动")
            result, plan = preview(text, request["changes"])
            if action == "--save":
                updated = result.encode("utf-8-sig" if content.startswith(b"\xef\xbb\xbf") else "utf-8")
                replace_file(path, updated, content, check_selection)
                return {"revision": fingerprint(path, updated)}
            if "rehearsal" in request:
                options = request["rehearsal"]
                return {"frames": asyncio.run(rehearse(plan, options["owner"], options.get("fail")))}
            return {"toml": result}
        # 保留解析器提供的行列信息，装配校验与具名地址展开交给宿主。
        data = tomllib.loads(text)
        assembly = AssemblyPlan.parse(data)
        plan = describe_plan(assembly)
        boundary = directory if bot_id is not None else ROOT
        assets = asset_files(boundary, directory, assembly, templates=selection in PRESETS)
        if action == "--asset" and request is not None:
            return edit_asset(assets[request["instance"]], path, request, check_selection=check_selection)
        snapshot["assets"] = {name: asset.describe(ROOT) for name, asset in assets.items()}
        json.dumps(plan["instances"], default=str, allow_nan=False)
        snapshot["plan"] = {**plan, "plugins": list(plan["plugins"])}
        snapshot["revision"] = revision
    except (OSError, KeyError, ValueError, TypeError, RuntimeError, TOMLKitError) as error:
        if action:
            return {"error": str(error)}
        snapshot["error"] = f"{source}\n{error}"
    return snapshot


if __name__ == "__main__":
    action = sys.argv[2] if len(sys.argv) > 2 else ""
    try:
        request = json.load(sys.stdin) if action else None
        response = query(sys.argv[1], action, request)
    except (ValueError, RecursionError) as error:
        response = {"error": str(error)}
    print(json.dumps(response, ensure_ascii=False, default=str, allow_nan=False))
