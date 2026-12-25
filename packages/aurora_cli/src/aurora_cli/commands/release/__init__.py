"""从固定 Git 快照验证发布准入，只读检查 GitHub 发布状态。"""

import fnmatch
import json
import posixpath
import re
import subprocess
import tomllib
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from ...declarations import CommandContext, builtin_commands
from ...utils.markdown import MARKDOWN_LINK

_NUMBER = r"(?:0|[1-9][0-9]*)"
_TAG = re.compile(rf"v({_NUMBER}\.{_NUMBER}\.{_NUMBER})(?:-(alpha|beta|rc)\.{_NUMBER})?")
_SHA = re.compile(r"[0-9a-f]{40}")
_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")


def _tag(value: str) -> re.Match[str]:
    match = _TAG.fullmatch(value)
    if match is None:
        raise ValueError("标签格式必须为 vX.Y.Z 或 vX.Y.Z-alpha/beta/rc.N")
    return match


def _identity(sha: str, repository: str) -> None:
    if not _SHA.fullmatch(sha):
        raise ValueError("必须提供完整的小写提交 SHA")
    if not _REPOSITORY.fullmatch(repository):
        raise ValueError("仓库必须使用 owner/name 格式")


def _run(root: Path, arguments: list[str]) -> str:
    result = subprocess.run(arguments, cwd=root, capture_output=True, text=True, encoding="utf-8", check=True)
    return result.stdout


def _notes(notes: str, path: str, sha: str, repository: str, server_url: str, files: set[str]) -> str:
    notes = re.sub(r"(?m)^[ \t]*\*\*待发布\*\*[ \t]*\r?$\n?", "", notes)
    if not notes.strip() or re.search(r"待发布|待补|待填写|待完善|\b(?:TODO|TBD|FIXME)\b", notes, re.IGNORECASE):
        raise ValueError("发布说明为空或仍包含待补内容")
    server = urlsplit(server_url)
    if server.scheme != "https" or not server.netloc or server.username is not None or server.query or server.fragment:
        raise ValueError("GitHub 地址必须为不含凭证、查询或片段的 HTTPS 地址")
    base = f"{server_url.rstrip('/')}/{repository}/blob/{sha}/"

    def link(match: re.Match[str]) -> str:
        if match["code"]:
            return match[0]
        target = match["target"] or match["reference_target"]
        parsed = urlsplit(target)
        if parsed.scheme or target.startswith("//"):
            return match[0]
        local = unquote(parsed.path)
        if not local:
            local = path
        elif local.startswith("/"):
            local = posixpath.normpath(local.lstrip("/"))
        else:
            local = posixpath.normpath(posixpath.join(posixpath.dirname(path), local))
        if local == ".." or local.startswith("../") or "\\" in local:
            raise ValueError("发布说明链接超出仓库根目录")
        if local not in files and not any(name.startswith(local.rstrip("/") + "/") for name in files):
            raise ValueError(f"发布说明链接目标不存在：{local}")
        suffix = ("?" + parsed.query if parsed.query else "") + ("#" + parsed.fragment if parsed.fragment else "")
        prefix = match["prefix"] or match["reference"]
        ending = match["suffix"] if match["prefix"] else match["reference_suffix"]
        return prefix + base + quote(local, safe="/") + suffix + ending

    return MARKDOWN_LINK.sub(link, notes)


def validate(
    context: CommandContext,
    *,
    tag: str,
    ref: str,
    sha: str,
    repository: str,
    notes_file: str,
    github_output: str | None = None,
    server_url: str = "https://github.com",
) -> int:
    """以显式分支提交为归属边界，验证标签快照并输出完整发布说明。"""
    match = _tag(tag)
    _identity(sha, repository)
    branch = "dev" if match[2] else "main"
    if ref != f"refs/heads/{branch}":
        raise ValueError(f"{tag} 必须从 {branch} 分支手动运行 Release")

    def git(*arguments: str) -> str:
        return _run(context.root, ["git", *arguments])

    tag_sha = git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}").strip()
    _identity(tag_sha, repository)
    git("merge-base", "--is-ancestor", tag_sha, sha)

    def read(path: str) -> str:
        return git("show", f"{tag_sha}:{path}")

    root = tomllib.loads(read("pyproject.toml"))
    workspace = root["tool"]["uv"]["workspace"]
    files = set(git("ls-tree", "-r", "--name-only", "-z", tag_sha).rstrip("\0").split("\0"))
    paths = {"pyproject.toml"}
    for member in workspace["members"]:
        matches = {
            path
            for path in files
            if path.endswith("/pyproject.toml")
            and fnmatch.fnmatchcase(posixpath.dirname(path), member)
            and not any(
                fnmatch.fnmatchcase(posixpath.dirname(path), excluded) for excluded in workspace.get("exclude", [])
            )
        }
        if not matches:
            raise ValueError(f"工作区成员未找到项目：{member}")
        paths.update(matches)
    for path in sorted(paths):
        if tomllib.loads(read(path))["project"]["version"] != match[1]:
            raise ValueError(f"{path} 版本与标签不一致")
    notes_path = f"CHANGELOG/releases/{tag}.md"
    notes = _notes(read(notes_path), notes_path, tag_sha, repository, server_url, files)
    destination = Path(notes_file)
    if not destination.is_absolute():
        destination = context.root / destination
    destination.write_text(notes, encoding="utf-8", newline="\n")
    result = f"sha={tag_sha}\nprerelease={str(match[2] is not None).lower()}\n"
    if github_output is not None:
        destination = Path(github_output)
        if not destination.is_absolute():
            destination = context.root / destination
        with destination.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(result)
    print(result, file=context.output, end="")
    return 0


def preflight(context: CommandContext, *, tag: str, sha: str, repository: str) -> int:
    """只读拒绝已有 Release（含草稿）及远端标签指向变化。"""
    _tag(tag)
    _identity(sha, repository)

    def api(endpoint: str, *options: str):
        return json.loads(_run(context.root, ["gh", "api", "--method", "GET", *options, endpoint]))

    pages = api(f"repos/{repository}/releases?per_page=100", "--paginate", "--slurp")
    if any(release["tag_name"] == tag for page in pages for release in page):
        raise ValueError("该标签已有 Release（含草稿），拒绝覆盖")
    obj = api(f"repos/{repository}/git/ref/tags/{quote(tag, safe='')}")["object"]
    seen = set()
    while obj["type"] == "tag":
        identity = obj["sha"]
        _identity(identity, repository)
        if identity in seen:
            raise ValueError("远端注解标签存在循环引用")
        seen.add(identity)
        obj = api(f"repos/{repository}/git/tags/{identity}")["object"]
    if obj["type"] != "commit" or obj["sha"] != sha:
        raise ValueError("远端标签不再指向已验证的提交")
    return 0


def plugin():
    return builtin_commands(__name__, {"release/validate": validate, "release/preflight": preflight})
