"""有界的自主行为元数据；关联只表示实际接纳后的同运行记录。"""

import logging
import math
from copy import deepcopy

from aurora_core.ctx import Context

from .action_evidence import tool_outcome
from .plugins.runtime._meta import AUTONOMY_TRACE
from .self_control_state import SELF_CONTROL

logger = logging.getLogger(__name__)
LIMIT = 64
_REFERENCE = {
    "kind",
    "source_id",
    "message_id",
    "journal_id",
    "record_id",
    "sequence",
    "abridged",
    "note_id",
    "revision",
}
_DECISION = {"id", "at", "choice", "disposition", "references", "omitted", "receipt"}


def _fields(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys() or value.keys() - set(required) - set(optional):
        raise ValueError("自主追查字段无效")


def _identity(value):
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ValueError("自主追查身份无效")


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("自主追查数值无效")


def _receipt(value):
    _fields(value, ("guidance_id", "sequence", "run_id"))
    _identity(value["guidance_id"])
    _identity(value["run_id"])
    if type(value["sequence"]) is not int or value["sequence"] < 1:
        raise ValueError("自主追查引导序号无效")


def validate_trace(value):
    """只接受公开契约中的元数据，不保存正文、理由或工具参数。"""
    _fields(value, ("entries",))
    if not isinstance(value["entries"], list) or len(value["entries"]) > LIMIT:
        raise ValueError("自主追查条目超限")
    identities = set()
    for entry in value["entries"]:
        _fields(entry, _DECISION - {"receipt"} | {"admissions", "wakes", "actions"}, ("receipt", "truncated"))
        _identity(entry["id"])
        if entry["id"] in identities:
            raise ValueError("自主追查身份重复")
        identities.add(entry["id"])
        _number(entry["at"])
        if entry["choice"] not in (None, "observe", "attend_events", "review_work", "forward"):
            raise ValueError("自主追查选择无效")
        if entry["disposition"] not in (
            "observed",
            "submitted",
            "no_material",
            "busy",
            "pending",
            "failed",
            "paused",
            "uncertain",
        ):
            raise ValueError("自主追查处置无效")
        if type(entry["omitted"]) is not int or entry["omitted"] < 0:
            raise ValueError("自主追查省略数无效")
        if "truncated" in entry and type(entry["truncated"]) is not bool:
            raise ValueError("自主追查截断标记无效")
        if "receipt" in entry:
            _receipt(entry["receipt"])
        for name in ("references", "admissions", "wakes", "actions"):
            if not isinstance(entry[name], list) or len(entry[name]) > LIMIT:
                raise ValueError("自主追查关联超限")
        for item in entry["references"]:
            _fields(item, ("kind",), _REFERENCE - {"kind"})
            if item["kind"] not in ("world_event", "world_environment", "work_note"):
                raise ValueError("自主追查引用类型无效")
            for key, part in item.items():
                if key in ("sequence", "revision"):
                    if type(part) is not int or part < 0:
                        raise ValueError("自主追查引用版本无效")
                elif key == "abridged":
                    if type(part) is not bool:
                        raise ValueError("自主追查引用截断标记无效")
                else:
                    _identity(part)
        for item in entry["admissions"]:
            _fields(item, ("guidance_id", "sequence", "run_id", "shared"))
            _receipt({key: item[key] for key in ("guidance_id", "sequence", "run_id")})
            if type(item["shared"]) is not bool:
                raise ValueError("自主追查共享标记无效")
        for item in entry["wakes"]:
            _fields(item, ("wake_id", "revision", "due_at", "status", "run_id", "call_id"), ("receipt",))
            for key in ("wake_id", "run_id", "call_id"):
                _identity(item[key])
            if type(item["revision"]) is not int or item["revision"] < 1:
                raise ValueError("自主追查计划版本无效")
            _number(item["due_at"])
            if item["status"] not in ("scheduled", "pending", "submitted", "cancelled", "expired", "uncertain"):
                raise ValueError("自主追查计划状态无效")
            if "receipt" in item:
                _receipt(item["receipt"])
        for item in entry["actions"]:
            _fields(item, ("run_id", "turn_id", "call_id", "name", "outcome"), ("memory", "note"))
            for key in ("run_id", "turn_id", "call_id", "name"):
                _identity(item[key])
            if item["outcome"] not in ("completed", "failed", "unknown", "not_executed"):
                raise ValueError("自主追查动作结果无效")
            for name, identity in (("memory", "memory_id"), ("note", "note_id")):
                if name in item:
                    _fields(item[name], (identity, "revision"))
                    _identity(item[name][identity])
                    if name == "memory":
                        _identity(item[name]["revision"])
                    elif type(item[name]["revision"]) is not int or item[name]["revision"] < 1:
                        raise ValueError("自主追查笔记版本无效")


def _entries(ctx, owner):
    try:
        value = ctx.get(AUTONOMY_TRACE, location={"instance_id": owner})
    except KeyError:
        return []
    return value["entries"]


def _save(ctx, owner, entries):
    if not entries:
        return
    value = {"entries": entries[-LIMIT:]}
    ctx.set(AUTONOMY_TRACE, value, location={"instance_id": owner})


def record_decision(ctx: Context, owner: str, entry: dict) -> None:
    """由 cadence 写入决定元数据；同身份更新并保留已有下游关联。"""
    try:
        entries = _entries(ctx, owner)
        current = next((item for item in entries if item["id"] == entry["id"]), None)
        record = {key: deepcopy(value) for key, value in entry.items() if key in _DECISION}
        references = record.get("references", [])
        record["references"] = [
            {key: value for key, value in item.items() if key in _REFERENCE} for item in references[:LIMIT]
        ]
        record.update({key: current[key] if current else [] for key in ("admissions", "wakes", "actions")})
        if len(references) > LIMIT or (current and current.get("truncated")):
            record["truncated"] = True
        if len(references) > LIMIT:
            record["omitted"] += len(references) - LIMIT
        if current == record:
            return
        if current is None:
            entries.append(record)
        else:
            entries[entries.index(current)] = record
        _save(ctx, owner, entries)
    except Exception:  # noqa: BLE001 - 可选追查失败不影响调度，不记录输入正文。
        logger.debug("自主决定追查未写入")


def _update_wakes(entries, wakes):
    """计划身份包含原始 writer；同名计划被替换后保留原关联。"""
    if not entries or not wakes:
        return False
    turns = {}
    for entry in entries:
        for action in entry["actions"]:
            if action["name"] == "wake_schedule":
                turns.setdefault((action["run_id"], action["call_id"]), set()).add(action["turn_id"])
    changed = False
    for entry in entries:
        writers = {
            (action["run_id"], action["call_id"]) for action in entry["actions"] if action["name"] == "wake_schedule"
        }
        previous = {(wake["wake_id"], wake["run_id"], wake["call_id"]): wake for wake in entry["wakes"]}
        if not writers and not previous:
            continue
        for wake in wakes:
            writer = wake["writer"]
            identity = (writer["run_id"], writer["call_id"])
            key = (wake["wake_id"], *identity)
            if len(turns.get(identity, ())) > 1 or (identity not in writers and key not in previous):
                continue
            item = {name: wake[name] for name in ("wake_id", "revision", "due_at", "status")}
            item.update({name: writer[name] for name in ("run_id", "call_id")})
            if wake.get("receipt") is not None:
                item["receipt"] = wake["receipt"]
            old = previous.get(key)
            if old == item:
                continue
            if old is None:
                entry["wakes"].append(item)
            else:
                entry["wakes"][entry["wakes"].index(old)] = item
            if len(entry["wakes"]) > LIMIT:
                entry["wakes"] = entry["wakes"][-LIMIT:]
                entry["truncated"] = True
            changed = True
    return changed


def record_wakes(ctx: Context, owner: str, wakes: list[dict]) -> None:
    """按计划真实 writer 更新元数据，不使用计划正文或模型自述。"""
    if not wakes:
        return
    try:
        entries = _entries(ctx, owner)
        if _update_wakes(entries, wakes):
            _save(ctx, owner, entries)
    except Exception:  # noqa: BLE001 - 追查缺失不改变计划状态。
        logger.debug("自主计划追查未写入")


class ActivationTrace:
    """仅在一次实际激活中监听显式绑定地址，批次开始时固定关联对象。"""

    def __init__(self, owner, request):
        self.ctx, self.owner, self.request = owner.ctx, owner.owner, request
        self.agent, self.states = owner.agent, owner.states
        self.handles = []
        self.accepted = 0
        self.active = set()
        self.turns = {}

    def start(self):
        try:
            self.ctx.registry.get(AUTONOMY_TRACE)
            for binding, callback in ((self.agent.progress, self._admit), (self.states["tool_output"], self._actions)):
                address = binding.address(self.request)
                self.handles.append(self.ctx.subscribe(callback, key=address.key, location=dict(address.location)))
        except Exception:  # noqa: BLE001 - 未启用追查时仍可运行。
            self.close()

    def close(self):
        for handle in self.handles:
            try:
                self.ctx.unsubscribe(handle)
            except Exception:  # noqa: BLE001 - 追查收尾不覆盖业务异常。
                logger.debug("自主追查订阅未解除")
        self.handles.clear()

    def _admit(self, change):
        try:
            if change.action != "set" or type(change.value) is not int:
                return
            previous = change.previous if type(change.previous) is int else 0
            batch = self.agent.batch.get(self.ctx, self.request)
            if not batch or batch[-1]["sequence"] != change.value or change.value <= previous:
                return
            incoming = [guidance for guidance in batch if previous < guidance["sequence"] <= change.value]
            self.accepted = min(2, self.accepted + len(incoming))
            entries = _entries(self.ctx, self.owner)
            self.active.intersection_update(item["id"] for item in entries)
            changed = False
            for guidance in incoming:
                for entry in entries:
                    receipts = [entry.get("receipt"), *(wake.get("receipt") for wake in entry["wakes"])]
                    if not any(
                        receipt
                        and receipt["guidance_id"] == guidance["id"]
                        and receipt["sequence"] == guidance["sequence"]
                        for receipt in receipts
                    ):
                        continue
                    self.active.add(entry["id"])
                    admission = {
                        "guidance_id": guidance["id"],
                        "sequence": guidance["sequence"],
                        "run_id": self.request.run_id,
                        "shared": self.accepted > 1,
                    }
                    if not any(
                        item["guidance_id"] == admission["guidance_id"] and item["run_id"] == admission["run_id"]
                        for item in entry["admissions"]
                    ):
                        entry["admissions"].append(admission)
                        if len(entry["admissions"]) > LIMIT:
                            entry["admissions"] = entry["admissions"][-LIMIT:]
                            entry["truncated"] = True
                        changed = True
            if self.accepted > 1:
                for entry in entries:
                    for admission in entry["admissions"]:
                        if admission["run_id"] == self.request.run_id and not admission["shared"]:
                            admission["shared"] = True
                            changed = True
            if changed:
                _save(self.ctx, self.owner, entries)
        except Exception:  # noqa: BLE001 - 不从缺失的接纳证据推断关联。
            logger.debug("自主接纳追查未写入")

    def _actions(self, change):
        try:
            if change.action != "set" or not isinstance(change.value, dict):
                return
            output = change.value
            turn = output.get("turn_id")
            if not isinstance(turn, str):
                return
            if turn not in self.turns:
                self.turns[turn] = set(self.active)
                if len(self.turns) > LIMIT:
                    del self.turns[next(iter(self.turns))]
            if not self.turns[turn]:
                return
            results = list(output.get("results", []))
            terminal = output.get("status") in ("failed", "cancelled")
            if not results and not terminal:
                return
            pending = self.states["context"].get(self.ctx, self.request).get("pending")
            if not pending or pending["run_id"] != self.request.run_id or pending["turn_id"] != turn:
                return
            entries = _entries(self.ctx, self.owner)
            targets = [entry for entry in entries if entry["id"] in self.turns[turn]]
            if not targets:
                return
            calls = {call["id"]: call for call in pending["message"].get("tool_calls", [])}
            if terminal:
                completed = {result["call_id"] for result in results}
                results.extend(
                    {"call_id": call["id"], "name": call["name"], "status": "failed", "error": {"code": "interrupted"}}
                    for call in calls.values()
                    if call["id"] not in completed
                )
            changed = False
            scheduled = False
            for result in results:
                call = calls.get(result["call_id"])
                if call is None or call["name"] != result["name"]:
                    continue
                outcome = tool_outcome(result)
                action = {
                    "run_id": self.request.run_id,
                    "turn_id": turn,
                    "call_id": result["call_id"],
                    "name": result["name"],
                    "outcome": outcome,
                }
                value = result.get("value")
                if outcome == "completed" and isinstance(value, dict):
                    if (
                        call["name"] == "memory_write"
                        and isinstance(value.get("revision"), str)
                        and value.get("memory_id")
                    ):
                        action["memory"] = {key: value[key] for key in ("memory_id", "revision")}
                    if call["name"] == "notes_write" and type(value.get("revision")) is int and value.get("note_id"):
                        action["note"] = {key: value[key] for key in ("note_id", "revision")}
                for entry in targets:
                    index = next(
                        (
                            i
                            for i, item in enumerate(entry["actions"])
                            if (item["run_id"], item["turn_id"], item["call_id"])
                            == (action["run_id"], turn, action["call_id"])
                        ),
                        None,
                    )
                    if index is None:
                        entry["actions"].append(action)
                    elif entry["actions"][index] != action:
                        entry["actions"][index] = action
                    else:
                        continue
                    if len(entry["actions"]) > LIMIT:
                        entry["actions"] = entry["actions"][-LIMIT:]
                        entry["truncated"] = True
                    changed = True
                    scheduled |= call["name"] == "wake_schedule"
            if scheduled:
                try:
                    wakes = self.ctx.get(SELF_CONTROL, location={"instance_id": self.owner})["wakes"]
                except KeyError:
                    wakes = []
                _update_wakes(entries, wakes)
            if changed:
                _save(self.ctx, self.owner, entries)
        except Exception:  # noqa: BLE001 - 工具结果仍由原执行器处理，追查不干预执行。
            logger.debug("自主行动追查未写入")
