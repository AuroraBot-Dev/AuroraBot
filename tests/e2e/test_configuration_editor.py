"""配置编辑仅保存声明 TOML，校验、并发冲突及重启生效边界。"""

import asyncio
import tomllib

import pytest
import tomli_w
from aiohttp import ClientSession
from aurora_agent.plugins.configuration._meta import REACT_DEFAULTS_STATE as CONFIG
from aurora_api.contract import describe_contract
from aurora_api.server import serve
from aurora_config import CONFIGURATION
from aurora_config.editor import ConfigurationEndpoint
from aurora_config.editor_contract import describe_configuration
from aurora_host import read_assembly
from jsonschema import Draft202012Validator
from test_product_presets import two_agent_assembly

from apps.aurora_editor.dev import __main__ as editor
from apps.aurora_editor.dev.assets import asset_files, edit_asset, fingerprint
from tests.fixtures.bot import seed, setup


def test_configuration_http_save_conflict_and_restart(tmp_path):
    async def scenario():
        host = setup(tmp_path)
        endpoint = host.registry.get(CONFIGURATION).target
        assert isinstance(endpoint, ConfigurationEndpoint)
        assert (await endpoint.handle("configurationList", {}))[0] == 503
        await host.start(configure=lambda: seed(host))
        try:
            async with (
                serve(host.registry, keys=[], port=0) as url,
                ClientSession() as client,
                client.post(url + "/configuration/list", json={}) as response,
            ):
                assert response.status == 404
                assert (await response.json())["error"]["code"] == "not_found"
            async with (
                serve(host.registry, keys=[], endpoints=[CONFIGURATION], port=0) as url,
                ClientSession() as client,
            ):
                contract = describe_contract(extensions=[describe_configuration()])

                async def request(action, data, status=200):
                    async with client.post(url + "/configuration/" + action.lower(), json=data) as response:
                        assert response.status == status
                        body = await response.json()
                    schema = {
                        **contract,
                        "$ref": f"#/$defs/Configuration{action}Response" if status == 200 else "#/$defs/ErrorResponse",
                    }
                    Draft202012Validator(schema).validate(body)
                    assert "runtime-secret" not in str(body) and str(tmp_path) not in str(body)
                    return body.get("result", body.get("error"))

                files = await request("List", {})
                selected = next(item for item in files if item["state"] == str(CONFIG))
                assert selected["ui"]["fields"]["system_prompt"]["widget"] == "textarea"
                assert not any(item["path"] == "host.toml" for item in files)
                document = await request("Get", {"id": selected["id"]})
                second = await request("Get", {"id": next(item["id"] for item in files if item != selected)})
                before = host.ctx.get(CONFIG)
                assert host.bot.defaults is not None
                assembled = host.bot.defaults.system_prompt
                config = tomllib.loads(document["content"])
                config["system_prompt"] = "保存后重启生效"
                content = "# 用户注释保留\n" + tomli_w.dumps(config)
                result = await request("Save", {**document, "content": content})
                assert result == {"id": selected["id"], "restart_required": True}
                assert host.ctx.get(CONFIG) == before and host.bot.defaults.system_prompt == assembled
                assert host.events == ["model.created", "tool.created"]
                assert (tmp_path / "config" / selected["path"]).read_text(encoding="utf-8") == content
                assert (await request("Save", document, 409))["code"] == "configuration_conflict"
                assert (await request("Save", second, 409))["code"] == "configuration_conflict"
                current = await request("Get", {"id": selected["id"]})
                for invalid in ('secret = "sensitive-value', "max_iterations = -1", 'api_key = "runtime-secret"'):
                    assert (await request("Save", {**current, "content": invalid}, 400))[
                        "code"
                    ] == "invalid_configuration"
                    assert (await request("Get", {"id": selected["id"]})) == current
                for invalid in ({"id": "../host.toml"}, {"id": "dev.unknown:configs/file"}):
                    await request("Get", invalid, 400 if ".." in invalid["id"] else 404)
                async with client.post(
                    url + "/configuration/list", json={}, headers={"Origin": "http://localhost"}
                ) as response:
                    assert response.status == 403
        finally:
            await host.stop()
        assert (await endpoint.handle("configurationList", {}))[0] == 503
        restored = setup(tmp_path)
        await restored.start()
        try:
            assert restored.bot.defaults is not None
            assert restored.bot.defaults.system_prompt == "保存后重启生效"
            restored_config = restored.ctx.get(CONFIG)
            assert isinstance(restored_config, dict) and restored_config["system_prompt"] == "保存后重启生效"
        finally:
            await restored.stop()

    asyncio.run(scenario())


def test_configuration_validation_and_failed_replace_keep_original(tmp_path, monkeypatch):
    async def scenario():
        host = setup(tmp_path)
        await host.start(configure=lambda: seed(host))
        endpoint = host.registry.get(CONFIGURATION).target
        assert isinstance(endpoint, ConfigurationEndpoint)
        try:
            _, body = await endpoint.handle("configurationList", {})
            bindings = next(item for item in body["result"] if item["state"].endswith("/bindings"))
            _, body = await endpoint.handle("configurationGet", {"id": bindings["id"]})
            document = body["result"]
            assert (await endpoint.handle("configurationSave", {**document, "content": 'reasoning = "missing"'}))[
                0
            ] == 400
            assert (await endpoint.handle("configurationSave", {**document, "content": "#" * 262145}))[0] == 400

            def fail_replace(*_):
                raise OSError("模拟替换失败")

            with monkeypatch.context() as patch:
                patch.setattr("aurora_config.files.os.replace", fail_replace)
                assert (await endpoint.handle("configurationSave", document))[0] == 500
            assert (await endpoint.handle("configurationGet", {"id": bindings["id"]}))[1]["result"] == document
            assert list((tmp_path / "config").rglob(".aurora-config-*")) == []
        finally:
            await host.stop()

    asyncio.run(scenario())


def test_editor_saves_only_the_selected_prompt_at_its_read_revision(tmp_path):
    """两份内容相同的提示词也不能互用保存凭据，外部编辑后保留磁盘版本。"""
    assembly = tmp_path / "assembly.toml"
    assembly.write_bytes(tomli_w.dumps(two_agent_assembly()).encode())
    files = asset_files(tmp_path, tmp_path, read_assembly(assembly), templates=False)
    alice, bob = files["alice_defaults"], files["bob_defaults"]
    original = b'# prompt\nsystem_prompt = ""\n'
    for owner in ("alice", "bob"):
        path = tmp_path / f"instances/{owner}/org.aurora.agent/react_defaults.toml"
        path.parent.mkdir(parents=True)
        path.write_bytes(original)
    request = {
        "revision": fingerprint(assembly, assembly.read_bytes()),
        "assetRevision": edit_asset(alice, assembly, {})["revision"],
        "changes": {"system_prompt": '第一行\n"第二行"'},
    }
    with pytest.raises(ValueError):
        edit_asset(bob, assembly, request)
    edit_asset(alice, assembly, request)
    assert tomllib.loads(alice.path.read_text(encoding="utf-8")) == request["changes"]
    assert alice.path.read_bytes().startswith(b"# prompt\n")
    assert bob.path.read_bytes() == original
    alice.path.write_bytes(b'system_prompt = "external"')
    with pytest.raises(ValueError):
        edit_asset(alice, assembly, request)
    assert tomllib.loads(alice.path.read_text(encoding="utf-8")) == {"system_prompt": "external"}


def test_editor_bot_saves_are_bound_to_the_selected_config(tmp_path, monkeypatch):
    """同预设的两个 Bot 不能互用修订，嵌套装配仍从所属配置根目录读取资产。"""
    monkeypatch.setattr(editor, "ROOT", tmp_path)
    alice, bob = [
        editor.query("bots", "--create", {"displayName": name, "preset": "simple"})["bot"] for name in ("Alice", "Bob")
    ]
    assert editor.query("bots")["bots"] == [alice, bob]
    first, second = (f"bot/{bot['botId']}" for bot in (alice, bob))
    directory = tmp_path / "data" / alice["botId"] / "config"
    host = directory / "host.toml"
    nested = directory / "plans/main.toml"
    nested.parent.mkdir()
    nested.write_bytes((directory / "assembly.toml").read_bytes())
    host.write_text('assembly_file = "plans/main.toml"', encoding="utf-8")
    other = tmp_path / "data" / bob["botId"] / "config"
    before = {path: path.read_bytes() for path in other.rglob("*.toml")}

    a, b = editor.query(first), editor.query(second)
    assert a["bot"] == alice and a["files"] == {first: nested.relative_to(tmp_path).as_posix()}
    asset = {"instance": "defaults", "revision": a["revision"]}
    prompt = editor.query(first, "--asset", asset)
    edit = {**asset, "assetRevision": prompt["revision"], "changes": {"system_prompt": "Alice 专属"}}
    assert "error" in editor.query(second, "--asset", {**edit, "revision": b["revision"]})
    assert editor.query(first, "--asset", edit)["values"]["system_prompt"] == "Alice 专属"

    change = {"kind": "option", "name": "chat", "role": "profile", "value": "alice"}
    draft = {"revision": a["revision"], "changes": [change]}
    assert "error" in editor.query(second, "--save", draft)
    saved = editor.query(first, "--save", draft)
    assert "error" in editor.query(first, "--save", draft)
    reopened = editor.query(first)
    assert reopened["revision"] == saved["revision"]
    assert reopened["plan"]["instances"]["chat"]["options"]["profile"] == "alice"
    current = editor.query(first, "--asset", {**asset, "revision": saved["revision"]})
    assert current["values"]["system_prompt"] == "Alice 专属"

    host.write_text(f'assembly_file = "{(other / "assembly.toml").as_posix()}"', encoding="utf-8")
    assert "error" in editor.query(first, "--save", {**draft, "revision": b["revision"]})
    assert {path: path.read_bytes() for path in other.rglob("*.toml")} == before
