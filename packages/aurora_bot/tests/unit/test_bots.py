"""Bot 身份哈希、目录创建发现、改名回滚和旧数据迁移。"""

import hashlib
import json
import os
import tomllib
from io import StringIO
from pathlib import Path

import pytest
from aurora_bot import backup, bots
from aurora_bot.bots import (
    bot_id_for,
    create_bot,
    list_bots,
    load_bot,
    migrate_legacy_bot,
    rename_bot,
    select_bot_root,
)
from aurora_bot.ownership import bot_lock


def test_bot_id_is_stable_recomputable_hash():
    assert bot_id_for("Alice") == "3bc51062973c458d"
    assert bot_id_for("  Alice  ") == bot_id_for("Alice")
    assert bot_id_for("Alice") == bot_id_for("Alice")


def test_create_and_discover_bots_use_hash_directories(tmp_path):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    bob = create_bot(root, "Bob", preset="simple", output=StringIO())
    assert alice.root == root / bot_id_for("Alice")
    assert bob.root == root / bot_id_for("Bob")
    assert (alice.root / "bot.toml").is_file()
    metadata = tomllib.loads((alice.root / "bot.toml").read_text(encoding="utf-8"))
    assert metadata == {"schema_version": 1, "bot_id": alice.bot_id, "display_name": "Alice"}
    assert (alice.root / "config/host.toml").is_file()
    assert (alice.root / "framework").is_dir()
    assert list_bots(root) == (alice, bob)
    assert select_bot_root(root, alice.bot_id) == alice.root
    with pytest.raises(ValueError, match="多个 Bot"):
        select_bot_root(root)
    with pytest.raises(ValueError, match="名称已存在"):
        create_bot(root, "  aLiCe ", preset="simple", output=StringIO())
    assert {path.name for path in root.iterdir()} == {alice.bot_id, bob.bot_id}


def test_create_rejects_existing_target_and_cleans_temporary_directory(tmp_path, monkeypatch):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    before = {path: path.read_bytes() for path in alice.root.rglob("*") if path.is_file()}

    def fail(*args, **kwargs):
        raise RuntimeError("初始化失败")

    monkeypatch.setattr(bots, "initialize", fail)
    with pytest.raises(RuntimeError, match="初始化失败"):
        create_bot(root, "Bob", preset="simple", output=StringIO())
    assert {path.name for path in root.iterdir()} == {alice.bot_id}
    assert {path: path.read_bytes() for path in alice.root.rglob("*") if path.is_file()} == before


def test_create_does_not_reuse_existing_directory(tmp_path):
    root = tmp_path / "data"
    target = root / bot_id_for("Alice")
    target.mkdir(parents=True)
    (target / "keep.txt").write_text("保留", encoding="utf-8")
    with pytest.raises(FileExistsError, match="不能复用"):
        create_bot(root, "Alice", preset="simple", output=StringIO())
    assert (target / "keep.txt").read_text(encoding="utf-8") == "保留"


def test_single_bot_and_legacy_root_selection(tmp_path):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    assert select_bot_root(root) == alice.root
    legacy = tmp_path / "legacy"
    (legacy / "config").mkdir(parents=True)
    (legacy / "config/host.toml").write_text('assembly_file = "assembly.toml"\n', encoding="utf-8")
    assert select_bot_root(legacy) == legacy
    assert select_bot_root(tmp_path / "missing") == tmp_path / "missing"


def test_validation_rejects_tampered_metadata_or_directory(tmp_path):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    (alice.root / "bot.toml").write_text(
        'schema_version = 1\nbot_id = "0000000000000000"\ndisplay_name = "Alice"\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="不一致"):
        load_bot(alice.root)
    with pytest.raises(ValueError, match="不是 Bot 目录|不一致"):
        select_bot_root(root, alice.bot_id)


def test_rename_rehashes_directory_and_preserves_data(tmp_path, bot_home):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    marker = alice.root / "framework/marker.txt"
    marker.write_text("保留数据", encoding="utf-8")
    renamed = rename_bot(root, alice.bot_id, "Alicia")
    assert renamed.bot_id == bot_id_for("Alicia")
    assert renamed.root == root / renamed.bot_id
    assert not alice.root.exists()
    assert (renamed.root / "framework/marker.txt").read_text(encoding="utf-8") == "保留数据"
    assert load_bot(renamed.root) == renamed
    with bot_lock(alice.bot_id), bot_lock(renamed.bot_id):
        pass
    with pytest.raises(FileNotFoundError):
        select_bot_root(root, alice.bot_id)
    with pytest.raises(ValueError):
        rename_bot(root, renamed.bot_id, "Alicia")
    bob = create_bot(root, "Bob", preset="simple", output=StringIO())
    with pytest.raises(ValueError):
        rename_bot(root, renamed.bot_id, bob.display_name)
    assert load_bot(renamed.root) == renamed


@pytest.mark.parametrize("occupied", ["Alice", "Alicia"])
def test_rename_rejects_occupied_identity_without_changing_data(tmp_path, bot_home, occupied):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    original = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    new_id = bot_id_for("Alicia")
    occupied_id = bot_id_for(occupied)
    other_id = new_id if occupied_id == alice.bot_id else alice.bot_id
    with bot_lock(occupied_id):
        with pytest.raises(RuntimeError):
            rename_bot(root, alice.bot_id, "Alicia")
        with bot_lock(other_id):
            pass
    assert {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()} == original
    assert list_bots(root) == (alice,)
    renamed = rename_bot(root, alice.bot_id, "Alicia")
    assert load_bot(renamed.root) == renamed


@pytest.mark.parametrize("failure", ["move", "metadata"])
def test_rename_rolls_back_and_releases_locks(tmp_path, monkeypatch, bot_home, failure):
    root = tmp_path / "data"
    alice = create_bot(root, "Alice", preset="simple", output=StringIO())
    original = (alice.root / "bot.toml").read_bytes()
    real_replace = bots.os.replace
    real_rename = Path.rename
    new_id = bot_id_for("Alicia")
    calls = []

    def move(source, target):
        for identity in (alice.bot_id, new_id):
            with pytest.raises(RuntimeError), bot_lock(identity):
                pass
        if failure == "move":
            raise OSError("模拟目录移动失败")
        return real_rename(source, target)

    def fail_second(source, target):
        calls.append((Path(source), Path(target)))
        if failure == "metadata" and len(calls) == 2:
            raise OSError("模拟元数据替换失败")
        return real_replace(source, target)

    monkeypatch.setattr(Path, "rename", move)
    monkeypatch.setattr(bots.os, "replace", fail_second)
    with pytest.raises(OSError):
        rename_bot(root, alice.bot_id, "Alicia")
    assert alice.root.is_dir()
    assert (alice.root / "bot.toml").read_bytes() == original
    assert not (root / bot_id_for("Alicia")).exists()
    assert [path.name for path in root.iterdir()] == [alice.bot_id]
    assert not list(alice.root.glob(".bot.toml.*"))
    assert load_bot(alice.root) == alice
    with bot_lock(alice.bot_id), bot_lock(new_id):
        pass


def test_migrate_legacy_root_explicitly_preserves_files(tmp_path):
    root = tmp_path / "data"
    (root / "config").mkdir(parents=True)
    (root / "config/host.toml").write_text('assembly_file = "assembly.toml"\n', encoding="utf-8")
    (root / "framework").mkdir()
    (root / "framework/ctx.json").write_text('{"entries":[]}', encoding="utf-8")
    namespaces = root / "namespaces/ns-org.aurora.bot"
    namespaces.mkdir(parents=True)
    (namespaces / "data.db").write_bytes(b"database")
    assert select_bot_root(root) == root
    migrated = migrate_legacy_bot(root, "Alice")
    assert migrated.root == root / bot_id_for("Alice")
    assert (migrated.root / "config/host.toml").is_file()
    assert (migrated.root / "framework/ctx.json").read_text(encoding="utf-8") == '{"entries":[]}'
    assert (migrated.root / "namespaces/ns-org.aurora.bot/data.db").read_bytes() == b"database"
    assert not (root / "config").exists()
    assert not (root / "framework").exists()
    assert list_bots(root) == (migrated,)
    assert select_bot_root(root) == migrated.root
    with pytest.raises(ValueError, match="未发现待迁移"):
        migrate_legacy_bot(root, "Bob")


def test_migrate_rolls_back_partial_moves(tmp_path, monkeypatch):
    root = tmp_path / "data"
    (root / "config").mkdir(parents=True)
    (root / "config/host.toml").write_text('assembly_file = "assembly.toml"\n', encoding="utf-8")
    (root / "framework").mkdir()
    (root / "framework/ctx.json").write_text("{}", encoding="utf-8")
    real_rename = Path.rename
    calls = 0

    def fail_second(source, target):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("模拟迁移失败")
        return real_rename(source, target)

    monkeypatch.setattr(Path, "rename", fail_second)
    with pytest.raises(OSError, match="模拟迁移失败"):
        migrate_legacy_bot(root, "Alice")
    assert (root / "config/host.toml").is_file()
    assert (root / "framework/ctx.json").read_text(encoding="utf-8") == "{}"
    assert [path.name for path in root.iterdir() if not path.name.startswith(".")] == ["config", "framework"]
    assert not list(root.glob(".bot-migrate-*"))


def test_list_bots_ignores_unrelated_directories(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    (root / "notes").mkdir()
    (root / "notes/readme.txt").write_text("不是 Bot", encoding="utf-8")
    (root / ".bot-create-leftover").mkdir()
    (root / ".bot-create-leftover/bot.toml").write_text("ignored", encoding="utf-8")
    assert list_bots(root) == ()


def test_migrate_keeps_other_bot_directories(tmp_path):
    root = tmp_path / "data"
    (root / "config").mkdir(parents=True)
    (root / "config/host.toml").write_text('assembly_file = "assembly.toml"\n', encoding="utf-8")
    bob = create_bot(root, "Bob", preset="simple", output=StringIO())
    migrated = migrate_legacy_bot(root, "Alice")
    assert bob.root.is_dir()
    assert (root / "config").exists() is False
    assert set(list_bots(root)) == {migrated, bob}


_KEPT = ("config/foo.log.toml", "namespaces/ns-org.log.data/state.sqlite", "namespaces/log/evidence.json")
_OMITTED = (
    ".env",
    "config/.env.local",
    "config/production.env",
    "config/debug.log.1",
    "framework/run.lock",
    "logs/run.txt",
)


@pytest.fixture
def backup_case(tmp_path, bot_home):
    alice = create_bot(tmp_path / "data", "Alice", preset="simple", output=StringIO())
    for name in (*_KEPT, *_OMITTED):
        path = alice.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode())
    for name in ("config/Z", "config/a/sub", "config/a-sub"):
        (alice.root / name).mkdir(parents=True)
    source = tmp_path / "backup"
    assert backup.backup_bot(alice.root.parent, alice.bot_id, source) == alice
    return alice, source, tmp_path / "restored"


def test_backup_roundtrip_order_and_precise_exclusions(backup_case):
    alice, source, target = backup_case
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["directories"] == sorted(manifest["directories"])
    assert set(_KEPT) <= manifest["files"].keys()
    restored = backup.restore_bot(target, source)
    assert load_bot(restored.root) == restored
    assert restored.bot_id == alice.bot_id and restored.display_name == alice.display_name
    for name, digest in manifest["files"].items():
        content = (restored.root / name).read_bytes()
        assert content == (alice.root / name).read_bytes() and hashlib.sha256(content).hexdigest() == digest
    assert (restored.root / "config/a/sub").is_dir()
    assert all(not (restored.root / name).exists() for name in _OMITTED)


@pytest.mark.parametrize("damage", ["checksum", "escape"])
def test_restore_rejects_corruption_before_writing(backup_case, damage):
    alice, source, target = backup_case
    if damage == "checksum":
        (source / alice.bot_id / _KEPT[0]).write_bytes(b"corrupt")
    else:
        path = source / "manifest.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["files"]["../../escaped"] = "0" * 64
        path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError):
        backup.restore_bot(target, source)
    assert not target.exists() and not (source.parent / "escaped").exists()
    assert (alice.root / _KEPT[0]).read_bytes() == _KEPT[0].encode()


def test_backup_restore_rejects_conflicts_and_nested_targets(backup_case):
    alice, source, target = backup_case
    with pytest.raises(FileExistsError):
        backup.backup_bot(alice.root.parent, alice.bot_id, source)
    with pytest.raises(FileExistsError):
        backup.restore_bot(alice.root.parent, source)
    with pytest.raises(ValueError):
        backup.backup_bot(alice.root.parent, "../escape", target)
    with pytest.raises(ValueError):
        backup.backup_bot(alice.root.parent, alice.bot_id, alice.root / "backup")
    with pytest.raises(ValueError):
        backup.restore_bot(source / "nested", source)
    other = create_bot(target, "aLiCe", preset="simple", output=StringIO())
    with pytest.raises(ValueError):
        backup.restore_bot(target, source)
    assert list_bots(target) == (other,)


@pytest.mark.parametrize("link_kind", ["hardlink", "symlink"])
def test_backup_restore_rejects_links(backup_case, link_kind):
    alice, source, target = backup_case
    external = source.parent / "external"
    external.write_bytes(b"private")
    for tree in (alice.root, source / alice.bot_id):
        link = tree / "config/link"
        try:
            os.link(external, link) if link_kind == "hardlink" else link.symlink_to(external)
        except OSError:
            pytest.skip("当前环境不允许创建链接")
    with pytest.raises(ValueError):
        backup.backup_bot(alice.root.parent, alice.bot_id, source.parent / "linked")
    with pytest.raises(ValueError):
        backup.restore_bot(target, source)
    assert not target.exists() and external.read_bytes() == b"private"


@pytest.mark.parametrize("operation", ["backup", "restore", "corrupt-copy"])
def test_atomic_failure_preserves_existing_data_and_cleans_staging(backup_case, monkeypatch, operation):
    alice, source, target = backup_case
    publish = backup._publish
    inodes = []

    def race(staging, destination):
        destination.mkdir()
        inodes.append(destination.stat().st_ino)
        publish(staging, destination)

    monkeypatch.setattr(backup, "_publish", race)
    if operation == "corrupt-copy":
        monkeypatch.setattr(backup.shutil, "copyfile", lambda src, dst, **kwargs: dst.write_bytes(b"bad"))
    with pytest.raises((OSError, ValueError)):
        if operation == "restore":
            backup.restore_bot(target, source)
        else:
            backup.backup_bot(alice.root.parent, alice.bot_id, target)
    published = target / alice.bot_id if operation == "restore" else target
    if operation == "corrupt-copy":
        assert not published.exists()
    else:
        assert published.stat().st_ino == inodes[0] and list(published.iterdir()) == []
    assert not list(source.parent.rglob(".bot-*-*"))
    assert (source / alice.bot_id / _KEPT[0]).read_bytes() == (alice.root / _KEPT[0]).read_bytes()
