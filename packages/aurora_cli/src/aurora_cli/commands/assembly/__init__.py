"""导出静态装配计划与已启动宿主的实际运行图。"""

import json
from typing import Any

from aurora_host.inspection import describe_graph, describe_plan

from ...declarations import CommandContext, builtin_commands


def render(context: CommandContext, document: dict[str, Any], format: str) -> None:
    if format == "json":
        print(json.dumps(document, ensure_ascii=False, indent=2), file=context.output)
        return
    if format not in ("text", "mermaid"):
        raise ValueError("装配查询 --format 仅支持 text/json/mermaid")
    instances = document["instances"]
    edges = []
    for link in document["connections"]:
        edges.append(
            (
                link["slot"]["instance"],
                link["plug"]["instance"],
                f"调用 {link['slot']['id']} → {link['plug']['id']} (priority={link['priority']})",
            )
        )
    for name, spec in instances.items():
        for dependency in spec.get("depends_on", []):
            edges.append((dependency, name, "lifecycle"))
        for role, reference in spec.get("resources", {}).items():
            references = (
                {role: reference}
                if isinstance(reference.get("instance"), str)
                else {f"{role}.{key}": value for key, value in reference.items()}
            )
            for label, value in references.items():
                edges.append((value["instance"], name, f"resource {value['export']} → {label}"))
        if "collection" in spec:
            edges.append((spec["collection"], name, "member"))
    if document["kind"] == "plan":
        for rule in document["collections"]:
            edges.append(
                (
                    rule["slot"]["instance"],
                    rule["collection"],
                    f"调用 {rule['slot']['id']} → 待展开成员 (priority={rule['priority']})",
                )
            )
    if format == "text":
        print(f"装配 {document['kind']} {document.get('assembly_file', '')}".rstrip(), file=context.output)
        for name, spec in instances.items():
            component = f"{spec['plugin']}/{spec['component']}" if "plugin" in spec else "集合成员"
            print(f"实例 {name} · {component}", file=context.output)
            for key, title in (("options", "参数"), ("states", "状态")):
                for role, value in spec.get(key, {}).items():
                    print(f"  {title} {role}  {json.dumps(value, ensure_ascii=False)}", file=context.output)
            for key, title in (("slots", "发起调用"), ("plugs", "被调用"), ("exports", "提供资源")):
                if spec.get(key):
                    print(f"  {title}  {', '.join(spec[key])}", file=context.output)
        for source, target, label in edges:
            print(f"{source} -> {target}: {label}", file=context.output)
        return

    # Mermaid 使用独立节点标识；标签中的控制字符和语法符号使用实体编码。
    def label(value):
        return "".join(char if char.isalnum() or char in " _./:-" else f"#{ord(char)};" for char in value)

    names = dict.fromkeys([*instances, *(name for source, target, _ in edges for name in (source, target))])
    nodes = {name: f"n{index}" for index, name in enumerate(names)}
    print("flowchart LR", file=context.output)
    for name, node in nodes.items():
        spec = instances.get(name, {})
        detail = f"{name} · {spec.get('plugin', '')}/{spec.get('component', '')}"
        if spec.get("states"):
            detail += " · states=" + json.dumps(spec["states"], ensure_ascii=False)
        print(f'  {node}["{label(detail)}"]', file=context.output)
    for source, target, description in edges:
        print(f'  {nodes[source]} -->|"{label(description)}"| {nodes[target]}', file=context.output)


def plan(context: CommandContext, *, format: str = "text") -> None:
    if context.plan is None or context.assembly_file is None:
        raise ValueError("装配计划需要 --assembly-file 或数据目录中的 config/host.toml")
    render(context, {**describe_plan(context.plan), "assembly_file": str(context.assembly_file.resolve())}, format)


def graph(context: CommandContext, *, format: str = "text") -> None:
    if context.host is None or context.host.lifecycle is None:
        raise ValueError("实际图需要已启动的当前宿主")
    render(context, describe_graph(context.host.graph), format)


def plugin():
    return builtin_commands(__name__, {"assembly/plan": plan, "assembly/graph": graph})
