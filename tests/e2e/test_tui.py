"""验证原生终端、共享客户端和真实 bot 运行之间的动作关联。"""

import asyncio
import json
import os
from pathlib import Path

import pytest
from aurora_api.access import AccessPolicy
from aurora_api.server import serve
from aurora_bot.conversation import CONVERSATION
from aurora_bot.runtime import AGENTS, MESSAGES, RUN, WORK
from aurora_config import CONFIGURATION

from tests.fixtures.bot import seed, setup

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("authenticated", [False, True])
def test_native_tui_submit_append_detach_and_cancel(tmp_path, authenticated):
    async def scenario():
        host = setup(tmp_path, behavior="wait")
        process = None
        await host.start(configure=lambda: seed(host.ctx))
        token = "test-tui-access-token-123456789012" if authenticated else None
        try:
            async with serve(
                host.registry,
                keys=[AGENTS, MESSAGES, RUN, WORK],
                endpoints=[CONVERSATION, CONFIGURATION],
                port=0,
                access=AccessPolicy(token=token),
            ) as url:
                process = await asyncio.create_subprocess_exec(
                    "node",
                    "--experimental-ffi",
                    str(ROOT / "apps/aurora_tui/tests/live-process.ts"),
                    url,
                    cwd=ROOT,
                    env={**os.environ, "AURORA_TEST_ACCESS": token or ""},
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                output, errors = await asyncio.wait_for(process.communicate(), timeout=30)
                assert process.returncode == 0, errors.decode("utf-8") + output.decode("utf-8")
                assert json.loads(output.decode("utf-8").splitlines()[-1]) == {"event": "complete"}
                assert host.events.count("tool.executed") == 1
                assert host.events.count("tool.cancelled") == 1
                assert "tool.closed" not in host.events
        finally:
            if process is not None and process.returncode is None:
                process.kill()
                await process.communicate()
            await host.stop()
        assert (
            host.events.index("tool.cancelled") < host.events.index("tool.closed") < host.events.index("model.closed")
        )

    asyncio.run(scenario())
