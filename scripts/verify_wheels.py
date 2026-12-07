"""在工作区外安装 wheel，复用代表夹具验证依赖隔离、文件资源与运行恢复。"""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(wheels: Path, python: str) -> None:
    environment = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "VIRTUAL_ENV")}
    with tempfile.TemporaryDirectory(prefix="aurora-wheels-") as directory:
        root = Path(directory)
        shutil.copytree(ROOT / "tests/fixtures", root / "tests/fixtures", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "examples", root / "examples", ignore=shutil.ignore_patterns("__pycache__"))
        (root / "tests/e2e").mkdir()
        for name in ("test_onboarding.py", "test_product_presets.py"):
            shutil.copyfile(ROOT / "tests/e2e" / name, root / "tests/e2e" / name)

        constraints = root / "wheels.txt"
        constraints.write_text(
            "".join(f"{wheel.name.split('-')[0]} @ {wheel.as_uri()}\n" for wheel in sorted(wheels.glob("*.whl"))),
            encoding="utf-8",
        )

        def run(*arguments: str) -> None:
            result = subprocess.run(arguments, cwd=root, env=environment, text=True, capture_output=True, check=False)
            if result.returncode:
                raise RuntimeError(f"命令失败：{arguments}\n{result.stdout}\n{result.stderr}")

        def install(name: str, requirements: list[str], absent: list[str]) -> Path:
            destination = root / name
            run("uv", "venv", "--python", python, str(destination))
            executable = destination / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            run("uv", "pip", "install", "--python", str(executable), "--constraint", str(constraints), *requirements)
            run(
                str(executable),
                "-c",
                "import importlib.util, pathlib, sys; "
                f"assert all(importlib.util.find_spec(name) is None for name in {absent!r}); "
                "import aurora_core; "
                "assert pathlib.Path(aurora_core.__file__).is_relative_to(sys.prefix)",
            )
            print(f"安装隔离通过：{name}", flush=True)
            return executable

        def fixture(executable: Path, name: str, *arguments: str) -> None:
            run(str(executable), str(root / "tests/fixtures" / name), *arguments)

        control = install("control", ["aurora-control"], ["aurora_agent", "aurora_model", "aurora_bot"])
        fixture(control, "runtime_apps/control_flow/main.py", "--data-dir", str(root / "control-data"), "--delay", "0")
        tools = install("tools", ["aurora-tools"], ["aurora_model", "aurora_agent", "aurora_bot", "mcp"])
        fixture(tools, "tools_roundtrip.py")
        model = install("model", ["aurora-model"], ["aurora_config", "litellm", "mcp", "aurora_bot"])
        run(
            str(model),
            "-c",
            "from aurora_core.discovery import load_plugins; assert load_plugins(enabled=['aurora_model'])",
        )
        agent = install(
            "agent", ["aurora-agent"], ["aurora_bot", "aurora_cli", "aurora_api", "litellm", "aurora_config"]
        )
        for text in ("计算", "恢复"):
            fixture(agent, "runtime_apps/react_agent/main.py", "--data-dir", str(root / "agent-data"), "--text", text)
        host = install("host", ["aurora-host"], ["aurora_agent", "aurora_bot", "aurora_model", "aurora_mcp"])
        run(
            str(host),
            "-c",
            """
import asyncio
from importlib.resources import files
from pathlib import Path
from aurora_host import Host, read_assembly
async def main():
    host = Host.create(read_assembly(Path(str(files('aurora_config').joinpath('assembly.toml')))), [], Path('host-data'), workspace_root=Path.cwd())
    try:
        await host.start()
        assert host.graph.instances['aurora_config'].instance.endpoint.files is not None
    finally:
        await host.stop()
asyncio.run(main())
""",
        )
        for extra, absent, filename in (
            ("", ["aurora_tools", "aurora_world", "aurora_bot"], "mcp_roundtrip.py"),
            ("tools", ["aurora_world", "aurora_bot", "aurora_model"], "mcp_tools_roundtrip.py"),
            ("world", ["aurora_tools", "aurora_bot", "aurora_model"], "mcp_world_roundtrip.py"),
        ):
            name = "mcp-" + (extra or "base")
            requirement = f"aurora-mcp[{extra}]" if extra else "aurora-mcp"
            client = install(name, [requirement, "tomli-w"], absent)
            fixture(client, filename, str(root / (name + "-data")))
        memory = install("memory", ["aurora-memory"], ["aurora_bot", "aurora_agent", "aurora_host", "litellm"])
        fixture(memory, "memory_roundtrip.py", str(root / "memory-data"))
        cli = install("cli", ["aurora-cli"], ["aurora_api", "aiohttp", "aurora_bot", "litellm"])
        run(str(cli), "-m", "aurora_cli", "plugin", "show", "aurora_config", "--format", "json")
        run(str(cli), "-m", "aurora_cli", "--help")
        run(
            str(cli),
            "-c",
            """
import asyncio
from importlib.resources import files
from aurora_cli.commander import run_cli
asyncio.run(run_cli(['--assembly-file', str(files('aurora_config').joinpath('assembly.toml')), '-d', 'cli-data', 'assembly', 'graph', '--format', 'json']))
""",
        )
        minimal = install(
            "bot",
            ["aurora-bot"],
            ["aurora_world", "aurora_mcp", "aurora_memory", "aurora_cli", "aurora_api", "litellm"],
        )
        fixture(minimal, "runtime_apps/default_bot/main.py", "--data-dir", str(root / "bot-data"), "--text", "隔离验收")
        product = install(
            "onboarding",
            ["aurora-bot[mcp,litellm]", "aurora-cli[api]", "pytest", "tomli-w"],
            ["aurora_world", "aurora_memory"],
        )
        run(str(product), "-m", "pytest", "tests/e2e/test_onboarding.py", "-q")
        run(
            "uv",
            "pip",
            "install",
            "--python",
            str(product),
            "--constraint",
            str(constraints),
            "aurora-bot[mcp-world,world,memory]",
            "aurora-cli[api]",
        )
        run(str(product), "-m", "pytest", "tests/e2e/test_product_presets.py", "-q")
        print("全部 wheel 安装、代表运行与恢复验收通过", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheels", type=Path, default=ROOT / "build/wheels")
    parser.add_argument("--python", default="3.12")
    arguments = parser.parse_args()
    verify(arguments.wheels.resolve(), arguments.python)


if __name__ == "__main__":
    main()
