"""CI 档位、Git 差异边界和改动说明的本地检查。"""

import asyncio
import subprocess
from io import StringIO

import pytest
from aurora_cli.commander import run_cli
from aurora_cli.commands import ci
from aurora_cli.declarations import CommandContext
from aurora_core.registry import DefinitionRegistry


def git(root, *arguments):
    return subprocess.check_output(["git", "-C", str(root), *arguments], text=True, encoding="utf-8").strip()


def commit(root):
    git(root, "add", "-A")
    git(root, "-c", "user.name=CI Test", "-c", "user.email=ci@example.invalid", "commit", "-qm", "snapshot")
    return git(root, "rev-parse", "HEAD")


def write(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return path


def context(root):
    return CommandContext(root, StringIO(), DefinitionRegistry(), ())


@pytest.fixture(scope="module")
def history(tmp_path_factory):
    root = tmp_path_factory.mktemp("ci-history")
    git(root, "init", "-q", "-b", "base")
    write(root, "main.py", "value = 1\n")
    write(root, "docs/change.md", "# 文档\n")
    write(root, "docs/old.md", "export const same = 1;\n")
    write(root, "docs/deleted.md", b"\xff")
    write(root, "docs/unchanged.md", b"\xff")
    common = commit(root)
    git(root, "checkout", "-qb", "docs-head")
    write(root, "docs/change.md", "# 文档\n\n[不检查目标文件的格式](unchanged.md)\n")
    (root / "docs/deleted.md").unlink()
    docs_sha = commit(root)
    git(root, "checkout", "-q", "base")
    write(root, "main.py", "value = 2\n")
    base_sha = commit(root)
    git(root, "checkout", "-qb", "rename-head", common)
    target = root / "apps/aurora_panel/renamed.ts"
    target.parent.mkdir(parents=True)
    (root / "docs/old.md").rename(target)
    rename_sha = commit(root)
    git(root, "checkout", "-q", "docs-head")
    return root, common, base_sha, docs_sha, rename_sha


@pytest.mark.parametrize(
    ("event", "expected"),
    [("pull_request", "scope=docs\ndocs=true\n"), ("push", "scope=python\ndocs=true\n")],
)
def test_classify_uses_pr_merge_base_but_push_both_endpoints(history, tmp_path, event, expected):
    root, _, base, _, _ = history
    output = StringIO()
    destination = tmp_path / "github-output"
    destination.write_text("existing=true\n")
    status = asyncio.run(
        run_cli(
            [
                "--root",
                str(root),
                "ci",
                "classify",
                "--event",
                event,
                "--base",
                base,
                "--head",
                "refs/heads/docs-head",
                "--github-output",
                str(destination),
            ],
            output=output,
        )
    )
    assert status == 0
    assert output.getvalue() == expected
    assert destination.read_text() == "existing=true\n" + expected


def test_rename_keeps_both_sides_for_scope_and_docs_flag(history):
    root, common, _, _, renamed = history
    assert ci._changed_paths(root, "push", common, renamed) == ["apps/aurora_panel/renamed.ts", "docs/old.md"]
    ctx = context(root)
    assert ci.classify(ctx, event="push", base=common, head="rename-head") == 0
    assert ctx.output.getvalue() == "scope=frontend\ndocs=true\n"


@pytest.mark.parametrize(
    ("paths", "scope", "docs"),
    [
        (
            ["docs/INDEX.md", "apps/docsite/config.ts", "CHANGELOG/entries/change.md", "README", "AGENTS.md"],
            "docs",
            True,
        ),
        (["packages/core/core.py", "README.md"], "python", True),
        (["apps/aurora_panel/app.vue"], "frontend", False),
        (["main.py", "apps/aurora_panel/app.vue"], "full", False),
        (["pyproject.toml", "docs/INDEX.md"], "full", True),
        ([".github/workflows/README.md"], "full", True),
    ],
)
def test_classify_policy_is_conservative(tmp_path, monkeypatch, paths, scope, docs):
    monkeypatch.setattr(ci, "_changed_paths", lambda *args: paths)
    ctx = context(tmp_path)
    assert ci.classify(ctx, event="push") == 0
    assert ctx.output.getvalue() == f"scope={scope}\ndocs={str(docs).lower()}\n"


def test_unknown_or_unsafe_ranges_fall_back_without_option_injection(history):
    root, common, _, _, _ = history
    for event, base, head in (
        ("workflow_dispatch", common, "docs-head"),
        ("workflow_call", common, "docs-head"),
        ("push", None, "docs-head"),
        ("push", "0" * 40, "docs-head"),
        ("push", "does-not-exist", "docs-head"),
        ("push", "--help", "docs-head"),
        ("push", common, common),
    ):
        ctx = context(root)
        assert ci.classify(ctx, event=event, base=base, head=head) == 0
        assert ctx.output.getvalue() == "scope=full\ndocs=false\n"


def test_docs_checks_only_existing_changed_files(history):
    root, common, _, _, _ = history
    status = asyncio.run(
        run_cli(
            ["--root", str(root), "ci", "docs", "--event", "push", "--base", common, "--head", "docs-head"],
            output=StringIO(),
        )
    )
    assert status == 0
    with pytest.raises(ValueError):
        ci.docs(context(root), event="workflow_dispatch")


def test_explicit_docs_support_docsite_and_skip_code_without_processes(tmp_path, monkeypatch):
    write(tmp_path, "docs/target.md", "目标\n")
    write(tmp_path, "README.md", "Heading\n=======\n\n[根目录](/docs/target.md)\n")
    write(tmp_path, "apps/docsite/guide/setup.md", "目标\n")
    write(tmp_path, "apps/docsite/guide/section/index.md", "目标\n")
    write(tmp_path, "apps/docsite/public/images/logo.svg", "<svg/>\n")
    write(
        tmp_path,
        "apps/docsite/guide/start.md",
        "# 开始\n\n[页面](/guide/setup)\n[HTML](/guide/setup.html)\n[目录](/guide/section/)\n"
        "![图片](/images/logo.svg)\n[引用][setup]\n[setup]: /guide/setup '标题'\n"
        "[外部](https://example.invalid/missing)\n[锚点](#missing)\n"
        "`[代码](missing.md)`\n```md\n[代码块](missing.md)\n<<<<<<< HEAD\n```\n",
    )

    def fail(*args, **kwargs):
        raise AssertionError("显式文档检查不应启动子进程")

    monkeypatch.setattr(ci, "_git", fail)
    status = asyncio.run(
        run_cli(
            ["--root", str(tmp_path), "ci", "docs", "--", "README.md", "apps/docsite/guide/start.md"],
            output=StringIO(),
        )
    )
    assert status == 0


@pytest.mark.parametrize(
    "content",
    [b"\xff\n", "缺少换行", "<<<<<<< HEAD\n正文\n", "[缺失](missing.md)\n", "[越界](../../outside.md)\n"],
)
def test_docs_rejects_format_errors_and_invalid_local_links(tmp_path, content):
    write(tmp_path, "docs/changed.md", content)
    with pytest.raises(ValueError):
        ci.docs(context(tmp_path), passthrough=["--", "docs/changed.md"])


def test_explicit_docs_reject_missing_or_escaping_paths_and_mixed_inputs(tmp_path):
    write(tmp_path, "README.md", "有效\n")
    for name in ("missing.md", "../outside.md", str(tmp_path / "README.md")):
        with pytest.raises(ValueError):
            ci.docs(context(tmp_path), passthrough=["--", name])
    with pytest.raises(ValueError):
        ci.docs(context(tmp_path), event="push", passthrough=["--", "README.md"])
