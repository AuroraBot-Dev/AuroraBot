"""按显式 Git 差异选择 CI 范围，只检查改动文档的轻量格式与本地链接。"""

import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

from ...declarations import CommandContext, builtin_commands
from ...utils.markdown import MARKDOWN_LINK

_DOC_NAMES = {"README", "AGENTS", "CHANGELOG", "LICENSE", "NOTICE", "COPYING", "AUTHORS"}
_TEXT_SUFFIXES = {
    ".md",
    ".mdx",
    ".rst",
    ".txt",
    ".json",
    ".ts",
    ".mts",
    ".js",
    ".mjs",
    ".vue",
    ".css",
    ".scss",
    ".html",
    ".yml",
    ".yaml",
}
_FRONTEND_SUFFIXES = {
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".vue",
    ".json",
    ".html",
    ".css",
    ".scss",
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".ico",
    ".woff",
    ".woff2",
}


def _git(root: Path, *arguments: str) -> bytes:
    return subprocess.check_output(
        ["git", "-c", "diff.relative=false", *arguments], cwd=root, stderr=subprocess.DEVNULL
    )


def _resolve(root: Path, ref: str) -> str:
    if not ref or ref.startswith("-") or not ref.strip("0"):
        raise ValueError("需要有效的本地提交或 ref")
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", ref):
        return ref
    sha = _git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode("ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise ValueError("无法解析为完整提交 SHA")
    return sha


def _changed_paths(root: Path, event: str | None, base: str | None, head: str | None) -> list[str] | None:
    """不可靠差异返回 None；重命名按删除与新增保留两端路径。"""
    if event not in ("push", "pull_request") or not base or not head:
        return None
    try:
        if Path(_git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve() != root.resolve():
            return None
        before, after = _resolve(root, base), _resolve(root, head)
        if event == "pull_request":
            bases = _git(root, "merge-base", "--all", before, after).decode("ascii").splitlines()
            if len(bases) != 1:
                return None
            before = bases[0]
        output = _git(root, "diff", "-z", "--no-renames", "--name-only", "--no-ext-diff", before, after, "--")
        if output and not output.endswith(b"\0"):
            return None
        return sorted({path.decode("utf-8") for path in output.split(b"\0") if path})
    except (OSError, UnicodeError, ValueError, subprocess.CalledProcessError):
        return None


def _is_docs(path: str) -> bool:
    file = Path(path)
    return (
        path.startswith(("docs/", "apps/docsite/", "CHANGELOG/"))
        or file.suffix.lower() in (".md", ".mdx")
        or file.name in _DOC_NAMES
        or (file.stem in _DOC_NAMES and file.suffix.lower() in (".txt", ".rst"))
    )


def _category(path: str) -> str:
    if path.startswith(".github/workflows/"):
        return "full"
    if Path(path).suffix in (".py", ".pyi") and not path.startswith(".github/"):
        return "python"
    if _is_docs(path):
        return "docs"
    if path.startswith(".github/"):
        return "full"
    file = Path(path)
    if (
        path.startswith(
            (
                "apps/aurora_panel/",
                "apps/aurora_tui/",
                "apps/aurora_editor/",
                "apps/landing/",
                "packages/aurora_client/",
            )
        )
        and file.suffix in _FRONTEND_SUFFIXES
    ):
        return "frontend"
    return "full"


def classify(
    context: CommandContext,
    *,
    event: str,
    base: str | None = None,
    head: str | None = None,
    github_output: str | None = None,
) -> int:
    paths = _changed_paths(context.root, event, base, head)
    kinds = {_category(path) for path in paths or ()} - {"docs"}
    selected = kinds.pop() if len(kinds) == 1 else ("docs" if paths and not kinds else "full")
    changed_docs = paths is not None and any(_is_docs(path) for path in paths)
    result = f"scope={selected}\ndocs={str(changed_docs).lower()}\n"
    if github_output is not None:
        destination = Path(github_output)
        if not destination.is_absolute():
            destination = context.root / destination
        with destination.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(result)
    print(result, file=context.output, end="")
    return 0


def _check_links(root: Path, path: Path, text: str) -> None:
    docsite = root / "apps/docsite"
    site = path.is_relative_to(docsite)
    for match in MARKDOWN_LINK.finditer(text):
        if match["code"]:
            continue
        target = match["target"] or match["reference_target"]
        url = urlsplit(target)
        if url.scheme or url.netloc or not url.path:
            continue
        name = unquote(url.path)
        if "\\" in name:
            raise ValueError(f"{path}: 本地链接不能包含反斜杠：{target!r}")
        base = docsite if site else root
        destination = (base / name.lstrip("/") if name.startswith("/") else path.parent / name).resolve()
        candidates = [destination]
        if site:
            candidates.extend(
                [destination.with_suffix(".md"), destination / "index.md", docsite / "public" / name.lstrip("/")]
            )
        if any(not candidate.resolve().is_relative_to(root) for candidate in candidates):
            raise ValueError(f"{path}: 本地链接超出仓库：{target!r}")
        if not any(candidate.exists() for candidate in candidates):
            raise ValueError(f"{path}: 本地链接不存在：{target!r}")


def docs(
    context: CommandContext,
    *,
    event: str | None = None,
    base: str | None = None,
    head: str | None = None,
    passthrough: list[str] | None = None,
) -> int:
    root = context.root.resolve()
    names = list(passthrough or ())
    if names[:1] == ["--"]:
        names = names[1:]
    explicit = bool(names)
    if explicit and any(value is not None for value in (event, base, head)):
        raise ValueError("显式文档路径不能与 Git 范围参数混用")
    if not explicit:
        names = _changed_paths(root, event, base, head)
        if names is None:
            raise ValueError("无法可靠取得说明差异，请在 -- 后显式指定文档文件")
    checked = 0
    for name in names:
        if not explicit and not _is_docs(name):
            continue
        path = root / name
        if Path(name).is_absolute() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"说明文件必须位于仓库内且不能为符号链接：{name!r}")
        if not path.is_file():
            if explicit:
                raise ValueError(f"指定的说明文件不存在或不是文件：{name!r}")
            continue
        if not _is_docs(name):
            raise ValueError(f"不是说明文件：{name!r}")
        if path.suffix.lower() not in _TEXT_SUFFIXES and path.name not in _DOC_NAMES:
            continue
        text = path.read_bytes().decode("utf-8")
        if text and not text.endswith("\n"):
            raise ValueError(f"说明文件末尾缺少换行：{name!r}")
        prose = MARKDOWN_LINK.sub(lambda match: "" if match["code"] else match[0], text)
        if re.search(r"(?m)^(?:<{7}|>{7}|\|{7})(?:[ \t]|$)", prose):
            raise ValueError(f"说明文件含合并冲突标记：{name!r}")
        if path.suffix.lower() in (".md", ".mdx"):
            _check_links(root, path, text)
        checked += 1
    print(f"docs_checked={checked}", file=context.output)
    return 0


def plugin():
    return builtin_commands(__name__, {"ci/classify": classify, "ci/docs": docs})
