"""单 Bot 停机目录备份与恢复；不解析配置、凭证或插件。"""

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path

from .bots import BOT_ID_PATTERN, METADATA_FILE, BotRecord, bot_id_for, list_bots, load_bot, normalize_display_name
from .ownership import bot_lock

__all__ = ["backup_bot", "restore_bot"]

_VERSION = 1
_TREES = {"config", "framework", "namespaces"}
_DIGEST = re.compile(r"[0-9a-f]{64}")


def _check_path(path: Path) -> Path:
    """拒绝路径上已有的链接、重解析点及非目录祖先。"""
    path = Path(os.path.abspath(path))
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"不允许链接或重解析点：{part}")
        if part != path and not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"路径祖先不是目录：{part}")
    return path


def _kind(path: Path) -> bool:
    """验证普通目录或单链接普通文件，返回是否为目录。"""
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"不允许链接或重解析点：{path}")
    if stat.S_ISDIR(info.st_mode):
        return True
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"不允许特殊文件或硬链接：{path}")
    return False


def _excluded(name: str, *, is_directory: bool) -> bool:
    """只排除明确的环境、日志和临时文件；插件目录不按名称猜测。"""
    if is_directory:
        return False
    name = name.casefold()
    return (
        name.startswith((".env.", ".lock.", ".tmp."))
        or name.endswith((".env", ".lock", ".lck", ".tmp", ".temp", ".log"))
        or re.fullmatch(r".+\.log\.\d+(?:\.gz)?", name) is not None
    )


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _inventory(directory: Path, *, filtered: bool) -> tuple[list[str], dict[str, str]]:
    """从真实文件树生成清单；严格模式拒绝非备份内容。"""
    directories: list[str] = []
    files: dict[str, str] = {}
    keys: set[str] = set()

    def visit(parent: Path) -> None:
        for path in sorted(parent.iterdir(), key=lambda item: item.name):
            is_directory = _kind(path)
            relative = path.relative_to(directory)
            name = relative.as_posix()
            allowed = relative.parts[0] in _TREES or name == METADATA_FILE
            if not allowed or _excluded(path.name, is_directory=is_directory):
                if filtered:
                    continue
                raise ValueError(f"备份包含范围外文件：{path}")
            # 禁止跨平台路径歧义，包括 Windows ADS、设备名及尾部空格/点。
            stem = path.name.split(".")[0].upper()
            if (
                any(char in path.name for char in '\\:<>|?*"')
                or any(ord(char) < 32 for char in path.name)
                or path.name.endswith((" ", "."))
                or stem
                in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
                or name.casefold() in keys
            ):
                raise ValueError(f"备份路径不具备跨平台唯一性：{path}")
            keys.add(name.casefold())
            if is_directory:
                if name == METADATA_FILE:
                    raise ValueError("bot.toml 必须是普通文件")
                directories.append(name)
                visit(path)
            else:
                if len(relative.parts) == 1 and name != METADATA_FILE:
                    raise ValueError(f"备份数据根必须是目录：{path}")
                files[name] = _digest(path)

    if not _kind(directory):
        raise ValueError(f"不是备份目录：{directory}")
    visit(directory)
    if METADATA_FILE not in files:
        raise ValueError("备份缺少 bot.toml")
    return sorted(directories), files


def _outside_bot_tree(path: Path) -> None:
    for parent in (path, *path.parents):
        if (parent / METADATA_FILE).exists():
            raise ValueError(f"目标不能嵌入 Bot 数据树：{path}")


def _absent(path: Path) -> None:
    if os.path.lexists(path):
        raise FileExistsError(f"目标已存在，不能覆盖：{path}")


def _publish(source: Path, target: Path) -> None:
    """原子发布目录，连并发创建的空目录也不覆盖。"""
    if os.name == "nt":
        source.rename(target)
        return
    import ctypes

    library = ctypes.CDLL(None, use_errno=True)
    rename = getattr(library, "renameat2", None)
    if rename is None:
        raise NotImplementedError("当前平台不支持无覆盖的原子目录发布")
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(source), -100, os.fsencode(target), 1) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


def _copy(source: Path, target: Path, inventory: tuple[list[str], dict[str, str]]) -> None:
    directories, files = inventory
    target.mkdir(mode=0o700)
    for name in directories:
        (target / name).mkdir()
    for name in files:
        shutil.copyfile(source / name, target / name, follow_symlinks=False)
    if _inventory(target, filtered=False) != inventory:
        raise ValueError("复制校验失败，源文件可能发生变化")


def _manifest(record: BotRecord, inventory: tuple[list[str], dict[str, str]]) -> dict[str, object]:
    directories, files = inventory
    return {
        "schema_version": _VERSION,
        "bot_id": record.bot_id,
        "display_name": record.display_name,
        "directories": directories,
        "files": files,
    }


def _read_manifest(source: Path) -> tuple[BotRecord, dict[str, object]]:
    """安全读取清单与可复算身份，不遍历或哈希数据文件。"""
    if not _kind(source):
        raise ValueError("备份源必须是目录")
    manifest_path = source / "manifest.json"
    if _kind(manifest_path):
        raise ValueError("清单必须是普通文件")
    try:
        document = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("备份清单无效") from error
    if (
        not isinstance(document, dict)
        or set(document) != {"schema_version", "bot_id", "display_name", "directories", "files"}
        or type(document["schema_version"]) is not int
        or document["schema_version"] != _VERSION
        or not isinstance(document["bot_id"], str)
        or not BOT_ID_PATTERN.fullmatch(document["bot_id"])
        or not isinstance(document["display_name"], str)
        or normalize_display_name(document["display_name"]) != document["display_name"]
        or bot_id_for(document["display_name"]) != document["bot_id"]
    ):
        raise ValueError("备份格式或身份无效")
    bot_id = document["bot_id"]
    if {path.name for path in source.iterdir()} != {"manifest.json", bot_id}:
        raise ValueError("备份目录内容无效")
    return BotRecord(bot_id, document["display_name"], source / bot_id), document


def _read_backup(source: Path) -> tuple[BotRecord, tuple[list[str], dict[str, str]]]:
    record, document = _read_manifest(source)
    inventory = _inventory(record.root, filtered=False)
    if (
        load_bot(record.root) != record
        or not isinstance(document["files"], dict)
        or any(not isinstance(value, str) or not _DIGEST.fullmatch(value) for value in document["files"].values())
        or document != _manifest(record, inventory)
    ):
        raise ValueError("备份身份或逐文件校验失败")
    return record, inventory


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("清单含重复字段")
        result[key] = value
    return result


def backup_bot(root: Path, bot_id: str, destination: Path) -> BotRecord:
    """在持有停机锁时备份指定 Bot；返回原 Bot 身份，不覆盖已有备份。"""
    if not isinstance(bot_id, str) or not BOT_ID_PATTERN.fullmatch(bot_id):
        raise ValueError("Bot ID 格式无效")
    root = _check_path(root)
    source = _check_path(root / bot_id)
    destination = _check_path(destination)
    _outside_bot_tree(destination)
    _absent(destination)
    _kind(source / METADATA_FILE)
    record = load_bot(source)
    with bot_lock(bot_id):
        _check_path(source)
        _kind(source / METADATA_FILE)
        if load_bot(source) != record:
            raise ValueError("Bot 身份发生变化")
        inventory = _inventory(source, filtered=True)
        destination.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".bot-backup-", dir=destination.parent))
        try:
            _copy(source, staging / bot_id, inventory)
            (staging / "manifest.json").write_text(
                json.dumps(_manifest(record, inventory), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            if load_bot(staging / bot_id).display_name != record.display_name:
                raise ValueError("备份身份校验失败")
            _check_path(destination)
            _absent(destination)
            _publish(staging, destination)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
    return record


def restore_bot(root: Path, source: Path) -> BotRecord:
    """校验目录备份后恢复原身份；拒绝同 ID、同名和已有目录。"""
    root = _check_path(root)
    source = _check_path(source)
    _outside_bot_tree(root)
    if root.is_relative_to(source):
        raise ValueError("恢复目标不能位于备份源目录内")
    record, _ = _read_manifest(source)
    target = root / record.bot_id
    with bot_lock(record.bot_id):
        _check_path(source)
        verified, inventory = _read_backup(source)
        if verified != record:
            raise ValueError("备份身份发生变化")
        _absent(target)
        root.mkdir(parents=True, exist_ok=True)
        _ensure_restore_name(root, record)
        staging = Path(tempfile.mkdtemp(prefix=".bot-restore-", dir=root))
        try:
            copied = staging / record.bot_id
            _copy(record.root, copied, inventory)
            if load_bot(copied).display_name != record.display_name:
                raise ValueError("恢复身份校验失败")
            _check_path(root)
            _absent(target)
            _ensure_restore_name(root, record)
            _publish(copied, target)
        finally:
            shutil.rmtree(staging)
    return BotRecord(record.bot_id, record.display_name, target)


def _ensure_restore_name(root: Path, record: BotRecord) -> None:
    for child in root.iterdir():
        _kind(child)
    for other in list_bots(root):
        if other.bot_id.casefold() == record.bot_id or other.display_name.casefold() == record.display_name.casefold():
            raise ValueError("恢复目标已有相同身份或显示名的 Bot")
    if any(path.name.casefold() == record.bot_id for path in root.iterdir()):
        raise FileExistsError("恢复目标已有同名目录")
