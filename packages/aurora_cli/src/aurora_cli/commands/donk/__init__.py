"""统一管理 AuroraBot 的 Python 发行包、前端应用和共享客户端版本。"""

import json
import re
import shutil
import subprocess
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


def _pnpm_manifests(root: Path) -> set[Path]:
    """只读查询 pnpm 的实际成员清单路径。"""
    executable = shutil.which("pnpm")
    if executable is None:
        raise FileNotFoundError("找不到工具：pnpm")
    result = subprocess.check_output(
        [executable, "-r", "list", "--depth", "-1", "--json", "--no-lockfile"],
        cwd=root,
        timeout=30,
    )
    members = json.loads(result)
    if not isinstance(members, list) or not members:
        raise ValueError("pnpm 未返回有效的工作区成员列表")
    paths = set()
    for member in members:
        if not isinstance(member, dict) or not isinstance(member.get("path"), str):
            raise TypeError("pnpm 工作区成员缺少有效路径")
        directory = Path(member["path"])
        if not directory.is_absolute():
            raise ValueError("pnpm 工作区成员路径必须为绝对路径")
        path = (directory / "package.json").resolve()
        if path in paths:
            raise ValueError(f"pnpm 工作区成员重复：{path}")
        paths.add(path)
    return paths


def _frontend(root: Path) -> dict[Path, dict]:
    """核对 pnpm 成员，同时检查应用和共享包是否遗漏工作区声明。"""
    existing = {
        path.resolve()
        for pattern in ("package.json", "apps/*/package.json", "packages/*/package.json")
        for path in root.glob(pattern)
    }
    workspace = root / "pnpm-workspace.yaml"
    if not existing and not workspace.exists():
        return {}
    manifest = (root / "package.json").resolve()
    if not manifest.is_file() or not workspace.is_file():
        raise ValueError("JS 工作区需要根 package.json 和 pnpm-workspace.yaml")
    members = _pnpm_manifests(root)
    packages = {}
    names = set()
    for path in sorted(existing | members):
        if not path.is_relative_to(root):
            raise ValueError(f"前端工作区成员必须位于根目录内：{path}")
        data = json.loads(path.read_bytes())
        name = data.get("name")
        if path == manifest and name != "aurorabot-workspace":
            raise ValueError(f"前端根项目名称应为 aurorabot-workspace：{path}")
        if path not in members:
            if _managed(name or ""):
                raise ValueError(f"pnpm 工作区遗漏受管清单：{path}")
            continue
        if not isinstance(name, str) or not name or name in names:
            raise ValueError(f"前端工作区成员名称缺失或重复：{path}")
        names.add(name)
        packages[path] = data
    return packages


def _managed(name: str) -> bool:
    return name == "aurorabot-workspace" or name.startswith("@aurorabot/")


def _frontend_dependencies(packages: dict[Path, dict]) -> None:
    names = {package["name"] for package in packages.values()}
    for path, package in packages.items():
        for group in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            for name, constraint in package.get(group, {}).items():
                if name in names:
                    if constraint != "workspace:*":
                        raise ValueError(f"{path} 的 {group}.{name} 必须使用 workspace:*")
                elif isinstance(constraint, str) and constraint.startswith("workspace:"):
                    raise ValueError(f"{path} 的 {group}.{name} 引用了不存在的工作区成员")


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
    managed = {path: package for path, package in frontend.items() if _managed(package["name"])}
    packages = [*projects, *managed.values()]
    if action == "show":
        for package in packages:
            print(f"{package['name']}: {package['version']}", file=output)
        return 0
    _frontend_dependencies(frontend)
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

    originals = {path: path.read_bytes() for path in [*documents, *managed, *catalogs]}
    previous_lock = lock.read_bytes() if lock.exists() else None
    try:
        for path, document in documents.items():
            document["project"]["version"] = updated
            path.write_text(tomlkit.dumps(document), encoding="utf-8", newline="")
        for path, package in managed.items():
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
