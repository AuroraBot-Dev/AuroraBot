"""按原样转发或上下文节律决策，向默认 bot 的既有运行所有者提交引导。"""

import asyncio
import hashlib
import logging
from collections.abc import Callable
from dataclasses import asdict
from typing import cast
from uuid import uuid4

from aurora_agent.react import AgentBusyError
from aurora_agent.runtime import AgentRuntime
from aurora_control import ExecutionRequest
from aurora_core import plug
from aurora_core.ctx import Context, StateChange
from aurora_core.json_data import decode_json, encode_json
from aurora_model.contract import ChoiceClient
from aurora_model.usage import usage_scope
from aurora_world import ENVIRONMENT, RECORDS, CursorError, WorldRecords

from .._timing import wait_for_change_or_timer
from ..autonomy_trace import record_decision
from ..context_view import BusinessContextView
from ..plugins.cadence._meta import CLEAN, PREPARE, START, STOP
from ..plugins.runtime._meta import AGENTS, AUTONOMY_TRACE, MESSAGES, RUN, WORK
from ..self_control_state import SELF_CONTROL
from .decision_state import CHOICES, initial_state
from .inputs import decision_guidance, decision_request, guidance_references, model_guidance, observation_material
from .rhythm import CadenceRhythm
from .state import CADENCE_CONFIG, CHECKPOINT, CONFIG_STATE, position, upgrade_checkpoint
from .timing import CadenceTiming

logger = logging.getLogger(__name__)


def _record_position(record: dict) -> dict:
    return {key: record[key] for key in ("journal_id", "sequence", "record_id")}


class Cadence:
    """每个默认 bot 仅装配一个转发所有者；不创建激活或等待业务完成。

    持久状态按 bot instance_id 定位。原样转发逐条读取历史并保留完整关联；决策模式
    观察有界业务视图，分开记录观察和引导，仅保留最近 64 条投递回执。
    游标缺口和未知投递均暂停，恢复不清除诊断；不承诺崩溃下的恰好一次投递。
    """

    def __init__(
        self,
        ctx: Context,
        *,
        instance_id: str,
        owner: str,
        timing: CadenceTiming | None = None,
        paused: Callable[[], bool] = lambda: False,
    ) -> None:
        self.ctx = ctx
        self.runtime: AgentRuntime
        self.records: WorldRecords
        self.owner = owner
        self.instance_id = instance_id
        self._location: dict[str, str] = {}
        self._state: dict = {}
        self._accepting = False
        self._subscription: str | None = None
        self._environment_subscription: str | None = None
        self._worker: asyncio.Task[None] | None = None
        self._changed = asyncio.Event()
        self._timing = timing or CadenceTiming()
        self._paused = paused
        self._control = None
        self._control_subscription: str | None = None
        self._decision_config: dict | None = None
        self._decision_client: ChoiceClient | None = None
        self._decision_view: BusinessContextView | None = None
        self._rhythm: CadenceRhythm | None = None
        self._last_material: str | None = None
        self._last_evaluated_at = 0.0
        self._trace_entry: dict | None = None
        self._trace_handoff = False
        self._trace_paused = False

    def bind(self, *, runtime, records, choice=None, view=None, control=None):
        self.runtime, self.records = runtime, records
        self._decision_client, self._decision_view = choice, view
        self._control = control
        if control is not None:
            self._paused = control.paused

    def _save(self, **changes: object) -> None:
        state = {**self._state, **changes}
        self.ctx.set(CHECKPOINT, state, location=self._location)
        self._state = state

    def _begin_trace(self, *, choice=None, references=(), omitted=0) -> None:
        self._trace_handoff = False
        self._trace_entry = {
            "id": uuid4().hex,
            "at": self._timing.now(),
            "choice": choice,
            "disposition": "pending",
            "references": list(references),
            "omitted": omitted,
        }

    def _trace(self, disposition: str, **changes: object) -> None:
        """旁路记录不参与调度，失败不改变既有交接状态。"""
        if self._trace_entry is None:
            return
        self._trace_entry = {**self._trace_entry, **changes, "disposition": disposition}
        record_decision(self.ctx, self.owner, self._trace_entry)

    def _trace_pause(self) -> None:
        if not self._trace_paused:
            self._begin_trace()
            self._trace("paused")
            self._trace_entry = None
            self._trace_paused = True

    def _trace_interrupted(self) -> None:
        """取消不覆盖已明确的处置，只有自动引导暂停才记 paused。"""
        if self._trace_entry is not None and self._trace_entry["disposition"] == "pending":
            self._trace("uncertain" if self._trace_handoff else "paused" if self._paused() else "failed")

    def _recover_trace(self) -> None:
        """核对已有待定记录；接纳回执优先，不重放或补造观察历史。"""
        try:
            trace = self.ctx.get(AUTONOMY_TRACE, location=self._location)
        except KeyError:
            return
        for entry in cast(dict, trace)["entries"]:
            if entry["disposition"] != "pending":
                continue

            def matches(saved, entry=entry):
                if saved is None:
                    return False
                if self._state["version"] == 4:
                    return entry["id"] == saved["decision"]["id"]
                message = saved.get("message", saved)
                return entry["choice"] == "forward" and any(
                    reference.get("source_id") == message["source_id"]
                    and all(reference.get(key) == value for key, value in message["position"].items())
                    for reference in entry["references"]
                )

            receipt = next((item for item in reversed(self._state["receipts"]) if matches(item)), None)
            disposition = "submitted" if receipt else "uncertain" if matches(self._state["pending"]) else "failed"
            recovered = {key: entry[key] for key in ("id", "at", "choice", "references", "omitted")}
            if receipt is not None:
                recovered["receipt"] = {key: receipt[key] for key in ("guidance_id", "sequence", "run_id")}
            record_decision(self.ctx, self.owner, {**recovered, "disposition": disposition})

    def _pause(self, error: str) -> None:
        self.stop_accepting()
        self._save(error=error)
        logger.error("cadence 已暂停：%s", error)

    @plug(PREPARE)
    async def prepare(self) -> None:
        config = cast(dict, CADENCE_CONFIG.parse(self.ctx.get(CONFIG_STATE)))
        self._decision_config = config.get("decision")
        if self._decision_config is not None and (self._decision_client is None or self._decision_view is None):
            raise ValueError("cadence 决策模式必须显式绑定 choice 和 view 资源")
        self._location = {"instance_id": self.owner}
        try:
            stored = self.ctx.get(CHECKPOINT, location=self._location)
        except KeyError:
            stored = None
        if stored is None:
            self._state = (
                initial_state()
                if self._decision_config is not None
                else {
                    "version": 3,
                    "environment_positions": {},
                    "position": None,
                    "pending": None,
                    "receipts": [],
                    "error": None,
                }
            )
        else:
            self._state = upgrade_checkpoint(stored)
        if self._state["version"] != (4 if self._decision_config is not None else 3):
            raise ValueError("cadence 模式与已有快照不一致；请使用独立数据目录，不自动改写消费状态")
        if self._state != stored:
            self._save()
            if stored is not None:
                logger.info("cadence 消费状态已升级至版本 %s，保留历史游标和回执", self._state["version"])
        self._recover_trace()
        if self._state["pending"] is not None:
            self._pause("TransferUncertain")

    @plug(START)
    def start(self) -> None:
        if self._state["error"] is not None:
            return
        self._accepting = True
        if self._decision_config is not None:
            self._rhythm = CadenceRhythm(self._decision_config, self._timing.monotonic(), self._timing.uniform)
            self._subscription = self.ctx.subscribe(self._context_changed)
            self._worker = asyncio.create_task(self._decide(), name=f"cadence-decision-{self.instance_id}")
            return
        self._subscription = self.ctx.subscribe(self._notify, key=RECORDS, location={})
        self._environment_subscription = self.ctx.subscribe(self._notify, key=ENVIRONMENT)
        if self._control is not None:
            self._control_subscription = self.ctx.subscribe(self._notify, key=SELF_CONTROL, location=self._location)
        self._changed.set()
        self._worker = asyncio.create_task(self._forward(), name=f"cadence-{self.instance_id}")

    def _notify(self, change: StateChange) -> None:
        self._changed.set()

    def _context_changed(self, change: StateChange) -> None:
        if change.address.key == AUTONOMY_TRACE:
            return
        if change.existed and change.action == "set" and change.value == change.previous:
            return
        feedback = change.address.key in (CHECKPOINT, AGENTS, MESSAGES, RUN, WORK) or self.runtime.current is not None
        if change.address.key in (RECORDS, ENVIRONMENT):
            feedback = False
        value = change.value if change.action == "set" else change.previous
        if change.address.key == ENVIRONMENT and isinstance(value, dict) and value.get("kind") == "time":
            records = value.get("records", [])
            feedback = not records or self._passive_time(
                dict(change.address.location).get("source_id", ""), records[-1]["payload"]
            )
        elif change.address.key == RECORDS and isinstance(value, dict) and value["records"]:
            record = value["records"][-1]
            if not record["abridged"]:
                payload = self.records.get_by_id(record["record_id"]).payload
                feedback = self._passive_time(record["source_id"], payload)
        assert self._rhythm is not None
        if self._rhythm.stimulate(self._timing.monotonic(), feedback=feedback) or change.address.key == SELF_CONTROL:
            self._changed.set()

    def _passive_time(self, source_id: str, payload: object) -> bool:
        return (
            isinstance(payload, dict)
            and (self.records.presentation(source_id) == "time" or payload.get("kind") == "time")
            and payload.get("trigger") == "context"
        )

    async def _forward(self) -> None:
        try:
            while self._accepting:
                await self._changed.wait()
                self._changed.clear()
                if self._paused():
                    self._trace_pause()
                while self._accepting and not self._paused():
                    self._trace_paused = False
                    self._trace_entry = None
                    self._trace_handoff = False
                    batch = self.records.read(after=position(self._state["position"]), limit=1)
                    observations = self.records.observations() if not batch else ()
                    fresh = [
                        record
                        for record in observations
                        if self._new_environment(record.source_id, asdict(record.position))
                        and not self._passive_time(record.source_id, record.payload)
                    ]
                    if not batch and not fresh:
                        break
                    record = batch[0] if batch else fresh[0]
                    kind = "event" if batch else "environment"
                    anchor = asdict(record.position)
                    if kind == "event" and self._passive_time(record.source_id, record.payload):
                        self._save(position=anchor)
                        continue
                    message = {
                        "kind": kind,
                        "position": anchor,
                        "source_id": record.source_id,
                        "message_id": record.message_id,
                        "payload": record.payload,
                    }
                    self._begin_trace(
                        choice="forward",
                        references=[
                            {
                                "kind": "world_event" if kind == "event" else "world_environment",
                                **{key: value for key, value in anchor.items() if value is not None},
                                "source_id": record.source_id,
                                **({"message_id": record.message_id} if record.message_id else {}),
                                "abridged": False,
                            }
                        ],
                    )
                    guidance = model_guidance(record.payload, (record,))
                    self._save(pending=message)
                    self._trace("pending")
                    try:
                        self._trace_handoff = True
                        receipt = self.runtime.submit(guidance)
                    except AgentBusyError:
                        self._trace_handoff = False
                        self._trace("busy")
                        self._save(pending=None)
                        current = self.runtime.current
                        if current is None:
                            self._pause("RuntimeBusy")
                            return
                        await current.wait()
                        await asyncio.sleep(0)
                        continue
                    except Exception:  # noqa: BLE001 - 提交可能已写入 inbox，禁止自动重放。
                        self._trace("uncertain")
                        self._pause("TransferUncertain")
                        return
                    self._save(
                        position=anchor if kind == "event" else self._state["position"],
                        environment_positions={
                            **self._state["environment_positions"],
                            **({record.source_id: anchor} if kind == "environment" else {}),
                        },
                        pending=None,
                        receipts=[
                            *self._state["receipts"],
                            {
                                "message": message,
                                "guidance_id": receipt.guidance_id,
                                "sequence": receipt.sequence,
                                "run_id": receipt.run.run_id,
                            },
                        ],
                    )
                    self._trace(
                        "submitted",
                        receipt={
                            "guidance_id": receipt.guidance_id,
                            "sequence": receipt.sequence,
                            "run_id": receipt.run.run_id,
                        },
                    )
                    self._trace_entry = None
                    self._trace_handoff = False
                    await asyncio.sleep(0)
                if self._accepting and self._paused():
                    self._trace_pause()
        except asyncio.CancelledError:
            self._trace_interrupted()
            return
        except CursorError:
            if self._trace_entry is None:
                self._begin_trace()
            self._trace("failed")
            self._pause("CursorInvalid")
        except Exception:  # noqa: BLE001 - 保留 pending 与游标，状态写入失败继续向宿主报告。
            if self._trace_entry is None:
                self._begin_trace()
            self._trace("uncertain" if self._trace_handoff else "failed")
            self._pause("TransferUncertain" if self._state.get("pending") is not None else "ForwarderFailed")

    def _new_environment(self, source_id: str, anchor: dict) -> bool:
        previous = self._state["environment_positions"].get(source_id)
        if (
            previous is not None
            and previous["journal_id"] == anchor["journal_id"]
            and previous["sequence"] == anchor["sequence"]
            and previous["record_id"] != anchor["record_id"]
        ):
            raise CursorError("环境消费位置与观察身份不一致")
        return (
            previous is None
            or previous["journal_id"] != anchor["journal_id"]
            or anchor["sequence"] > previous["sequence"]
        )

    def stop_accepting(self) -> None:
        self._accepting = False
        if self._subscription is not None:
            self.ctx.unsubscribe(self._subscription)
            self._subscription = None
        if self._environment_subscription is not None:
            self.ctx.unsubscribe(self._environment_subscription)
            self._environment_subscription = None
        if self._control_subscription is not None:
            self.ctx.unsubscribe(self._control_subscription)
            self._control_subscription = None
        if (
            self._worker is not None
            and self._worker is not asyncio.current_task()
            and not self._worker.done()
            and not self._worker.cancelling()
        ):
            self._worker.cancel()

    @plug(STOP)
    async def stop(self) -> None:
        self.stop_accepting()
        if self._worker is not None:
            try:
                await asyncio.shield(self._worker)
            except asyncio.CancelledError:
                if not self._worker.cancelled():
                    raise

    @plug(CLEAN)
    async def clean(self) -> None:
        await self.stop()

    async def _decide(self) -> None:
        assert self._rhythm is not None
        try:
            while self._accepting:
                self._changed.clear()
                if self._paused():
                    self._trace_pause()
                    await self._changed.wait()
                    continue
                self._trace_paused = False
                delay = self._rhythm.deadline - self._timing.monotonic()
                if delay > 0:
                    await wait_for_change_or_timer(self._changed, self._timing.sleep(delay))
                    continue
                self._rhythm.begin(self._timing.monotonic())
                await self._evaluate()
                self._trace_entry = None
                self._trace_handoff = False
                self._rhythm.finish(self._timing.monotonic())
        except asyncio.CancelledError:
            self._trace_interrupted()
            return
        except CursorError:
            self._trace("failed")
            self._pause("CursorInvalid")
        except Exception:  # noqa: BLE001 - 不记录供应商正文或凭证，故障不会降级成引导。
            self._trace("uncertain" if self._trace_handoff else "failed")
            self._pause("TransferUncertain" if self._state.get("pending") is not None else "DecisionFailed")

    def _decision_material(self, identity: str) -> dict:
        """从本次业务视图中排除已引导的事件和环境记录，保留工作笔记。"""
        assert self._decision_view is not None
        business = cast(dict, decode_json(self._decision_view(ExecutionRequest(identity))))
        guided = position(self._state["event_position"])
        events = business["events"]["records"]
        business["environment"]["records"] = [
            item for item in business["environment"]["records"] if self._new_environment(item["source_id"], item)
        ]
        if guided is not None:
            business["events"]["records"] = [item for item in events if item["sequence"] > guided.sequence]
        return business

    async def _evaluate(self) -> None:
        assert self._decision_config is not None and self._decision_client is not None
        self._begin_trace()
        config = self._decision_config
        anchor = position(self._state["position"])
        if anchor is not None:
            self.records.read(after=anchor, limit=1)
        assert self._trace_entry is not None
        identity = self._trace_entry["id"]
        observed_at = self._timing.now()
        business = self._decision_material(identity)
        events = business["events"]["records"]
        environment = business["environment"]["records"]
        latest = max(events, key=lambda item: item["sequence"], default=None)
        observed = self._state["position"]
        if latest is not None and (anchor is None or latest["sequence"] > anchor.sequence):
            observed = _record_position(latest)

        current = self.runtime.current
        material = self._material_key(business, busy=current is not None)
        if (
            material == self._last_material
            and self._timing.monotonic() - self._last_evaluated_at < config["idle_seconds"]
        ):
            logger.debug("cadence 业务材料未变化，跳过本次模型判断")
            return

        request = decision_request(
            business,
            observed_at=observed_at,
            run_id=current.run_id if current is not None else None,
            last_guided_at=self._state["last_guided_at"],
        )
        if len(encode_json(request)) > config["max_chars"]:
            raise ValueError("cadence 决策请求超出完整字符预算")
        references, omitted = observation_material(business)
        self._trace("pending", references=references, omitted=omitted)
        with usage_scope("cadence", decision_id=identity):
            async with asyncio.timeout(config["timeout_seconds"]):
                choice = await self._decision_client.choose(request)
        if choice not in CHOICES:
            raise ValueError("决策模型返回未声明的选项")
        if self._trace_entry is not None:
            self._trace_entry["choice"] = choice
        if not self._accepting or self._paused():
            self._trace_interrupted()
            self._trace_paused = self._paused()
            return

        self._last_material = material
        self._last_evaluated_at = self._timing.monotonic()
        evaluated_at = self._timing.now()
        decision = {"id": identity, "at": evaluated_at, "choice": choice, "disposition": "observed"}
        self._save(position=observed, observation=decision)
        if choice == "observe":
            self._trace("observed")
            return
        if (choice == "attend_events" and not events and not environment) or (
            choice == "review_work" and not business["notes"]["records"]
        ):
            self._save(observation={**decision, "disposition": "no_material"})
            self._trace("no_material")
            return

        guidance = decision_guidance(business, decision_id=identity, choice=choice, observed_at=observed_at)
        event_position = self._state["event_position"]
        environment_positions = dict(self._state["environment_positions"])
        guided_events = ()
        if choice == "attend_events":
            guided_events = events
            if latest is not None:
                event_position = _record_position(latest)
            for item in environment:
                environment_positions[item["source_id"]] = _record_position(item)
        model_input = model_guidance(guidance, (self.records.get_by_id(item["record_id"]) for item in guided_events))

        pending = {**decision, "disposition": "pending"}
        self._save(
            observation=pending,
            pending={
                "decision": pending,
                "guidance": guidance,
                "position": event_position,
                "environment_positions": environment_positions,
            },
        )
        self._trace("pending")
        try:
            self._trace_handoff = True
            receipt = self.runtime.submit(model_input)
        except AgentBusyError:
            self._trace_handoff = False
            self._trace("busy")
            self._last_material = None
            self._save(pending=None, observation={**decision, "disposition": "busy"})
            return

        submitted = {**decision, "disposition": "submitted"}
        entry = {
            "decision": submitted,
            "guidance_id": receipt.guidance_id,
            "sequence": receipt.sequence,
            "run_id": receipt.run.run_id,
            "references": guidance_references(guidance),
        }
        self._save(
            pending=None,
            observation=submitted,
            event_position=event_position,
            environment_positions=environment_positions,
            last_guided_at=evaluated_at,
            receipts=[*self._state["receipts"][-63:], entry],
        )

        self._trace(
            "submitted",
            receipt={
                "guidance_id": receipt.guidance_id,
                "sequence": receipt.sequence,
                "run_id": receipt.run.run_id,
            },
        )

    def _material_key(self, business: dict, *, busy: bool) -> str:
        """忽略观察时间、运行 ID 与被动时钟刷新；保留业务内容、修订和忙闲转换。"""
        sections = {}
        for name in ("events", "environment", "notes", "actions"):
            if name not in business:
                continue
            section = business[name]
            records = []
            for item in section["records"]:
                if name in ("events", "environment") and not item["abridged"]:
                    try:
                        payload = decode_json(item["text"])
                    except ValueError:
                        payload = None
                    if self._passive_time(item["source_id"], payload):
                        continue
                records.append(item)
            sections[name] = {**section, "records": records}
        return hashlib.sha256(encode_json({"busy": busy, "business": sections}).encode()).hexdigest()
