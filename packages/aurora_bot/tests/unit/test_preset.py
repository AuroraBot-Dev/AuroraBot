"""产品预设只生成声明，保留已有配置并要求显式应用宿主候选。"""

import tomllib
from importlib.resources import files
from io import StringIO

import pytest
from aurora_bot.preset import initialize
from aurora_mcp import transports


@pytest.mark.parametrize("preset", ["default", "simple"])
def test_preset_is_explicit_idempotent_and_does_not_start_resources(tmp_path, monkeypatch, preset):
    def forbidden(*args, **kwargs):
        pytest.fail("预设生成不应创建运行资源")

    monkeypatch.setattr(transports, "open_client", forbidden)
    assert initialize(tmp_path, preset=preset, output=StringIO()) == 0
    paths = {path: path.read_bytes() for path in tmp_path.rglob("*.toml")}
    host = tomllib.loads((tmp_path / "config/host.toml").read_text(encoding="utf-8"))
    assert host == {"assembly_file": "assembly.toml"}
    content = (tmp_path / "config/assembly.toml").read_bytes()
    assert content == files("aurora_bot").joinpath(f"presets/{preset}.toml").read_bytes()
    plugins = tomllib.loads(content.decode("utf-8"))["plugins"]
    for plugin in ("aurora_mcp", "aurora_mcp.world", "aurora_bot.cadence", "aurora_api"):
        assert (plugin in plugins) == (preset == "default")
    assert initialize(tmp_path, preset=preset, output=StringIO()) == 0
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.toml")} == paths


def test_existing_host_and_user_templates_are_preserved(tmp_path):
    directory = tmp_path / "config"
    directory.mkdir()
    host = directory / "host.toml"
    original = '# 用户选择\nassembly_file="assembly.toml"\n'
    host.write_text(original, encoding="utf-8")
    (directory / "assembly.toml").write_text(
        'schema_version = 2\nplugins=["aurora_config"]\n[instances]\n', encoding="utf-8"
    )
    target = directory / "org.aurora.mcp/plugin.config.toml"
    target.parent.mkdir()
    target.write_text("# 未迁移的原始内容\n", encoding="utf-8")
    output = StringIO()
    assert initialize(tmp_path, output=output) == 2
    assert host.read_text(encoding="utf-8") == original
    assert target.read_text(encoding="utf-8") == "# 未迁移的原始内容\n"
    candidate = directory / "assembly.default.toml"
    values = tomllib.loads(candidate.read_text(encoding="utf-8"))
    assert values["plugins"].count("aurora_config") == 1
    assert values["schema_version"] == 2
    assert "--- assembly.toml" in output.getvalue() and "+++ assembly.default.toml" in output.getvalue()
    assert initialize(tmp_path, output=StringIO()) == 2
    candidate.write_text("# 另一个候选\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        initialize(tmp_path, output=StringIO())
    assert candidate.read_text(encoding="utf-8") == "# 另一个候选\n"
    assert host.read_text(encoding="utf-8") == original


def test_invalid_host_fails_before_writing_templates(tmp_path):
    directory = tmp_path / "config"
    directory.mkdir()
    host = directory / "host.toml"
    host.write_text("plugins=42\n", encoding="utf-8")
    with pytest.raises(ValueError):
        initialize(tmp_path, output=StringIO())
    assert list(directory.iterdir()) == [host]
