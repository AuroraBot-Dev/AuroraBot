"""仅在当前工作区查询已安装清单与显式选定的装配。"""

import asyncio
import hashlib
import json
import os
import sys
import tomllib
from pathlib import Path
from uuid import uuid4

import tomlkit
from aurora_config.templates import checked_path
from aurora_control import ExecutionPlug, ExecutionRequest, ExecutionSlot, Serial
from aurora_control import plugin as control_plugin
from aurora_core import Id, plug
from aurora_core._meta import CTX_CALL
from aurora_core.bootstrap import bootstrap
from aurora_core.ctx import Context
from aurora_core.discovery import register_plugins
from aurora_core.hooks import HookConnections
from aurora_core.lifecycle import CLEAN, CONFIG, PREPARE, START, STOP
from aurora_core.registry import RegistryEntry
from aurora_host.assembly import AssemblyPlan
from aurora_host.catalog import installed_plugins
from aurora_host.inspection import describe_plan
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import AoT, Comment, Whitespace

ROOT = Path(__file__).resolve().parents[3]
PRESETS = "packages/aurora_bot/src/aurora_bot/presets"
PHASES = tuple(str(phase) for phase in (CONFIG, PREPARE, START, STOP, CLEAN))


def _endpoint(value):
    ref = tomlkit.inline_table()
    ref.update({"instance": value["instance"], "id": value["id"]})
    return ref


def _calls(document, change):
    """保留既有连接的位置，用优先级表达顺序，同优先级按文件顺序分配。"""
    if "connections" not in document:
        document["connections"] = tomlkit.aot()
    rows = document["connections"]
    slot = {"instance": change["name"], "id": change["role"]}
    positions = [i for i, row in enumerate(rows) if row["slot"] == slot]
    targets = change["value"]
    if not isinstance(targets, list):
        raise TypeError("插槽连接需要列表")
    seen = set()
    for call in targets:
        plug = call["plug"]
        key = (plug["instance"], plug["id"] if slot["id"] in PHASES else None)
        if key in seen or type(call["priority"]) is not int:
            raise ValueError("插头重复或优先级不是整数")
        seen.add(key)

    # 优先移除已断开的插头，改接时复用原表，保留该行的注释和格式。
    removed = [i for i in positions if all(rows[i]["plug"] != t["plug"] for t in targets)]
    for i in reversed(removed[: max(0, len(positions) - len(targets))]):
        if isinstance(rows, AoT):
            previous = rows[i - 1] if i else document
            for key, item in rows[i].value.body:
                if key is None and isinstance(item, (Comment, Whitespace)):
                    previous.add(item)
        del rows[i]
    positions = [i for i, row in enumerate(rows) if row["slot"] == slot]
    while len(positions) < len(targets):
        # 段末的下一节注释归属于最后一张表，在它前面插入。
        index = positions[-1] if positions else max(0, len(rows) - 1)
        row = tomlkit.table() if isinstance(rows, AoT) else tomlkit.inline_table()
        row["slot"] = _endpoint(slot)
        row["plug"] = _endpoint(targets[len(positions)]["plug"])
        row["priority"] = 0
        if isinstance(rows, AoT):
            row.add(tomlkit.nl())
        rows.insert(index, row)
        positions.append(index + 1 if positions else index)

    # 同一端点只修改 priority。相同优先级的插头必须保持草稿中的先后顺序。
    pending = targets.copy()
    assigned = {}
    for i in positions:
        match = next((call for call in pending if call["plug"] == rows[i]["plug"]), None)
        if match is not None:
            assigned[i] = match
            pending.remove(match)
    assigned.update(zip((i for i in positions if i not in assigned), pending, strict=True))
    positions.sort(key=lambda i: assigned[i]["priority"])
    for index, call in zip(positions, sorted(targets, key=lambda t: t["priority"]), strict=True):
        row = rows[index]
        if row["plug"] != call["plug"]:
            row["plug"].update(_endpoint(call["plug"]))
        if row.get("priority", 0) != call["priority"]:
            row["priority"] = call["priority"]


def preview(source: str, changes: list[dict]) -> tuple[str, dict]:
    """只修改草稿涉及的实例和连接，保留具名地址和未编辑的声明。"""
    document = tomlkit.parse(source)
    instances = document["instances"]
    for change in changes:
        name, kind = change["name"], change["kind"]
        if kind == "add":
            if name in instances:
                raise ValueError(f"实例已存在：{name}")
            instances[name] = {"plugin": change["plugin"], "component": change["component"]}
            continue
        if kind == "calls":
            _calls(document, change)
            continue
        spec = instances[name]
        role, value = change["role"], change["value"]
        if kind == "option" and isinstance(value, (str, int, float)):
            spec.setdefault("options", {})[role] = value
        elif kind == "bind":
            if value is None:
                del spec["resources"][role]
            else:
                ref = tomlkit.inline_table()
                ref.update({"instance": value["instance"], "export": value["export"]})
                spec.setdefault("resources", {})[role] = ref
        else:
            raise ValueError(f"不支持的改动：{kind}")
    result = document.as_string()
    plan = describe_plan(AssemblyPlan.parse(tomllib.loads(result)))
    for change in changes:
        if change["kind"] != "calls":
            continue
        owner = plan["instances"][change["name"]]
        if change["role"] not in PHASES and change["role"] not in owner["slots"]:
            raise ValueError("实例未声明该插槽")
        for call in change["value"]:
            plug = call["plug"]
            if plug["id"] not in plan["instances"][plug["instance"]]["plugs"]:
                raise ValueError("实例未声明该插头")
    return result, plan


class SimulatedFailure(Exception):
    """用户指定的直接子调用故障。"""


async def rehearse(plan: dict, owner: str, fail: str | None) -> list[dict]:
    """只运行选中的 Serial。所有直接子插头都使用本地替身，观察实际 ctx 终态。"""
    spec = plan["instances"][owner]
    if (spec["plugin"], spec["component"]) != ("aurora_control", "serial"):
        raise ValueError("请选择串行实例")
    registry = bootstrap()
    register_plugins(registry, (control_plugin(),))
    ctx = Context(registry)
    hooks = HookConnections(registry)
    children = ExecutionSlot(Serial.definition_id, hooks, instance_id=owner)
    frames = []

    def observe(change):
        if change.action == "delete":
            frames.append({**dict(change.address.location), **change.previous})

    def substitute(name, identity):
        @plug(identity)
        def step():
            if name == fail:
                raise SimulatedFailure(name)

        return step

    try:
        ctx.subscribe(observe, key=CTX_CALL)
        for wire in plan["connections"]:
            if wire["slot"] != {"instance": owner, "id": str(Serial.children_id)}:
                continue
            name, port = wire["plug"]["instance"], wire["plug"]["id"]
            if port not in plan["instances"][name]["plugs"]:
                raise ValueError(f"{name} 未声明插头 {port}")
            identity = Id(port)
            target = substitute(name, identity)
            try:
                entry = registry.get(identity)
            except KeyError:
                entry = RegistryEntry(identity, "hook_handler", target, "editor")
                registry.register(entry)
            definition = entry.interface if isinstance(entry.interface, Id) else identity
            child = ExecutionPlug.from_function(definition, target, ctx=ctx, instance_id=name)
            children.connect(child, priority=wire["priority"])
        if fail is not None and not any(link.plug.instance_id == fail for link in children.links()):
            raise ValueError("故障目标未接入当前序列")
        try:
            await Serial(ctx, children).plug(ExecutionRequest(f"editor-{uuid4().hex}"))
        except SimulatedFailure:
            pass
        return frames
    finally:
        hooks.close()
        ctx.close()


def query(selection: str, request: dict | None = None) -> dict:
    files = {
        "default": f"{PRESETS}/default.toml",
        "simple": f"{PRESETS}/simple.toml",
        "onboarding": "examples/onboarding/plugin.config.tomls/assembly.toml",
    }
    if custom := os.getenv("AURORA_EDITOR_ASSEMBLY"):
        files["custom"] = custom

    snapshot = {
        "root": str(ROOT),
        "python": sys.executable,
        "lifecycle": list(PHASES),
        "files": files,
        "plugins": {},
    }
    try:
        snapshot["plugins"] = installed_plugins()
    except (OSError, KeyError, ValueError, TypeError) as error:
        snapshot["error"] = f"{sys.executable}\n{error}"
        return snapshot
    if selection == "catalog":
        return snapshot
    if not (source := files.get(selection)):
        snapshot["error"] = "未指定该装配文件"
        return snapshot
    try:
        path = checked_path(ROOT / source)
        if not path.is_relative_to(ROOT) or path.suffix != ".toml" or not path.is_file():
            raise ValueError("只允许工作区内已有的 TOML 装配文件")
        content = path.read_bytes()
        revision = hashlib.sha256(content).hexdigest()
        text = content.decode("utf-8-sig")
        if request is not None:
            if request["revision"] != revision:
                raise ValueError("装配文件已变更，请先核对草稿并刷新工作区")
            result, plan = preview(text, request["changes"])
            if "rehearsal" in request:
                options = request["rehearsal"]
                return {"frames": asyncio.run(rehearse(plan, options["owner"], options.get("fail")))}
            return {"toml": result}
        # 保留解析器提供的行列信息，装配校验与具名地址展开交给宿主。
        data = tomllib.loads(text)
        plan = describe_plan(AssemblyPlan.parse(data))
        json.dumps(plan["instances"], default=str, allow_nan=False)
        snapshot["plan"] = {**plan, "plugins": list(plan["plugins"])}
        snapshot["revision"] = revision
    except (OSError, KeyError, ValueError, TypeError, RecursionError, TOMLKitError) as error:
        snapshot["error"] = f"{source}\n{error}"
    return snapshot


if __name__ == "__main__":
    request = json.load(sys.stdin) if "--preview" in sys.argv else None
    print(json.dumps(query(sys.argv[1], request), ensure_ascii=False, default=str, allow_nan=False))
