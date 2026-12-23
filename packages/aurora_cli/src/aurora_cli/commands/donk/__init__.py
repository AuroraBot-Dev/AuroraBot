"""统一管理 AuroraBot 的 Python 发行包、前端应用和共享客户端版本。"""

import json
import re
import tomllib
from functools import partial
from pathlib import Path
from typing import Any, TextIO

import tomlkit

from ...declarations import CommandContext, builtin_commands
from ...utils.process import run_process


def _projects(root: Path) -> list[Path]:
    root = root.resolve()
    path = (root / "pyproject.toml").resolve()
    if not path.is_relative_to(root):
        raise ValueError("项目文件必须位于根目录内")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if data.get("project", {}).get("name") != "aurorabot-ai":
        raise ValueError("donk 需要 aurorabot-ai 工作区根目录，请指定 --root")
    workspace = data.get("tool", {}).get("uv", {}).get("workspace", {})
    paths = {path}
    excluded = {item.resolve() for pattern in workspace.get("exclude", []) for item in root.glob(pattern)}
    for pattern in workspace.get("members", []):
        members = list(root.glob(pattern))
        if not members:
            raise ValueError(f"工作区成员不存在：{pattern}")
        for member in members:
            member = member.resolve()
            if not member.is_relative_to(root):
                raise ValueError("工作区成员必须位于根目录内")
            if member not in excluded:
                project = (member / "pyproject.toml").resolve()
                if not project.is_relative_to(root):
                    raise ValueError("项目文件必须位于根目录内")
                paths.add(project)
    return sorted(paths)


def _frontend(root: Path) -> dict[Path, dict]:
    packages = {}
    for pattern in ("package.json", "apps/*/package.json", "packages/*/package.json"):
        for path in sorted(root.glob(pattern)):
            if not path.resolve().is_relative_to(root):
                raise ValueError(f"前端项目文件必须位于根目录内：{path}")
            data = json.loads(path.read_bytes())
            name = data.get("name", "")
            if name == "aurorabot-workspace" or name.startswith("@aurorabot/"):
                packages[path] = data
    return packages


def _version(value: str) -> str:
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        raise ValueError(f"版本必须使用 X.Y.Z 格式：{value}")
    return value


def _target(action: str, current: str, target: str | None) -> str:
    if action == "verify":
        return current
    if action == "bump":
        updated = _version(target or "")
        if tuple(map(int, updated.split("."))) < tuple(map(int, current.split("."))):
            raise ValueError("目标版本不能低于当前版本")
        return updated
    if action not in ("major", "minor", "patch"):
        raise ValueError(f"未知版本动作：{action}")
    parts = [int(part) for part in current.split(".")]
    index = ("major", "minor", "patch").index(action)
    parts[index] += 1
    parts[index + 1 :] = [0] * (2 - index)
    return ".".join(map(str, parts))


def _bounds(version: str) -> str:
    major, minor, _ = version.split(".")
    return f">={version},<{major}.{int(minor) + 1}.0"


def _dependencies(document: Any, names: set[str], current: str, updated: str, *, check: bool) -> None:
    """运行依赖限定在本次版本系列，构建工具与发布版本精确匹配。"""
    project = document["project"]
    groups = [
        project.get("dependencies", []),
        *project.get("optional-dependencies", {}).values(),
        document.get("build-system", {}).get("requires", []),
        *document.get("dependency-groups", {}).values(),
    ]
    for dependencies in groups:
        for position, dependency in enumerate(dependencies):
            if not isinstance(dependency, str):
                continue
            match = re.match(r"([\w.-]+)(?:\[[^]]+\])?", dependency)
            if not match or match[1] not in names:
                continue
            constraint, separator, marker = dependency[match.end() :].partition(";")
            pinned = match[1] == "aurora-meta-build"
            expected = f"=={current}" if pinned else _bounds(current)
            allowed = {expected}
            if not check and not pinned:
                allowed.add(f">={current}")
            if constraint.strip() not in allowed:
                raise ValueError(f"内部依赖 {dependency} 应使用 {expected}")
            if not check:
                spec = f"=={updated}" if pinned else _bounds(updated)
                dependencies[position] = match[0] + spec + separator + marker


def _run(command: list[str], root: Path, output: TextIO) -> None:
    code = run_process(command, root=root, output=output)
    if code:
        raise RuntimeError(f"{' '.join(command)} 失败，退出码：{code}")


def execute(action: str, root: Path, output: TextIO, *, target: str | None = None) -> int:
    root = root.resolve()
    documents: dict[Path, Any] = {path: tomlkit.parse(path.read_text(encoding="utf-8")) for path in _projects(root)}
    frontend = _frontend(root)
    projects = [doc["project"] for doc in documents.values()]
    packages = [*projects, *frontend.values()]
    if action == "show":
        for package in packages:
            print(f"{package['name']}: {package['version']}", file=output)
        return 0
    versions = {str(package["version"]) for package in packages}
    if len(versions) != 1:
        raise ValueError("工作区版本不一致，请使用 donk show 核对")
    current = _version(versions.pop())
    updated = _target(action, current, target)
    names = {project["name"] for project in projects}
    catalogs = []
    for path, document in documents.items():
        _dependencies(document, names, current, updated, check=action == "verify")
        if "aurora-meta-build" in document.get("tool", {}):
            catalogs.append(path.with_name("plugin.meta.json"))
    if catalogs:
        from aurora_meta_build import generate, outputs

        for path in catalogs:
            if path.is_symlink():
                raise ValueError(f"插件目录不能为符号链接：{path}")
            generate(path.parent, check=True)
    lock = root / "uv.lock"
    if lock.is_symlink():
        raise ValueError("uv.lock 不能为符号链接")
    if action == "verify":
        _run(["uv", "lock", "--check"], root, output)
        print(f"工作区版本一致：{current}", file=output)
        return 0

    originals = {path: path.read_bytes() for path in [*documents, *frontend, *catalogs]}
    previous_lock = lock.read_bytes() if lock.exists() else None
    try:
        for path, document in documents.items():
            document["project"]["version"] = updated
            path.write_text(tomlkit.dumps(document), encoding="utf-8", newline="")
        for path, package in frontend.items():
            package["version"] = updated
            path.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        if catalogs:
            for path in catalogs:
                path.write_text(outputs(path.parent)[path], encoding="utf-8", newline="\n")
            _run(["pnpm", "exec", "prettier", "--write", *(str(p.relative_to(root)) for p in catalogs)], root, output)
        _run(["uv", "lock"], root, output)
    except BaseException:
        for path, content in originals.items():
            path.write_bytes(content)
        if previous_lock is None:
            lock.unlink(missing_ok=True)
        else:
            lock.write_bytes(previous_lock)
        raise
    print(f"工作区版本已更新为：{updated}", file=output)
    return 0


def dispatch(action: str, context: CommandContext, *, target: str | None = None) -> int:
    return execute(action, context.root, context.output, target=target)


def plugin():
    return builtin_commands(
        __name__,
        {
            "donk/show": partial(dispatch, "show"),
            "donk/verify": partial(dispatch, "verify"),
            "donk/bump": partial(dispatch, "bump"),
            "donk/major": partial(dispatch, "major"),
            "donk/minor": partial(dispatch, "minor"),
            "donk/patch": partial(dispatch, "patch"),
        },
    )
