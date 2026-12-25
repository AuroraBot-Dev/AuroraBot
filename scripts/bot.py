"""完整产品宿主：加载根目录环境，装配 Bot、MCP、世界来源、调度与本机 API。"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from aurora_api.access import AccessPolicy, token_from_env
from aurora_bot.bots import create_bot, list_bots, migrate_legacy_bot, rename_bot, select_bot_root
from aurora_bot.cadence.state import CHECKPOINT
from aurora_bot.conversation import CONVERSATION
from aurora_bot.preset import PRESETS, initialize
from aurora_bot.runtime import AGENTS, AUTONOMY_TRACE, MESSAGES, RUN, WORK
from aurora_cli.commander import run_cli
from aurora_config import CONFIGURATION
from aurora_host import Host, read_assembly
from aurora_host.configuration import select_assembly
from aurora_logging import configure_logging
from aurora_mcp import CLIENT_STATUS
from aurora_mcp.world import WORLD_STATUS
from aurora_world import ENVIRONMENT, RECORDS, SOURCE_STATUS
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
READ_ONLY_KEYS = (
    AGENTS,
    AUTONOMY_TRACE,
    MESSAGES,
    RUN,
    WORK,
    RECORDS,
    ENVIRONMENT,
    SOURCE_STATUS,
    CHECKPOINT,
    CLIENT_STATUS,
    WORLD_STATUS,
)
ORIGINS = ("http://127.0.0.1:5173", "http://localhost:5173")
MANAGEMENT_COMMANDS = ("create", "list", "rename", "migrate", "backup", "restore")


def _manage(argv: list[str]) -> int:
    """执行 data/ 下的 Bot 管理命令，不加载环境文件或启动运行资源。"""
    command, rest = argv[0], argv[1:]
    parser = argparse.ArgumentParser(prog=f"bot.py {command}", allow_abbrev=False)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data", help="数据根目录，默认项目根目录的 data")
    if command == "create":
        parser.add_argument("name", help="新 Bot 的显示名")
        parser.add_argument("--preset", choices=PRESETS, default="default")
    elif command == "rename":
        parser.add_argument("bot_id", help="待改名 Bot 的稳定 ID")
        parser.add_argument("name", help="新的显示名")
    elif command == "migrate":
        parser.add_argument("name", help="迁移后新 Bot 的显示名")
    elif command == "backup":
        parser.add_argument("bot_id", help="待离线备份 Bot 的稳定 ID")
        parser.add_argument("destination", type=Path, help="备份目录")
    elif command == "restore":
        parser.add_argument("source", type=Path, help="待恢复的备份目录")
    args = parser.parse_args(rest)
    if command == "create":
        record = create_bot(args.data_dir, args.name, preset=args.preset)
        print(f"已创建 Bot {record.display_name}（{record.bot_id}）：{record.root}")
    elif command == "list":
        for record in list_bots(args.data_dir):
            print(f"{record.bot_id}\t{record.display_name}\t{record.root}")
    elif command == "rename":
        record = rename_bot(args.data_dir, args.bot_id, args.name)
        print(f"已改名为 {record.display_name}（{record.bot_id}）：{record.root}")
    elif command == "migrate":
        record = migrate_legacy_bot(args.data_dir, args.name)
        print(f"已迁移旧数据为 Bot {record.display_name}（{record.bot_id}）：{record.root}")
    elif command == "backup":
        from aurora_bot.backup import backup_bot

        record = backup_bot(args.data_dir, args.bot_id, args.destination)
        print(f"已备份 Bot {record.display_name}（{record.bot_id}）：{args.destination}")
    else:
        from aurora_bot.backup import restore_bot

        record = restore_bot(args.data_dir, args.source)
        print(f"已恢复 Bot {record.display_name}（{record.bot_id}）：{record.root}")
    return 0


async def run(argv: list[str] | None = None) -> int:
    """按显式产品预设创建宿主；已有插件选择与配置文件保持不变。"""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] in MANAGEMENT_COMMANDS:
        return _manage(arguments)
    parser = argparse.ArgumentParser(
        description=__doc__,
        allow_abbrev=False,
        epilog="管理 Bot：scripts/bot.py create|list|rename|migrate|backup|restore --help",
    )
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data", help="数据根目录，默认项目根目录的 data")
    parser.add_argument("--bot", help="选择 data 目录下指定 bot_id 的 Bot")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env", help="环境文件，默认项目根目录的 .env")
    parser.add_argument("--port", type=int, default=10270, help="本机 API 端口，默认 10270")
    parser.add_argument("--token-env", default="AURORA_API_TOKEN", help="访问令牌环境变量名，默认 AURORA_API_TOKEN")
    parser.add_argument("--allowed-origin", action="append", help="浏览器来源，可重复；指定后替换默认的本机 5173 来源")
    parser.add_argument("--allowed-host", action="append", help="Host 主机名，可重复；默认仅本机")
    parser.add_argument("--edit-config", action="store_true", help="开放 TOML 配置编辑，保存后重启生效")
    args = parser.parse_args(arguments)
    if not 1 <= args.port <= 65535:
        parser.error("端口须在 1 至 65535 之间")
    if args.env_file.is_file():
        load_dotenv(args.env_file, override=False)
    elif args.env_file != ROOT / ".env":
        raise FileNotFoundError(f"环境文件不存在：{args.env_file}")

    # 在模型、外部连接和后台任务创建之前验证 API 访问配置。
    access = AccessPolicy(
        token=token_from_env(args.token_env),
        allowed_origins=tuple(args.allowed_origin or ORIGINS),
        allowed_hosts=tuple(args.allowed_host or ("127.0.0.1", "localhost")),
    )
    bot_root = select_bot_root(args.data_dir, args.bot)
    if not (bot_root / "config/host.toml").exists():
        initialize(bot_root)
    arguments = ["--root", str(ROOT), "--data-dir", str(bot_root)]
    arguments.extend(
        [
            "serve",
            "--port",
            str(args.port),
            "--keys",
            "[]",
            "--endpoints",
            json.dumps([str(CONVERSATION), *([str(CONFIGURATION)] if args.edit_config else [])]),
            "--token-env",
            args.token_env,
            "--allowed-origins",
            json.dumps(access.allowed_origins),
            "--allowed-hosts",
            json.dumps(access.allowed_hosts),
        ]
    )
    runtime = Host.create(read_assembly(select_assembly(bot_root)), (), bot_root, workspace_root=ROOT)
    try:
        registered = {entry.id for entry in runtime.registry.view(kind="state_key")}
        arguments.extend(["--read-only-keys", json.dumps([str(key) for key in READ_ONLY_KEYS if key in registered])])
        return await run_cli(arguments, runtime=runtime)
    finally:
        await runtime.stop()


def main() -> int:
    """Ctrl+C 交由现有宿主收尾，启动失败不回显环境变量内容。"""
    configure_logging(console_level=logging.INFO, console_tracebacks=False)
    managing = bool(sys.argv[1:2]) and sys.argv[1] in MANAGEMENT_COMMANDS
    try:
        return asyncio.run(run())
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        if managing:
            print(str(error), file=sys.stderr)
            return 1
        logging.getLogger(__name__).exception("启动失败（%s）：%s", type(error).__name__, error)  # noqa: TRY401
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
