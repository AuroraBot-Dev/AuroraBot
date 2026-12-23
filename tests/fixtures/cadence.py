"""主动调度集成测试共用的事件、可控时钟和决策客户端。"""

import asyncio
import random
from copy import deepcopy
from typing import cast

import tomli_w
from aurora_bot.cadence import plugin as cadence_plugin
from aurora_bot.cadence.state import CHECKPOINT
from aurora_bot.cadence.timing import CadenceTiming
from aurora_core import Id
from aurora_core.registry import RegistryEntry
from aurora_model.config import BINDINGS
from aurora_model.config import CONFIG as MODEL_CONFIG
from aurora_model.registry import ADAPTERS, ModelAdapter
from aurora_world.records import plugin as records_plugin
from aurora_world.sources import plugin as world_plugin

from tests.fixtures.bot import seed, setup

LOCATION = {"instance_id": "main"}


def forwarding(root):
    path = root / "config/org.aurora.bot/cadence.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(tomli_w.dumps({}), encoding="utf-8")
    return setup(root, extra_plugins=(records_plugin(), world_plugin(), cadence_plugin()))


def state(ctx):
    return cast(dict, ctx.get(CHECKPOINT, location=LOCATION))


async def until(predicate):
    async with asyncio.timeout(3):
        while not predicate():
            await asyncio.sleep(0)


def append(assembly, identity="one", *, source="selected", payload=None):
    assert assembly.world_records is not None
    assembly.world_records.open()
    return assembly.world_records.append(
        source_id=source, message_id=identity, payload=identity if payload is None else payload
    )


class Clock:
    def __init__(self):
        self.now = 1000.0
        self.waits = asyncio.Queue()
        self.delays = []
        self.timing = CadenceTiming(lambda: self.now, self.sleep, random.Random(7).uniform, lambda: self.now)

    async def sleep(self, delay):
        gate = asyncio.get_running_loop().create_future()
        self.delays.append(delay)
        self.waits.put_nowait((delay, gate))
        await gate

    async def tick(self):
        async with asyncio.timeout(3):
            while True:
                delay, gate = await self.waits.get()
                if not gate.done():
                    break
        self.now += delay
        gate.set_result(None)
        return len(self.delays)


class Decisions:
    def __init__(self):
        self.choice = "observe"
        self.requests = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.hold = False
        self.closed = False
        self.cleaned = False

    async def choose(self, request):
        self.requests.append(deepcopy(request))
        self.entered.set()
        try:
            if self.hold:
                await self.release.wait()
            return self.choice
        finally:
            self.cleaned = True

    async def aclose(self):
        assert not self.hold or self.cleaned
        self.closed = True


def deciding(root, *, decision_config=None):
    clock, decisions = Clock(), Decisions()
    path = root / "config/org.aurora.bot/cadence.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            tomli_w.dumps(
                {
                    "decision": {
                        "active_seconds": 5,
                        "idle_seconds": 60,
                        **(decision_config or {}),
                    },
                }
            ),
            encoding="utf-8",
        )
    host = setup(
        root,
        extra_plugins=(records_plugin(), world_plugin(), cadence_plugin()),
        assembly_options={"cadence_timing": clock.timing, "decision_profile": "decision"},
    )

    async def factory(config, *, api_key=None):
        host.events.append("decision.created")
        return decisions

    adapter = Id("dev.cadence:adapters/choice")
    host.registry.register(
        RegistryEntry(adapter, "adapter", ModelAdapter("choice", factory), "test", register_to=ADAPTERS)
    )

    def configure():
        seed(host, tools=False)
        host.bot_options["notes"] = {"enabled": True}
        host.ctx.set(
            MODEL_CONFIG,
            {**cast(dict, host.ctx.get(MODEL_CONFIG)), "decision": {"adapter": str(adapter), "model": "fake"}},
        )
        host.ctx.set(BINDINGS, {**cast(dict, host.ctx.get(BINDINGS)), "cadence": "decision"})

    return host, clock, decisions, configure


async def tick(clock, ctx):
    previous = state(ctx)["observation"]
    waits = await clock.tick()
    await until(
        lambda: state(ctx)["observation"] != previous or state(ctx)["error"] is not None or len(clock.delays) > waits
    )
