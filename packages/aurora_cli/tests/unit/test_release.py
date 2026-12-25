"""发布快照准入、说明转换和只读远端检查。"""

import asyncio
import json
import shutil
import subprocess
from io import StringIO

import pytest
from aurora_cli.commander import run_cli
from aurora_cli.commands import release
from aurora_cli.declarations import CommandContext
from aurora_core.registry import DefinitionRegistry

_REPOSITORY = "AuroraBot-Dev/AuroraBot"
_NOTES = (
    "# 1.2.3\n\n**待发布**\n\n完整发布正文。\n\n"
    "[说明](../entries/change.md#behavior)\n"
    "[根目录](/pyproject.toml)\n"
    "[本页](#details)\n"
    "[引用][change]\n\n[change]: ../entries/change.md\n"
    "[外部](https://example.com/)\n"
    "`[代码](missing.md)`\n\n```md\n[代码块](missing.md)\n```\n"
)


def git(root, *arguments):
    return subprocess.check_output(["git", "-C", str(root), *arguments], text=True, encoding="utf-8").strip()


def commit(root):
    git(root, "add", ".")
    git(root, "-c", "user.name=Release Test", "-c", "user.email=release@example.invalid", "commit", "-qm", "snapshot")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture(scope="module")
def snapshot(tmp_path_factory):
    root = tmp_path_factory.mktemp("release-snapshot")
    git(root, "init", "-q", "-b", "dev")
    (root / "pyproject.toml").write_text(
        '[project]\nversion = "1.2.3"\n[tool.uv.workspace]\n'
        'members = ["packages/*", "tooling/build"]\nexclude = ["packages/excluded"]\n'
    )
    for directory, version in (("packages/core", "1.2.3"), ("tooling/build", "1.2.3"), ("packages/excluded", "9.9.9")):
        path = root / directory / "pyproject.toml"
        path.parent.mkdir(parents=True)
        path.write_text(f'[project]\nversion = "{version}"\n')
    entries = root / "CHANGELOG/entries"
    entries.mkdir(parents=True)
    (entries / "change.md").write_text("# Behavior\n", encoding="utf-8")
    notes = root / "CHANGELOG/releases"
    notes.mkdir()
    for tag in ("v1.2.3", "v1.2.3-alpha.1"):
        (notes / f"{tag}.md").write_text(_NOTES, encoding="utf-8")
    tag_sha = commit(root)
    git(
        root,
        "-c",
        "user.name=Release Test",
        "-c",
        "user.email=release@example.invalid",
        "tag",
        "-am",
        "release",
        "v1.2.3",
    )
    git(root, "tag", "v1.2.3-alpha.1")
    (root / "pyproject.toml").write_text('[project]\nversion = "2.0.0"\n')
    branch_sha = commit(root)
    return root, tag_sha, branch_sha


def context(root):
    return CommandContext(root, StringIO(), DefinitionRegistry(), ())


def options(snapshot, destination, *, tag="v1.2.3-alpha.1"):
    return {
        "tag": tag,
        "ref": "refs/heads/dev" if "-alpha" in tag else "refs/heads/main",
        "sha": snapshot[2],
        "repository": _REPOSITORY,
        "notes_file": str(destination),
    }


@pytest.mark.parametrize("tag", ["v1.2.3", "v1.2.3-alpha.1"])
def test_validate_reads_tag_not_worktree_and_writes_safe_outputs(snapshot, tmp_path, tag):
    ctx = context(snapshot[0])
    values = options(snapshot, tmp_path / "notes.md", tag=tag)
    values["github_output"] = str(tmp_path / "output")
    argv = [item for name, value in values.items() for item in (f"--{name.replace('_', '-')}", value)]
    assert asyncio.run(run_cli(["--root", str(ctx.root), "release", "validate", *argv], output=ctx.output)) == 0
    result = f"sha={snapshot[1]}\nprerelease={str('-alpha' in tag).lower()}\n"
    assert ctx.output.getvalue() == result
    assert (tmp_path / "output").read_text() == result
    body = (tmp_path / "notes.md").read_text(encoding="utf-8")
    base = f"https://github.com/{_REPOSITORY}/blob/{snapshot[1]}/"
    expected = _NOTES.replace("**待发布**\n", "")
    expected = expected.replace("../entries/change.md", base + "CHANGELOG/entries/change.md")
    expected = expected.replace("](/pyproject.toml)", f"]({base}pyproject.toml)")
    expected = expected.replace("](#details)", f"]({base}CHANGELOG/releases/{tag}.md#details)")
    assert body == expected


def test_validate_rejects_untrusted_input_and_unrelated_snapshot(snapshot, tmp_path):
    ctx = context(snapshot[0])
    values = options(snapshot, tmp_path / "notes.md")
    for change in (
        {"tag": "v1.2.3-alpha.01"},
        {"tag": "v1.2.3\nsha=injected"},
        {"ref": "refs/heads/main"},
        {"sha": "HEAD"},
        {"repository": "../other"},
    ):
        with pytest.raises(ValueError):
            release.validate(ctx, **(values | change))
    unrelated = git(
        snapshot[0],
        "-c",
        "user.name=Release Test",
        "-c",
        "user.email=release@example.invalid",
        "commit-tree",
        "HEAD^{tree}",
        "-m",
        "unrelated",
    )
    with pytest.raises(subprocess.CalledProcessError):
        release.validate(ctx, **(values | {"sha": unrelated}))
    assert not (tmp_path / "notes.md").exists()


@pytest.mark.parametrize("damage", ["version", "member", "notes"])
def test_validate_rejects_invalid_tag_contents(snapshot, tmp_path, damage):
    root = tmp_path / "repo"
    shutil.copytree(snapshot[0], root)
    git(root, "checkout", "-q", snapshot[1])
    if damage == "version":
        path = root / "tooling/build/pyproject.toml"
        path.write_text('[project]\nversion = "1.2.4"\n')
    elif damage == "member":
        path = root / "tooling/build/pyproject.toml"
        path.unlink()
    else:
        (root / "CHANGELOG/releases/v1.2.3-alpha.1.md").unlink()
    sha = commit(root)
    git(root, "tag", "-f", "v1.2.3-alpha.1")
    destination = tmp_path / "notes.md"
    with pytest.raises((ValueError, subprocess.CalledProcessError)):
        release.validate(context(root), **options((root, sha, sha), destination))
    assert not destination.exists()


def test_notes_reject_unfinished_missing_and_escaping_links(snapshot):
    files = {"CHANGELOG/releases/v1.2.3.md", "CHANGELOG/entries/change.md"}
    for body in (
        "**待发布**\n",
        "# TODO\n",
        "[缺失](missing.md)",
        "[越界](../../../outside)",
        "[越界](%2e%2e/../../../x)",
    ):
        with pytest.raises(ValueError):
            release._notes(body, "CHANGELOG/releases/v1.2.3.md", snapshot[1], _REPOSITORY, "https://github.com", files)


@pytest.mark.parametrize("state", ["annotated", "draft", "moved", "missing"])
def test_preflight_uses_only_get_and_peels_tags(tmp_path, monkeypatch, state):
    sha, tag_sha = "1" * 40, "2" * 40
    calls = []

    def gh(root, arguments):
        assert root == tmp_path
        assert arguments[:4] == ["gh", "api", "--method", "GET"]
        endpoint = arguments[-1]
        calls.append(endpoint)
        if "/releases?" in endpoint:
            assert arguments[4:6] == ["--paginate", "--slurp"]
            return json.dumps([[], [{"tag_name": "v1.2.3", "draft": True}] if state == "draft" else []])
        if state == "missing":
            raise subprocess.CalledProcessError(1, arguments)
        if "/git/ref/tags/" in endpoint:
            return json.dumps({"object": {"type": "tag", "sha": tag_sha}})
        assert endpoint == f"repos/{_REPOSITORY}/git/tags/{tag_sha}"
        return json.dumps({"object": {"type": "commit", "sha": "3" * 40 if state == "moved" else sha}})

    monkeypatch.setattr(release, "_run", gh)

    def preflight():
        return release.preflight(context(tmp_path), tag="v1.2.3", sha=sha, repository=_REPOSITORY)

    if state == "annotated":
        assert preflight() == 0
        assert len(calls) == 3
    else:
        with pytest.raises((ValueError, subprocess.CalledProcessError)):
            preflight()
        assert len(calls) == {"draft": 1, "moved": 3, "missing": 2}[state]
