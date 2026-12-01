"""查询已安装的插件目录，不加载插件工厂。"""

import json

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


def show_plugin(context: CommandContext, name: str, *, format: str = "text") -> None:
    if format not in ("text", "json"):
        raise ValueError("插件查询 --format 仅支持 text/json")
    plugins = installed_plugins()
    if name not in plugins:
        raise ValueError(f"未找到插件静态目录：{name}")
    item = plugins[name]
    if format == "text":
        print(f"插件 {name} · {item['distribution']['name']}\n清单 {item['source']}", file=context.output)
    print(json.dumps(item, ensure_ascii=False, indent=2), file=context.output)


def plugin():
    return builtin_commands(__name__, {"plugin/list": list_plugins, "plugin/show": show_plugin})
