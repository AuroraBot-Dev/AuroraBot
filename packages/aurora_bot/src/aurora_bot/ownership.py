"""同用户范围内按 Bot 身份持有进程级非阻塞运行锁。"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .bots import BOT_ID_PATTERN


@contextmanager
def bot_lock(bot_id: str) -> Iterator[None]:
    """独占一个 Bot 身份；锁文件永久保留，句柄关闭或进程退出时释放锁。"""
    if not isinstance(bot_id, str) or not BOT_ID_PATTERN.fullmatch(bot_id):
        raise ValueError("Bot ID 必须为 16 位小写十六进制字符串")
    directory = Path.home() / ".aurora" / "bot-locks"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / f"{bot_id}.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt

            if os.fstat(stream.fileno()).st_size == 0:
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise RuntimeError(f"Bot 正在运行或执行离线操作：{bot_id}") from error
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise RuntimeError(f"Bot 正在运行或执行离线操作：{bot_id}") from error
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
