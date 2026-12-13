"""按指定预设初始化 Bot 装配和缺失模板，不启动运行资源。"""

import argparse
import difflib
import sys
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import TextIO

from aurora_config import copy_missing, read_toml
from aurora_config.files import configuration_files
from aurora_config.templates import checked_path
from aurora_core.bootstrap import bootstrap
from aurora_core.discovery import load_plugins, register_plugins
from aurora_core.lifecycle import install_lifecycle_slots
from aurora_host import AssemblyPlan
from aurora_host.configuration import read_host_config

PRESETS = ("default", "simple")


def _matches(path: Path, plan: AssemblyPlan) -> bool:
    """按展开后的装配比较，未能解析为计划的旧声明仍可与候选做差异对照。"""
    document = read_toml(path)
    try:
        return AssemblyPlan.parse(document) == plan
    except ValueError:
        return False


def initialize(root: Path, *, preset: str = "default", output: TextIO = sys.stdout) -> int:
    """仅补缺失文件，已有装配不同时输出差异并另存候选。"""
    if preset not in PRESETS:
        raise ValueError(f"未知产品预设：{preset}")
    directory = checked_path(root.absolute() / "config")
    host = checked_path(directory / "host.toml")
    filename = read_host_config(root)["assembly_file"] if host.exists() else "assembly.toml"
    target = checked_path(directory / filename)
    content = files("aurora_bot").joinpath(f"presets/{preset}.toml").read_bytes()
    plan = AssemblyPlan.parse(tomllib.loads(content.decode("utf-8")))
    registry = bootstrap()
    install_lifecycle_slots(registry)
    register_plugins(registry, load_plugins(enabled=plan.plugins))
    sources = configuration_files(registry, directory, plan.instance_addresses)
    result = 0
    if target.exists() and not _matches(target, plan):
        alternative = checked_path(directory / f"assembly.{preset}.toml")
        output.writelines(
            difflib.unified_diff(
                target.read_text(encoding="utf-8").splitlines(True),
                content.decode("utf-8").splitlines(True),
                fromfile=filename,
                tofile=alternative.name,
            )
        )
        copy_missing(alternative, content)
        if not _matches(alternative, plan):
            raise FileExistsError(f"{alternative.name} 已存在且内容不同，请另行处理候选")
        print(f"保留已有装配，审阅后显式选择候选：{alternative}", file=output)
        result = 2
    else:
        copy_missing(target, content)
    copy_missing(host, b'assembly_file = "assembly.toml"\n')
    for source in sources:
        source.spec.template.initialize(source.path)
    print(f"已补齐 {preset} 预设缺失的模板，请填写模型配置后启动宿主。", file=output)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--preset", choices=PRESETS, default="default")
    args = parser.parse_args()
    try:
        return initialize(args.data_dir, preset=args.preset)
    except (ValueError, FileExistsError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
