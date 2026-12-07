"""静态装配描述与实际导出快照；不读取资源内容或业务状态。"""

from typing import Any

from aurora_core.components import InstanceExport

from .assembly import AssemblyPlan, RuntimeGraph
from .catalog import installed_plugins


def describe_plan(plan: AssemblyPlan) -> dict[str, Any]:
    """将文件中的绑定与已安装的组件契约关联，动态成员保留为展开规则。"""
    catalogs = installed_plugins()
    selected = {}
    for name in plan.plugins:
        if name not in catalogs:
            raise ValueError(f"未找到插件静态目录：{name}")
        selected[name] = catalogs[name]
    instances = {}
    for name, spec in plan.instances.items():
        if spec["plugin"] not in selected:
            raise ValueError(f"实例 {name} 使用未选择的插件：{spec['plugin']}")
        manifest = selected[spec["plugin"]]["manifest"]
        component = manifest.get("components", {}).get(spec["component"])
        if component is None:
            raise ValueError(f"实例 {name} 的组件不存在：{spec['component']}")
        definitions = manifest["definitions"]
        instances[name] = {
            **spec,
            "plugs": [definitions[key]["id"] for key in component.get("plugs", [])],
            "slots": [definitions[key]["id"] for key in component.get("slots", [])],
            "exports": component.get("resources", []),
            "contract": component,
        }
    return {
        "kind": "plan",
        "plugins": selected,
        "instances": instances,
        "connections": list(plan.connections),
        "collections": [{**rule, "status": "pending"} for rule in plan.collection_connections],
    }


def _exports(exports: InstanceExport) -> dict[str, Any]:
    return {
        "plugs": [str(key) for key in exports.plugs],
        "slots": [str(key) for key in exports.slots],
        "exports": list(exports.resources),
    }


def describe_graph(graph: RuntimeGraph) -> dict[str, Any]:
    """只序列化已创建实例、成功绑定与 connect/publish_members 的实际记录。"""
    dependencies = {item.instance_id: list(item.depends_on) for item in graph.components}
    instances = {
        name: {**graph.bindings.get(name, {}), **_exports(item.exports), "depends_on": dependencies.get(name, [])}
        for name, item in graph.instances.items()
    }
    for collection, members in graph.members.items():
        for name, exports in members.items():
            instances[name] = {**_exports(exports), "collection": collection}
    return {
        "kind": "graph",
        "instances": instances,
        "lifecycle": dependencies,
        "connections": [
            {
                "plug": {"instance": link.handler_instance, "id": str(link.handler)},
                "slot": {"instance": link.slot_instance, "id": str(link.slot)},
                "priority": link.priority,
            }
            for link in graph.connections
        ],
        "collections": {owner: list(members) for owner, members in graph.members.items()},
    }
