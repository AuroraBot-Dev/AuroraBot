"""通过默认装配与假模型验收 cadence 的逐条转交、故障和持久恢复。"""

import asyncio
from dataclasses import asdict
from typing import cast

import pytest
import tomli_w
from aurora_bot.cadence import plugin as cadence_plugin
from aurora_bot.cadence.state import CHECKPOINT, CONFIG_STATE
from aurora_control import ExecutionRequest
from aurora_core import Id
from aurora_core.discovery import Plugin
from aurora_core.registry import RegistryEntry
from aurora_core.snapshots import JsonSnapshotStore
from aurora_world import (
    RECORDS,
    SOURCES,
    SourceInstance,
    SourceSpec,
    SourceUnavailableError,
)
from aurora_world.configuration import plugin as world_configuration_plugin
from aurora_world.records import plugin as records_plugin
from aurora_world.sources import plugin as world_plugin

from tests.fixtures.bot import seed, setup

LOCATION = {"instance_id": "main"}


def configured(root):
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


def test_forwarding_preserves_payload_and_accepts_during_same_run(tmp_path):
    async def scenario():
        host = configured(tmp_path)
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        entered, release = asyncio.Event(), asyncio.Event()
        original = host.bot.runtime._activate

        async def hold(request):
            entered.set()
            await release.wait()
            await original(request)

        host.bot.runtime._activate = hold
        try:
            other = append(host.bot, "other-source", source="other")
            payload = {"text": "保留原始内容", "items": [1, False, None, {"nested": "值"}]}
            first = append(host.bot, payload=payload)
            await entered.wait()
            handle = host.bot.runtime.current
            assert handle is not None
            second = append(host.bot, "two", payload=["独立消息"])
            assert append(host.bot, payload=payload).duplicate
            await until(lambda: len(state(host.ctx)["receipts"]) == 3)
            receipts = state(host.ctx)["receipts"]
            assert [item["message"]["position"] for item in receipts] == [
                asdict(other.record.position),
                asdict(first.record.position),
                asdict(second.record.position),
            ]
            assert {item["message"]["source_id"] for item in receipts} == {"selected", "other"}
            assert {item["run_id"] for item in receipts} == {handle.run_id}
            assert state(host.ctx)["pending"] is None and not handle.done
            assert host.bot.agent is not None
            inbox = host.bot.agent.pending(ExecutionRequest("inspect"))
            assert [item["payload"] for item in inbox] == ["other-source", payload, ["独立消息"]]
            assert [item["id"] for item in inbox] == [item["guidance_id"] for item in receipts]
            release.set()
            assert (await handle.wait()).status == "completed"
            assert host.clients[0].requests
        finally:
            release.set()
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("presentation", ["time", "events"])
def test_context_time_refresh_does_not_loop_in_raw_forwarding(tmp_path, presentation):
    async def scenario():
        host = configured(tmp_path)
        assert host.bot.world_records is not None
        host.bot.world_records.select("clock", presentation)
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        try:
            for index, trigger in enumerate(("startup", "context", "rhythm")):
                append(host.bot, str(index), source="clock", payload={"kind": "time", "trigger": trigger})
                if trigger != "context":
                    await until(lambda index=index: len(state(host.ctx)["receipts"]) == (1 if index == 0 else 2))
                    await until(lambda: host.bot.runtime.current is None)
                else:
                    for _ in range(5):
                        await asyncio.sleep(0)
                    assert len(state(host.ctx)["receipts"]) == 1
            assert [item["message"]["payload"]["trigger"] for item in state(host.ctx)["receipts"]] == [
                "startup",
                "rhythm",
            ]
            assert len(host.bot.world_records.read()) == (3 if presentation == "events" else 0)
        finally:
            await host.stop()

    asyncio.run(scenario())


def test_start_reads_backlog_and_restart_does_not_replay_receipts(tmp_path):
    async def scenario():
        for restart in (False, True):
            host = configured(tmp_path)

            def configure(ctx=host.ctx, restart=restart, assembly=host.bot):
                seed(ctx, tools=False)
                if not restart:
                    append(assembly)

            await host.start(configure=configure)
            try:
                await until(lambda ctx=host.ctx: len(state(ctx)["receipts"]) == 1)
                if not restart:
                    await until(lambda assembly=host.bot: assembly.runtime.current is None)
                    assert host.clients[0].requests
                    saved = state(host.ctx)
                else:
                    for _ in range(4):
                        await asyncio.sleep(0)
                    assert host.clients[0].requests == [] and state(host.ctx) == saved
                    assert append(host.bot).duplicate
                    append(host.bot, "two")
                    await until(lambda ctx=host.ctx: len(state(ctx)["receipts"]) == 2)
                    assert state(host.ctx)["receipts"][0] == saved["receipts"][0]
                    await until(lambda assembly=host.bot: assembly.runtime.current is None)
            finally:
                await host.stop()
            snapshot = JsonSnapshotStore(tmp_path / "framework/ctx.json").load()
            assert any(item.address.key == CHECKPOINT for item in snapshot)
            assert all(item.address.key != CONFIG_STATE for item in snapshot)

    asyncio.run(scenario())


@pytest.mark.parametrize("fault", ["before_submit", "after_submit", "commit"])
def test_uncertain_transfer_pauses_without_replay_even_after_restart(tmp_path, monkeypatch, fault):
    async def scenario():
        host = configured(tmp_path)
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        submit, write = host.bot.runtime.submit, host.ctx.set
        submissions = []

        def faulty_submit(payload, **kwargs):
            if fault == "after_submit":
                submissions.append(submit(payload, **kwargs))
            raise RuntimeError("不可保存的异常详情")

        def faulty_write(key, value, **kwargs):
            if key == CHECKPOINT and value["receipts"]:
                raise RuntimeError("回执写入失败")
            write(key, value, **kwargs)

        if fault == "commit":
            monkeypatch.setattr(host.ctx, "set", faulty_write)
        else:
            monkeypatch.setattr(host.bot.runtime, "submit", faulty_submit)
        try:
            append(host.bot)
            await until(lambda: state(host.ctx)["error"] == "TransferUncertain")
            assert state(host.ctx)["position"] is None and state(host.ctx)["pending"]["message_id"] == "one"
            append(host.bot, "two")
            await asyncio.sleep(0)
            assert state(host.ctx)["receipts"] == []
            assert len(submissions) == (1 if fault == "after_submit" else 0)
        finally:
            await host.stop()
        assert "不可保存的异常详情" not in (tmp_path / "framework/ctx.json").read_text(encoding="utf-8")
        restored = configured(tmp_path)
        await restored.start()
        try:
            append(restored.bot, "three")
            await asyncio.sleep(0)
            assert restored.clients[0].requests == [] and restored.bot.runtime.current is None
            assert state(restored.ctx)["error"] == "TransferUncertain"
            assert state(restored.ctx)["pending"]["message_id"] == "one"
        finally:
            await restored.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("fault", ["anchor", "journal", "pending"])
def test_recovery_requires_matching_cursor_and_resolved_intent(tmp_path, fault):
    async def scenario():
        host = configured(tmp_path)
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        append(host.bot)
        await until(lambda: len(state(host.ctx)["receipts"]) == 1)
        await until(lambda: host.bot.runtime.current is None)
        await host.stop()
        restored = configured(tmp_path)

        def configure():
            if fault == "anchor":
                append(restored.bot, "two")
                append(restored.bot, "three")
                assert restored.bot.world_records is not None
                db = restored.bot.world_records._connection()
                with db:
                    db.execute("UPDATE events SET record_id='different-anchor' WHERE sequence=1")
            elif fault == "journal":
                checkpoint = state(restored.ctx)
                checkpoint["position"]["journal_id"] = "different-journal"
                for receipt in checkpoint["receipts"]:
                    receipt["message"]["position"]["journal_id"] = "different-journal"
                restored.ctx.set(CHECKPOINT, checkpoint, location=LOCATION)
            elif fault == "pending":
                record = append(restored.bot, "two").record
                restored.ctx.set(
                    CHECKPOINT,
                    {
                        **state(restored.ctx),
                        "pending": {
                            "kind": "event",
                            "position": asdict(record.position),
                            "source_id": record.source_id,
                            "message_id": record.message_id,
                            "payload": record.payload,
                        },
                    },
                    location=LOCATION,
                )

        await restored.start(configure=configure)
        try:
            expected = {
                "anchor": "CursorInvalid",
                "journal": "CursorInvalid",
                "pending": "TransferUncertain",
            }[fault]
            await until(lambda: state(restored.ctx)["error"] == expected)
            assert restored.clients[0].requests == [] and restored.bot.runtime.current is None
            assert (await restored.bot.runtime.submit("暂停世界转发期间的直接交流").run.wait()).status == "completed"
            assert state(restored.ctx)["error"] == expected
        finally:
            await restored.stop()

    asyncio.run(scenario())


def test_default_configuration_forwards_all_sources_and_shutdown_does_not_leave_tasks(tmp_path):
    async def scenario():
        host = configured(tmp_path)
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        append(host.bot)
        await until(lambda: len(state(host.ctx)["receipts"]) == 1)
        await until(lambda: host.bot.runtime.current is None)
        assert host.clients[0].requests and state(host.ctx)["error"] is None
        await host.stop()
        (tmp_path / "config/org.aurora.bot/cadence.toml").write_text("", encoding="utf-8")
        restored = configured(tmp_path)
        await restored.start()
        await restored.stop()
        assert not [task for task in asyncio.all_tasks() if task.get_name().startswith("cadence-")]

    asyncio.run(scenario())


def test_cancel_waits_for_cleanup_then_accepts_next_world_message(tmp_path):
    async def scenario():
        host = configured(tmp_path)
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        entered, cleaning, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        original = host.bot.runtime._activate
        calls = 0

        async def hold(request):
            nonlocal calls
            calls += 1
            if calls == 1:
                try:
                    entered.set()
                    await asyncio.Event().wait()
                finally:
                    cleaning.set()
                    await release.wait()
            await original(request)

        host.bot.runtime._activate = hold
        try:
            append(host.bot)
            await entered.wait()
            handle = host.bot.runtime.current
            assert handle is not None
            cancel = asyncio.create_task(host.bot.runtime.cancel(handle.run_id))
            await cleaning.wait()
            append(host.bot, "two")
            for _ in range(4):
                await asyncio.sleep(0)
            assert len(state(host.ctx)["receipts"]) == 1 and state(host.ctx)["error"] is None
            release.set()
            assert await cancel
            await until(lambda: len(state(host.ctx)["receipts"]) == 2)
            assert state(host.ctx)["receipts"][1]["run_id"] != handle.run_id
            await until(lambda: host.bot.runtime.current is None)
        finally:
            release.set()
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("fail_start", [False, True])
def test_source_lifecycle_and_partial_start_cleanup(tmp_path, fail_start):
    async def scenario():
        events = []
        emitters = []
        source = Id("dev.cadence:sources/test")

        async def factory(*, source_id, emit, config, resources):
            emitters.append(emit)

            async def start():
                events.append("start")
                emit(message_id="one", payload="启动消息")
                if fail_start:
                    raise RuntimeError("来源启动失败")

            async def stop():
                events.append("stop")
                with pytest.raises(SourceUnavailableError):
                    emit(message_id="late", payload="关闭时拒绝")

            async def close():
                events.append("close")

            return SourceInstance(start, stop, close)

        for relative, value in (
            ("org.aurora.bot/cadence.toml", {}),
            ("org.aurora.world/plugin.config.toml", {"sources": [{"source": str(source), "source_id": "selected"}]}),
        ):
            path = tmp_path / "config" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(tomli_w.dumps(value), encoding="utf-8")
        host = setup(
            tmp_path,
            extra_plugins=(
                records_plugin(),
                world_plugin(),
                world_configuration_plugin(),
                cadence_plugin(),
                Plugin("test", (RegistryEntry(source, "source", SourceSpec(factory), "test", register_to=SOURCES),)),
            ),
        )
        if fail_start:
            with pytest.raises(RuntimeError, match="来源启动失败"):
                await host.start(configure=lambda: seed(host.ctx, tools=False))
        else:
            await host.start(configure=lambda: seed(host.ctx, tools=False))
            await until(lambda: len(state(host.ctx)["receipts"]) == 1)
            await until(lambda: host.bot.runtime.current is None)
        await host.stop()
        assert events == ["start", "stop", "close"] and host.clients[0].closed
        with pytest.raises(SourceUnavailableError):
            emitters[0](message_id="closed", payload="关闭后拒绝")
        assert not [task for task in asyncio.all_tasks() if task.get_name().startswith("cadence-")]
        snapshot = JsonSnapshotStore(tmp_path / "framework/ctx.json").load()
        world = cast(dict, next(item.value for item in snapshot if item.address.key == RECORDS))
        assert [item["message_id"] for item in world["records"]] == ["one"]

    asyncio.run(scenario())


def test_forwarding_reads_durable_backlog_outside_recent_view(tmp_path):
    async def scenario():
        host = configured(tmp_path)
        assert host.bot.world_records is not None
        records = host.bot.world_records
        clock = [10000.0]
        records.now = lambda: clock[0]

        def configure():
            seed(host.ctx, tools=False)
            for index in range(5):
                append(host.bot, str(index))
            clock[0] += 3600
            records.refresh()
            assert cast(dict, host.ctx.get(RECORDS))["records"] == []

        await host.start(configure=configure)
        try:
            await until(lambda: len(state(host.ctx)["receipts"]) == 5)
            assert state(host.ctx)["error"] is None
            assert [item["message"]["message_id"] for item in state(host.ctx)["receipts"]] == [str(i) for i in range(5)]
            assert append(host.bot, "0").duplicate
            await asyncio.sleep(0)
            assert len(state(host.ctx)["receipts"]) == 5
        finally:
            await host.stop()

    asyncio.run(scenario())


@pytest.mark.parametrize("archive", [False, True])
def test_environment_sources_wake_without_changing_world_presentation(tmp_path, archive):
    from aurora_world import ENVIRONMENT
    from aurora_world.environment import TIME
    from aurora_world.environment import plugin as environment_plugin

    async def scenario():
        path = tmp_path / "config/org.aurora.world/plugin.config.toml"
        path.parent.mkdir(parents=True)
        source = {"source": str(TIME), "source_id": "selected"}
        if archive:
            source["presentation"] = "events"
        path.write_text(tomli_w.dumps({"sources": [source]}), encoding="utf-8")
        (tmp_path / "config/org.aurora.bot").mkdir(parents=True)
        (tmp_path / "config/org.aurora.bot/cadence.toml").write_text("", encoding="utf-8")
        host = setup(
            tmp_path,
            extra_plugins=(
                records_plugin(),
                world_plugin(),
                world_configuration_plugin(),
                environment_plugin(),
                cadence_plugin(),
            ),
        )
        await host.start(configure=lambda: seed(host.ctx, tools=False))
        try:
            assert host.bot.world_records is not None
            if archive:
                await until(lambda: len(state(host.ctx)["receipts"]) == 1)
                assert host.bot.world_records.read()[0].source_id == "selected"
            else:
                await until(lambda: bool(host.ctx.list(key=ENVIRONMENT, location={"source_id": "selected"})))
                assert host.bot.world_records.presentation("selected") == "time"
                assert host.bot.world_records.read() == ()
                await until(lambda: len(state(host.ctx)["receipts"]) == 1)
                assert state(host.ctx)["position"] is None
                assert state(host.ctx)["receipts"][0]["message"]["kind"] == "environment"
                assert "selected" in state(host.ctx)["environment_positions"]
                assert state(host.ctx)["error"] is None
                await until(lambda: host.bot.runtime.current is None)
                assert host.clients[0].requests
        finally:
            await host.stop()
        assert host.clients[0].closed

    asyncio.run(scenario())


def test_environment_progress_survives_restart_without_replaying_retained_observations(tmp_path):
    async def scenario():
        for restart in (False, True):
            host = configured(tmp_path)
            records = host.bot.world_records
            assert records is not None
            records.select("time", "time")
            await host.start(configure=(None if restart else lambda ctx=host.ctx: seed(ctx, tools=False)))
            try:
                if not restart:
                    records.append(source_id="time", message_id="first", payload="时间一")
                await until(lambda ctx=host.ctx: len(state(ctx)["receipts"]) == 1)
                await until(lambda assembly=host.bot: assembly.runtime.current is None)
                if restart:
                    await asyncio.sleep(0)
                    assert host.clients[0].requests == []
                    records.append(source_id="time", message_id="second", payload="时间二")
                    await until(lambda ctx=host.ctx: len(state(ctx)["receipts"]) == 2)
                    await until(lambda assembly=host.bot: assembly.runtime.current is None)
                    assert host.clients[0].requests
                assert state(host.ctx)["position"] is None
                assert records.read() == ()
            finally:
                await host.stop()

    asyncio.run(scenario())
