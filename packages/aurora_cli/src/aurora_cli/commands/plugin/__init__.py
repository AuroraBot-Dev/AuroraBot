"""查询已安装的插件目录，不加载插件工厂。"""

import json
from collections.abc import Iterator

from aurora_host.catalog import installed_plugins

from ...declarations import CommandContext, builtin_commands


def list_plugins(context: CommandContext, *, format: str = "text") -> None:
    plugins = installed_plugins()
    if format == "json":
        print(json.dumps(list(plugins.values()), ensure_ascii=False, indent=2), file=context.output)
    elif format == "text":
        for name, item in plugins.items():
            package = item["distribution"]
            print(f"{name}\t{package['name']} {package['version']}", file=context.output)
    else:
        raise ValueError("插件查询 --format 仅支持 text/json")


def _describe(item: dict) -> Iterator[str]:
    """按组件列出调用方向与资源职责，未直接导出的定义单独展示。"""
    manifest = item["manifest"]
    (plugin,) = manifest["plugins"].values()
    package = item["distribution"]
    definitions = manifest["definitions"]
    yield f"{item['name']} · {plugin.get('title', package['name'])}  ({package['name']} {package['version']})"
    if plugin.get("summary"):
        yield plugin["summary"]
    yield f"清单  {item['source']}"
    yield f"工厂  {plugin['factory']}"
    if plugin.get("requires"):
        yield f"需启用  {', '.join(plugin['requires'])}"

    def reference(target: dict) -> str:
        if "local" in target:
            return definitions[target["local"]]["id"]
        return target["id"]

    def definition(symbol: str, entry: dict, *, show_kind: bool = False) -> Iterator[str]:
        identity = entry.get("id") or entry.get("id_root")
        kind = f" [{entry['kind']}]" if show_kind else ""
        yield f"    {symbol}{kind}  {identity}  {entry.get('summary', '')}".rstrip()
        if entry.get("description"):
            yield f"      {entry['description']}"
        interface = entry.get("interface")
        if isinstance(interface, dict) and "definition" in interface:
            yield f"      所属定义  {reference(interface['definition'])}"
        if entry.get("register_to"):
            yield f"      登记到  {reference(entry['register_to'])}"
        if entry.get("contract"):
            yield f"      契约  {entry['contract']}"

    ports = set()
    for name, component in manifest.get("components", {}).items():
        yield ""
        yield f"组件 {name}  {component.get('summary', '')}".rstrip()
        if component.get("options"):
            yield f"  参数契约  {component['options']}"
        for kind, title in (("slots", "发起调用（槽）"), ("plugs", "被调用（插头）")):
            if component.get(kind):
                yield f"  {title}"
                for symbol in component[kind]:
                    ports.add(symbol)
                    yield from definition(symbol, definitions[symbol])
        for kind, title in (
            ("resources", "提供资源"),
            ("inputs", "借用资源"),
            ("optional_inputs", "可选借用"),
            ("resource_maps", "具名资源映射"),
            ("states", "状态绑定"),
            ("optional_states", "可选状态"),
        ):
            if component.get(kind):
                yield f"  {title}"
                descriptions = component.get("role_descriptions", {}).get(kind, {})
                for role in component[kind]:
                    yield f"    {role}  {descriptions.get(role, '')}".rstrip()

    remaining = {symbol: entry for symbol, entry in definitions.items() if symbol not in ports}
    for title, entries in (
        ("其他公开定义" if ports else "公开定义", remaining),
        ("动态定义范围", manifest.get("dynamic")),
    ):
        if entries:
            yield ""
            yield title
            for symbol, entry in entries.items():
                yield from definition(symbol, entry, show_kind=True)


def show_plugin(context: CommandContext, name: str, *, format: str = "text") -> None:
    if format not in ("text", "json"):
        raise ValueError("插件查询 --format 仅支持 text/json")
    plugins = installed_plugins()
    if name not in plugins:
        raise ValueError(f"未找到插件静态目录：{name}")
    item = plugins[name]
    if format == "json":
        print(json.dumps(item, ensure_ascii=False, indent=2), file=context.output)
    else:
        print("\n".join(_describe(item)), file=context.output)


def plugin():
    return builtin_commands(__name__, {"plugin/list": list_plugins, "plugin/show": show_plugin})
