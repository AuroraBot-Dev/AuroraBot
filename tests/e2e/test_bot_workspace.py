"""验证 data 下多 Bot 的创建、脚本选择，以及双宿主独立启停和状态隔离。"""

import asyncio
import json
import sys
import tomllib
from io import StringIO
from typing import cast

import pytest
import tomli_w
from aurora_bot.bots import create_bot
from aurora_bot.operations import RUN_CONTROL, RunOperations
from aurora_core import Id
from aurora_core.discovery import Plugin
from aurora_core.registry import RegistryEntry
from aurora_host import Host, read_assembly
from aurora_host.configuration import select_assembly
from aurora_model.registry import ADAPTERS, ModelAdapter
from aurora_model.testing import FakeModel, FakeReply

from scripts import bot

pytestmark = pytest.mark.usefixtures("bot_home")

TOKEN = "test-bot-workspace-token-1234567890"
TOKEN_ENV = "AURORA_TEST_BOT_WORKSPACE_TOKEN"
ADAPTER = Id("dev.botworkspace:adapters/chat")
PLUGIN_NAME = "dev.botworkspace"


def fake_plugin(models):
    async def create(config, *, api_key=None):
        model = FakeModel(lambda _: FakeReply(("ok",)))
        models.append(model)
        return model

    return Plugin(
        PLUGIN_NAME,
        (RegistryEntry(ADAPTER, "adapter", ModelAdapter("chat", create), PLUGIN_NAME, register_to=ADAPTERS),),
    )


def prepare_bot(root):
    assembly = root / "config/assembly.toml"
    document = tomllib.loads(assembly.read_text(encoding="utf-8"))
    document["plugins"].append(PLUGIN_NAME)
    assembly.write_text(tomli_w.dumps(document), encoding="utf-8")
    profiles = root / "config/org.aurora.model/profiles.toml"
    profiles.write_text(tomli_w.dumps({"primary": {"adapter": str(ADAPTER), "model": "fake"}}), encoding="utf-8")


def operations(host):
    return cast(RunOperations, host.registry.get(RUN_CONTROL).target)


def config_files(root):
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted((root / "config").rglob("*.toml"))}


def test_script_creates_and_selects_bot_directory(tmp_path, monkeypatch, capsys):
    root = tmp_path / "data"
    assert asyncio.run(bot.run(["create", "Alice", "--data-dir", str(root), "--preset", "simple"])) == 0
    alice = next(root / name for name in root.iterdir() if name.is_dir() and (name / "bot.toml").is_file())
    assert asyncio.run(bot.run(["create", "Bob", "--data-dir", str(root), "--preset", "simple"])) == 0
    assert asyncio.run(bot.run(["list", "--data-dir", str(root)])) == 0
    assert "Alice" in capsys.readouterr().out

    monkeypatch.setattr(bot, "ROOT", tmp_path)
    monkeypatch.setenv(TOKEN_ENV, TOKEN)
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")
    captured = []

    async def capture(argv, *, runtime):
        captured.append(argv)
        return 0

    monkeypatch.setattr(bot, "run_cli", capture)
    assert (
        asyncio.run(
            bot.run(
                [
                    "--data-dir",
                    str(root),
                    "--bot",
                    alice.name,
                    "--env-file",
                    str(env_file),
                    "--token-env",
                    TOKEN_ENV,
                ]
            )
        )
        == 0
    )
    assert captured[-1][captured[-1].index("--data-dir") + 1] == str(alice)
    assert not (root / "config").exists()
    with pytest.raises(ValueError, match="多个 Bot"):
        asyncio.run(bot.run(["--data-dir", str(root), "--env-file", str(env_file), "--token-env", TOKEN_ENV]))


def test_management_error_is_not_reported_as_startup_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["bot.py", "rename", "--data-dir", str(tmp_path / "data"), "0000000000000000", "Bob"],
    )
    assert bot.main() == 1
    captured = capsys.readouterr()
    assert "不是 Bot 目录" in captured.err
    assert "启动失败" not in captured.err + captured.out


def test_two_bots_have_isolated_prompt_state_and_lifecycle(tmp_path):
    async def scenario():
        root = tmp_path / "data"
        alice = create_bot(root, "Alice", preset="simple", output=StringIO())
        bob = create_bot(root, "Bob", preset="simple", output=StringIO())
        prepare_bot(alice.root)
        prepare_bot(bob.root)
        bob_before = config_files(bob.root)
        alice_prompt = alice.root / "config/org.aurora.agent/react_defaults.toml"
        alice_prompt.write_text('system_prompt = "Alice 专属提示词"\n', encoding="utf-8")
        assert config_files(bob.root) == bob_before

        def start_host(record, models):
            return Host.create(
                read_assembly(select_assembly(record.root)),
                (fake_plugin(models),),
                record.root,
                workspace_root=tmp_path,
            )

        alice_models, bob_models = [], []
        alice_host = start_host(alice, alice_models)
        bob_host = start_host(bob, bob_models)
        await alice_host.start()
        await bob_host.start()
        try:
            alice_ops = operations(alice_host)
            bob_ops = operations(bob_host)
            assert (await alice_ops.submit("Alice 私有消息", instance_id="main").run.wait()).status == "completed"
            assert (await bob_ops.submit("Bob 私有消息", instance_id="main").run.wait()).status == "completed"
            assert alice_models[0].requests[0]["messages"][0]["content"] == "Alice 专属提示词"
            assert "Alice 专属提示词" not in json.dumps(bob_models[0].requests, ensure_ascii=False)
            assert "Bob 私有消息" in json.dumps(bob_models[0].requests, ensure_ascii=False)
            assert "Alice 私有消息" not in json.dumps(bob_models[0].requests, ensure_ascii=False)
            assert not (root / "framework").exists()

            await alice_host.stop()
            assert alice_models[0].closed
            alice_snapshot = (alice.root / "framework/ctx.json").read_text(encoding="utf-8")
            assert "Alice 私有消息" in alice_snapshot and "Bob 私有消息" not in alice_snapshot
            assert (await bob_ops.submit("Bob 继续运行", instance_id="main").run.wait()).status == "completed"

            alice_models_restored = []
            restored = start_host(alice, alice_models_restored)
            await restored.start()
            try:
                restored_snapshot = (alice.root / "framework/ctx.json").read_text(encoding="utf-8")
                assert "Alice 私有消息" in restored_snapshot
                assert "Bob 继续运行" not in restored_snapshot
                assert (
                    await operations(restored).submit("Alice 重启后", instance_id="main").run.wait()
                ).status == "completed"
                assert any(
                    "Alice 私有消息" in json.dumps(request, ensure_ascii=False)
                    for request in alice_models_restored[0].requests
                )
                assert (await bob_ops.submit("Bob 仍在运行", instance_id="main").run.wait()).status == "completed"
            finally:
                await restored.stop()
                await bob_host.stop()
            bob_snapshot = (bob.root / "framework/ctx.json").read_text(encoding="utf-8")
            assert "Bob 私有消息" in bob_snapshot and "Alice 私有消息" not in bob_snapshot
            assert "Bob 继续运行" in bob_snapshot and "Alice 重启后" not in bob_snapshot
        finally:
            if alice_host.lifecycle is not None:
                await alice_host.stop()
            if bob_host.lifecycle is not None:
                await bob_host.stop()

    asyncio.run(scenario())
