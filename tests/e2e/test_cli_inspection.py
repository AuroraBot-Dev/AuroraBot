"""CLI 静态查询不加载能力实现，实际图遵循宿主启动和关闭。"""

import asyncio
import json
import subprocess
import sys
from importlib.resources import files
from io import StringIO

from aurora_cli.commander import run_cli
from aurora_config.service import ConfigurationService
from aurora_host import Host, read_assembly


def test_static_cli_reads_installed_metadata_without_plugin_imports(tmp_path):
    path = files("aurora_bot").joinpath("presets/default.toml")
    script = r"""
import importlib.abc
import sys
class NoCapabilities(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in ('aurora_bot', 'aurora_agent', 'aurora_model', 'aurora_mcp', 'aurora_world', 'aurora_memory', 'aurora_tools', 'aurora_api', 'aiohttp', 'litellm', 'mcp'):
            raise AssertionError('静态查询导入能力实现：' + fullname)
sys.meta_path.insert(0, NoCapabilities())
import asyncio
import json
from io import StringIO
from aurora_cli.commander import run_cli
for command in (
    ['plugin', 'list'],
    ['org.aurora.cli:commands/plugin/show', 'aurora_model.litellm'],
    ['assembly/plan'],
    ['plan'],
):
    output = StringIO()
    assert asyncio.run(run_cli(['--assembly-file', sys.argv[1], '-d', sys.argv[2], *command, '--format', 'json'], output=output)) == 0
    result = json.loads(output.getvalue())
    if command[0] == 'plugin':
        assert any(item['name'] == 'aurora_model.litellm' for item in result)
    elif command[0] in ('assembly/plan', 'plan'):
        assert result['kind'] == 'plan'
        assert any(item['component'] == 'react' and item['slots'] for item in result['instances'].values())
        assert result['collections'] and all(item['status'] == 'pending' for item in result['collections'])
    else:
        assert result['manifest']['definitions'] and result['distribution']['optional-dependencies']['litellm']
"""
    script += (
        "\nassert asyncio.run(run_cli(['--assembly-file', 'missing.toml', 'plugin/list'], output=StringIO())) == 0\n"
    )
    data = tmp_path / "unused"
    result = subprocess.run(
        [sys.executable, "-c", script, str(path), str(data)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not data.exists()


def test_graph_cli_starts_selected_host_and_closes_after_export(tmp_path):
    assembly = tmp_path / "assembly.toml"
    assembly.write_text(files("aurora_config").joinpath("assembly.toml").read_text(encoding="utf-8"))
    host = Host.create(read_assembly(assembly), [], tmp_path / "data", workspace_root=tmp_path)
    service = host.graph.instances["aurora_config"].exports.resources["configuration"]

    assert isinstance(service, ConfigurationService)

    class Output(StringIO):
        def write(self, content):
            assert service.endpoint.files is not None
            return super().write(content)

    output = Output()
    assert (
        asyncio.run(
            run_cli(
                ["-d", str(tmp_path / "data"), "assembly", "graph", "--format", "json"], runtime=host, output=output
            )
        )
        == 0
    )
    result = json.loads(output.getvalue())
    assert result["kind"] == "graph"
    assert result["instances"]["aurora_config"]["exports"] == ["configuration"]
    assert result["connections"][0]["slot"]["id"] == "org.aurora.core:lifecycle/config"
    assert service.endpoint.files is None
