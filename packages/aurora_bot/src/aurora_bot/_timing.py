"""主动决策和计划唤醒的可中断计时。"""

import asyncio
from collections.abc import Awaitable


async def wait_for_change_or_timer(changed: asyncio.Event, timer: Awaitable[None]) -> None:
    """本次等待持有独立计时器，事件和计时器任一完成后收回另一项。"""
    tasks = (asyncio.ensure_future(timer), asyncio.create_task(changed.wait()))
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
