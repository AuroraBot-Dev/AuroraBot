"""验证版本事务、工具分派和终端表格边界。"""

import asyncio
import json
import tomllib
from io import StringIO

import pytest
from aurora_cli.commander import run_cli
from aurora_cli.commands import check, donk, help
from aurora_cli.declarations import Command
from aurora_core import Id


def workspace(root, monkeypatch):
    (root / "pyproject.toml").write_text(
        '# 根包注释\n[project]\nname = "aurorabot-ai"\nversion = "1.2.3"\n'
        'dependencies = ["aurora-core>=1.2.3,<1.3.0", "other>=1.2.3"]\n'
        '[project.optional-dependencies]\nfull = ["aurora-core[extra]>=1.2.3,<1.3.0"]\n'
        '[dependency-groups]\ndev = ["aurora-meta-build==1.2.3"]\n'
        '[tool.uv.workspace]\nmembers = ["packages/core", "tooling/aurora_meta_build"]\n'
        "[tool.uv.sources]\naurora-core = { workspace = true }\n",
        encoding="utf-8",
    )
    member = root / "packages" / "core"
    member.mkdir(parents=True)
    (member / "pyproject.toml").write_text(
        '[project]\nname = "aurora-core"\nversion = "1.2.3"\ndependencies = []\n'
        '[build-system]\nrequires = ["hatchling", "aurora-meta-build==1.2.3"]\n',
        encoding="utf-8",
    )
    build = root / "tooling/aurora_meta_build/pyproject.toml"
    build.parent.mkdir(parents=True)
    build.write_text('[project]\nname = "aurora-meta-build"\nversion = "1.2.3"\n')
    frontend = root / "apps/editor/package.json"
    frontend.parent.mkdir(parents=True)
    frontend.write_text(
        '{"name":"@aurorabot/editor","version":"1.2.3",'
        '"dependencies":{"@vben/config":"workspace:*","vue":"catalog:"}}\n'
    )
    manifest = root / "package.json"
    manifest.write_text('{"name":"aurorabot-workspace","version":"1.2.3"}\n')
    tool = root / "tooling/config/package.json"
    tool.parent.mkdir(parents=True)
    tool.write_bytes(b'{"name":"@vben/config","version":"9.0.0"}\r\n')
    (root / "pnpm-workspace.yaml").write_text("packages: ['apps/*', 'tooling/*']\n")
    monkeypatch.setattr(donk, "_pnpm_manifests", lambda root: {manifest, tool, frontend})
    return [root / "pyproject.toml", member / "pyproject.toml", build, manifest, tool, frontend]


@pytest.mark.parametrize(
    ("action", "expected", "limit"),
    [("major", "2.0.0", "2.1.0"), ("minor", "1.3.0", "1.4.0"), ("patch", "1.2.4", "1.3.0")],
)
def test_version_update_preserves_comments_and_internal_constraints(tmp_path, monkeypatch, action, expected, limit):
    paths = workspace(tmp_path, monkeypatch)
    python_projects = [path for path in paths if path.suffix == ".toml"]
    manifest, tool, frontend = paths[-3:]
    independent = tool.read_bytes()

    def lock(command, *, root, output):
        assert command == ["uv", "lock"]
        assert all(
            tomllib.loads(path.read_text(encoding="utf-8"))["project"]["version"] == expected
            for path in python_projects
        )
        assert json.loads(frontend.read_bytes())["version"] == expected
        assert json.loads(manifest.read_bytes())["version"] == expected
        assert tool.read_bytes() == independent
        (root / "uv.lock").write_text(expected)
        return 0

    monkeypatch.setattr(donk, "run_process", lock)
    assert donk.execute(action, tmp_path, StringIO()) == 0
    assert (tmp_path / "uv.lock").read_text() == expected
    root_content = paths[0].read_text(encoding="utf-8")
    assert "# 根包注释" in root_content
    document = tomllib.loads(root_content)
    assert document["project"]["dependencies"] == [f"aurora-core>={expected},<{limit}", "other>=1.2.3"]
    assert document["project"]["optional-dependencies"]["full"] == [f"aurora-core[extra]>={expected},<{limit}"]
    assert document["dependency-groups"]["dev"] == [f"aurora-meta-build=={expected}"]
    assert tomllib.loads(paths[1].read_text())["build-system"]["requires"] == [
        "hatchling",
        f"aurora-meta-build=={expected}",
    ]
    assert json.loads(frontend.read_bytes())["dependencies"] == {
        "@vben/config": "workspace:*",
        "vue": "catalog:",
    }


@pytest.mark.parametrize("existing_lock", [False, True])
def test_lock_failure_restores_all_original_bytes(tmp_path, monkeypatch, existing_lock):
    paths = workspace(tmp_path, monkeypatch)
    before = {path: path.read_bytes() for path in paths}
    lock = tmp_path / "uv.lock"
    if existing_lock:
        lock.write_bytes(b"original lock\r\n")

    def fail(command, *, root, output):
        lock.write_text("partial lock")
        return 9

    monkeypatch.setattr(donk, "run_process", fail)
    with pytest.raises(RuntimeError, match="9"):
        donk.execute("patch", tmp_path, StringIO())
    assert {path: path.read_bytes() for path in paths} == before
    assert lock.read_bytes() == b"original lock\r\n" if existing_lock else not lock.exists()


def test_version_mismatch_is_readable_but_cannot_be_bumped(tmp_path, monkeypatch):
    paths = workspace(tmp_path, monkeypatch)
    paths[1].write_text(paths[1].read_text().replace("1.2.3", "2.0.0"))
    before = {path: path.read_bytes() for path in paths}
    output = StringIO()
    assert donk.execute("show", tmp_path, output) == 0
    assert "aurora-core: 2.0.0" in output.getvalue()
    with pytest.raises(ValueError, match="一致"):
        donk.execute("minor", tmp_path, output)
    assert {path: path.read_bytes() for path in paths} == before


@pytest.mark.parametrize("invalid", ["omitted", "protocol", "dangling"])
def test_javascript_errors_rejected_before_writes(tmp_path, monkeypatch, invalid):
    paths = workspace(tmp_path, monkeypatch)
    if invalid == "omitted":
        monkeypatch.setattr(donk, "_pnpm_manifests", lambda root: set(paths[-3:-1]))
    else:
        path = paths[-1]
        data = json.loads(path.read_bytes())
        data["dependencies"] = {"@vben/config": "^9.0.0"} if invalid == "protocol" else {"missing": "workspace:*"}
        path.write_text(json.dumps(data))
    before = {path: path.read_bytes() for path in paths}
    calls = []
    monkeypatch.setattr(donk, "run_process", lambda *args, **kwargs: calls.append(args) or 0)
    for action in ("verify", "patch"):
        with pytest.raises(ValueError):
            donk.execute(action, tmp_path, StringIO())
        assert {path: path.read_bytes() for path in paths} == before
    assert not calls
    assert not (tmp_path / "uv.lock").exists()


def test_help_preserves_plugin_description_as_literal_text():
    output = StringIO()
    help.execute([Command(Id("dev.test:commands/demo"), "[red]原样[/red]", None, ())], output)
    result = output.getvalue()
    assert "[red]原样[/red]" in result
    assert "\x1b" not in result
    assert "dev.test:commands/demo" in result


@pytest.mark.parametrize(
    "flags",
    [
        [],
        ["--lint", "--fix", "--check"],
        ["--test"],
        ["--test", "--full"],
        ["--coverage"],
        ["--full", "--scope", "python"],
        ["--full", "--scope", "frontend"],
    ],
)
def test_check_dispatches_flags_and_preserves_failure_status(tmp_path, monkeypatch, flags):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check.ts").touch()
    (tmp_path / "package.json").write_text("{}")
    calls = []

    def execute(command, *, root, output):
        calls.append((command, root))
        return 7

    monkeypatch.setattr(check, "run_process", execute)
    status = asyncio.run(run_cli(["--root", str(tmp_path), "check", *flags]))
    assert status == 7
    assert calls == [(["pnpm", "run", "check", *flags], tmp_path)]


@pytest.mark.parametrize(
    "options",
    [{"full": True, "scope": "other"}, {"scope": "python"}, {"full": True, "scope": "frontend", "test": True}],
)
def test_check_rejects_invalid_scope_before_starting_process(tmp_path, monkeypatch, options):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check.ts").touch()
    (tmp_path / "package.json").write_text("{}")

    def unexpected_process(*args, **kwargs):
        pytest.fail("无效选项不得启动进程")

    monkeypatch.setattr(check, "run_process", unexpected_process)
    with pytest.raises(ValueError):
        check.execute(tmp_path, StringIO(), **options)
