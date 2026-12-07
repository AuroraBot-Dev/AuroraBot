"""读取已安装发行目录；查询不导入插件实现或构造运行资源。"""

import json
from importlib.metadata import distributions
from typing import Any


def installed_plugins() -> dict[str, dict[str, Any]]:
    """按 entry point 名称索引静态清单，拒绝安装身份歧义。"""
    result = {}
    for distribution in distributions():
        content = distribution.read_text("extra_metadata/plugin.meta.json")
        if content is None:
            continue
        catalog = json.loads(content)
        if catalog["schema_version"] != 2:
            raise ValueError(f"不支持的发行目录版本：{distribution.metadata['Name']}")
        for source, manifest in catalog["manifests"].items():
            for declaration in manifest.get("plugins", {}).values():
                name = declaration["entry_point"]
                if name in result:
                    raise ValueError(f"已安装发行目录包含重复插件：{name}")
                result[name] = {
                    "name": name,
                    "distribution": catalog["distribution"],
                    "source": source,
                    "manifest": manifest,
                }
    return dict(sorted(result.items()))
