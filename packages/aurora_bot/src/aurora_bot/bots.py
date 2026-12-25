"""按显示名哈希分配 Bot 目录，管理创建、发现、改名和旧数据迁移。"""

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from aurora_core.directories import DataDirectories

from .preset import PRESETS, initialize

__all__ = [
    "BotRecord",
    "bot_id_for",
    "create_bot",
    "is_legacy_root",
    "list_bots",
    "load_bot",
    "migrate_legacy_bot",
    "normalize_display_name",
    "rename_bot",
    "select_bot_root",
]

METADATA_FILE = "bot.toml"
SCHEMA_VERSION = 1
BOT_ID_LENGTH = 16
BOT_ID_PATTERN = re.compile(r"^[0-9a-f]{16}$")


@dataclass(frozen=True)
class BotRecord:
    """Bot 个体身份；目录路径由不可变 bot_id 定位。"""

    bot_id: str
    display_name: str
    root: Path


def normalize_display_name(name: str) -> str:
    """统一显示名排版并拒绝空名与控制字符。"""
    if not isinstance(name, str):
        raise TypeError("Bot 名称必须为字符串")
    normalized = unicodedata.normalize("NFC", name).strip()
    if not normalized:
        raise ValueError("Bot 名称不能为空")
    if len(normalized) > 128:
        raise ValueError("Bot 名称不能超过 128 个字符")
    if any(unicodedata.category(char).startswith("C") for char in normalized):
        raise ValueError("Bot 名称不能包含控制字符")
    return normalized


def _name_key(name: str) -> str:
    return normalize_display_name(name).casefold()


def bot_id_for(name: str) -> str:
    """由规范化显示名计算稳定可复算的目录身份。"""
    normalized = normalize_display_name(name)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:BOT_ID_LENGTH]


def _metadata_bytes(bot_id: str, display_name: str) -> bytes:
    content = (
        f"schema_version = {SCHEMA_VERSION}\n"
        f"bot_id = {json.dumps(bot_id)}\n"
        f"display_name = {json.dumps(display_name, ensure_ascii=False)}\n"
    )
    return content.encode("utf-8")


def _write_atomic(path: Path, content: bytes) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def _read_metadata(directory: Path) -> tuple[str, str]:
    path = directory / METADATA_FILE
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f"无法读取 Bot 元数据：{path}") from error
    if not isinstance(document, dict) or document.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"不支持的 Bot 元数据版本：{path}")
    if set(document) != {"schema_version", "bot_id", "display_name"}:
        raise ValueError(f"Bot 元数据字段无效：{path}")
    bot_id = document.get("bot_id")
    display_name = document.get("display_name")
    if not isinstance(bot_id, str) or not BOT_ID_PATTERN.fullmatch(bot_id):
        raise ValueError(f"Bot 元数据 bot_id 无效：{path}")
    if not isinstance(display_name, str):
        raise TypeError(f"Bot 元数据 display_name 无效：{path}")
    normalized = normalize_display_name(display_name)
    if normalized != display_name:
        raise ValueError(f"Bot 元数据 display_name 未规范化：{path}")
    expected = bot_id_for(display_name)
    if bot_id != expected:
        raise ValueError(f"Bot 元数据 bot_id 与显示名不一致：{path}")
    if directory.name != bot_id:
        raise ValueError(f"Bot 目录名与 bot_id 不一致：{directory}")
    return bot_id, display_name


def load_bot(directory: Path) -> BotRecord:
    """读取并核对单个 Bot 目录；元数据与目录名不一致时拒绝加载。"""
    directory = Path(directory)
    if not directory.is_dir() or not (directory / METADATA_FILE).is_file():
        raise FileNotFoundError(f"不是 Bot 目录：{directory}")
    bot_id, display_name = _read_metadata(directory)
    return BotRecord(bot_id, display_name, directory)


def is_legacy_root(root: Path) -> bool:
    """识别尚未迁移的单一数据根目录布局。"""
    root = Path(root)
    return root.is_dir() and not (root / METADATA_FILE).exists() and (root / "config/host.toml").is_file()


def list_bots(root: Path) -> tuple[BotRecord, ...]:
    """只发现带 bot.toml 的直接子目录，不读取或改动其他目录。"""
    root = Path(root)
    if (root / METADATA_FILE).is_file():
        return (load_bot(root),)
    if not root.is_dir():
        return ()
    records = []
    keys: dict[str, str] = {}
    for child in sorted(root.iterdir(), key=lambda path: path.name):
        if not child.is_dir() or child.name.startswith(".") or not (child / METADATA_FILE).is_file():
            continue
        record = load_bot(child)
        key = _name_key(record.display_name)
        if key in keys:
            raise ValueError(f"发现重名 Bot：{keys[key]} 与 {record.display_name}")
        keys[key] = record.display_name
        records.append(record)
    return tuple(records)


def select_bot_root(root: Path, bot_id: str | None = None) -> Path:
    """定位待加载的数据根目录；显式 bot_id 优先，空目录保留旧自动初始化行为。"""
    root = Path(root)
    if bot_id is not None:
        if not BOT_ID_PATTERN.fullmatch(bot_id):
            raise ValueError(f"Bot ID 格式无效：{bot_id}")
        record = load_bot(root / bot_id)
        return record.root
    if (root / METADATA_FILE).is_file():
        load_bot(root)
        return root
    if (root / "config/host.toml").is_file():
        return root
    bots = list_bots(root)
    if len(bots) == 1:
        return bots[0].root
    if not bots:
        return root
    available = "、".join(f"{record.bot_id}（{record.display_name}）" for record in bots)
    raise ValueError(f"发现多个 Bot，请使用 --bot 指定：{available}")


def _ensure_unique_name(root: Path, name: str, *, ignore: str | None = None) -> None:
    key = _name_key(name)
    for record in list_bots(root):
        if record.bot_id == ignore:
            continue
        if _name_key(record.display_name) == key:
            raise ValueError(f"Bot 名称已存在：{record.display_name}")


def create_bot(root: Path, display_name: str, *, preset: str = "default", output: TextIO = sys.stdout) -> BotRecord:
    """在 data 根目录下创建新 Bot；任何失败都清理临时目录，不覆盖已有目录。"""
    if preset not in PRESETS:
        raise ValueError(f"未知产品预设：{preset}")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    name = normalize_display_name(display_name)
    _ensure_unique_name(root, name)
    bot_id = bot_id_for(name)
    target = root / bot_id
    if target.exists():
        raise FileExistsError(f"Bot 目录已存在，不能复用：{target}")
    staging = Path(tempfile.mkdtemp(prefix=".bot-create-", dir=root))
    try:
        _write_atomic(staging / METADATA_FILE, _metadata_bytes(bot_id, name))
        initialize(staging, preset=preset, output=output)
        directories = DataDirectories(staging)
        directories.configuration()
        directories.context_snapshot()
        if target.exists():
            raise FileExistsError(f"Bot 目录已存在，不能复用：{target}")
        staging.rename(target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return BotRecord(bot_id, name, target)


def rename_bot(root: Path, bot_id: str, new_display_name: str) -> BotRecord:
    """独占新旧 Bot 身份后改名并迁移目录；失败时持锁回滚到原目录。"""
    from contextlib import ExitStack

    from .ownership import bot_lock

    root = Path(root)
    name = normalize_display_name(new_display_name)
    new_id = bot_id_for(name)
    with ExitStack() as locks:
        for identity in sorted({bot_id, new_id}):
            locks.enter_context(bot_lock(identity))
        current = load_bot(root / bot_id)
        if name == current.display_name:
            raise ValueError("Bot 名称未变化")
        _ensure_unique_name(root, name, ignore=current.bot_id)
        target = root / new_id
        if target.exists():
            raise FileExistsError(f"目标 Bot 目录已存在：{target}")
        temporary = current.root / f".{METADATA_FILE}.{os.getpid()}.tmp"
        _write_atomic(temporary, _metadata_bytes(new_id, name))
        try:
            current.root.rename(target)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        try:
            os.replace(target / temporary.name, target / METADATA_FILE)
        except BaseException:
            try:
                target.rename(current.root)
            except BaseException as rollback:
                raise RuntimeError(f"Bot 改名失败且回滚目录失败：{rollback}") from rollback
            temporary.unlink(missing_ok=True)
            raise
    return BotRecord(new_id, name, target)


def migrate_legacy_bot(root: Path, display_name: str) -> BotRecord:
    """显式把旧的单数据根目录内容迁入按新身份分配的 Bot 目录。"""
    root = Path(root)
    if not is_legacy_root(root):
        raise ValueError(f"未发现待迁移的旧数据根目录：{root}")
    if (root / METADATA_FILE).is_file():
        raise ValueError(f"根目录已是 Bot 目录，不能再次迁移：{root}")
    name = normalize_display_name(display_name)
    _ensure_unique_name(root, name)
    bot_id = bot_id_for(name)
    target = root / bot_id
    if target.exists():
        raise FileExistsError(f"目标 Bot 目录已存在：{target}")
    entries = [
        child
        for child in sorted(root.iterdir(), key=lambda path: path.name)
        if not (child.is_dir() and (child / METADATA_FILE).is_file())
    ]
    staging = Path(tempfile.mkdtemp(prefix=".bot-migrate-", dir=root))
    moved: list[Path] = []
    try:
        for entry in entries:
            destination = staging / entry.name
            entry.rename(destination)
            moved.append(entry)
        _write_atomic(staging / METADATA_FILE, _metadata_bytes(bot_id, name))
        staging.rename(target)
    except BaseException:
        for entry in reversed(moved):
            destination = staging / entry.name
            if destination.exists():
                destination.rename(entry)
        metadata = staging / METADATA_FILE
        if metadata.exists():
            metadata.unlink()
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
    return BotRecord(bot_id, name, target)
