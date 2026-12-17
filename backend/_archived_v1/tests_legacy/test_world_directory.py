"""世界目录写盘、反向扫描、文件树与目录操作测试（YAML frontmatter）。"""
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest
import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator import get_orchestrator, reset_orchestrator  # noqa: E402


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    from flask import Flask

    from routes.state_v2_routes import state_v2_bp
    from routes.world_routes import world_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "world"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(state_v2_bp, url_prefix="/api")
    app.register_blueprint(world_bp, url_prefix="/api")
    try:
        yield app.test_client()
    finally:
        reset_orchestrator()


def _create(client, name="写盘测试角色", attrs=None, entity_type="character"):
    return client.post("/api/v2/entities", json={
        "name": name,
        "entity_type": entity_type,
        "public_attributes": attrs or {
            "race": "人族",
            "moral_spectrum": "中立",
            "faction": "天机阁",
            "scenery_description": "旧城墙下的潮湿巷道",
            "clothing_description": "洗得发白的短打",
            "item_description": "一把缺口短刀",
        },
    })


def _split(text):
    lines = text.splitlines(keepends=True)
    assert lines[0].strip() == "---"
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "".join(lines[1:index]), "".join(lines[index + 1:])
    raise AssertionError("frontmatter 未闭合")


def _walk(node, prefix=""):
    """把树拍平成 {相对路径: 节点}，便于断言。"""
    found = {node["path"]: node}
    for child in node.get("children") or []:
        found.update(_walk(child, prefix))
    return found


def test_world_config_and_directory_validation(app_client, tmp_path):
    config = app_client.get("/api/world/config").get_json()
    assert config["world_dir"] == os.path.abspath(str(tmp_path / "world"))
    assert config["exists"] is True
    assert config["writable"] is True
    assert config["file_counts"] == {"characters": 0, "factions": 0, "scenes": 0}
    assert (tmp_path / "world" / "characters").is_dir()
    assert (tmp_path / "world" / "factions").is_dir()
    assert (tmp_path / "world" / "scenes").is_dir()

    assert app_client.post("/api/world/config", json={"world_dir": "relative/path"}).status_code == 400
    assert app_client.post("/api/world/config", json={"world_dir": str(tmp_path / "x" / ".." / "y")}).status_code == 400
    assert app_client.post("/api/world/config", json={"world_dir": ""}).status_code == 400

    new_dir = tmp_path / "new_world"
    updated = app_client.post("/api/world/config", json={"world_dir": str(new_dir)})
    assert updated.status_code == 200
    payload = updated.get_json()
    assert payload["exists"] is True and payload["writable"] is True
    assert (new_dir / "characters").is_dir()


def test_create_writes_frontmatter_and_body_is_byte_preserved(app_client, tmp_path):
    created = _create(app_client)
    assert created.status_code == 200
    payload = created.get_json()
    entity_id = payload["entity"]["entity_id"]
    rel_path = payload["markdown_path"]
    assert rel_path == "characters/character_写盘测试角色.md"
    path = tmp_path / "world" / rel_path

    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    frontmatter = yaml.safe_load(_split(text)[0])
    assert frontmatter["entity_id"] == "character_写盘测试角色"
    assert frontmatter["race"] == "人族"
    assert frontmatter["moral_spectrum"] == "中立"
    assert frontmatter["faction"] == "天机阁"
    assert frontmatter["scenery_description"] == "旧城墙下的潮湿巷道"
    assert frontmatter["clothing_description"] == "洗得发白的短打"
    assert frontmatter["item_description"] == "一把缺口短刀"
    assert _split(text)[1].startswith("\n# 写盘测试角色\n")

    with open(path, "a", encoding="utf-8") as f:
        f.write("掌柜手写的正文，句子里有\n包含换行的自由文本，系统必须原样保留。\n")
    _fm, body_before = _split(path.read_text(encoding="utf-8"))

    updated = app_client.put(f"/api/v2/entities/{entity_id}", json={
        "public_attributes": {"moral_spectrum": "守序", "scenery_description": "翻修后的钟楼"},
    })
    assert updated.status_code == 200
    _fm, body_after = _split(path.read_text(encoding="utf-8"))
    assert body_after == body_before
    frontmatter = yaml.safe_load(_split(path.read_text(encoding="utf-8"))[0])
    assert frontmatter["moral_spectrum"] == "守序"
    assert frontmatter["scenery_description"] == "翻修后的钟楼"
    assert frontmatter["race"] == "人族"


def test_newline_and_control_chars_are_rejected(app_client):
    bad = app_client.post("/api/v2/entities", json={
        "name": "换行角色",
        "entity_type": "character",
        "public_attributes": {"scenery_description": "第一行\n第二行"},
    })
    assert bad.status_code == 400
    assert "换行" in bad.get_json()["error"]

    control = app_client.post("/api/v2/entities", json={
        "name": "控制符角色",
        "entity_type": "character",
        "public_attributes": {"race": "人族\x07"},
    })
    assert control.status_code == 400
    assert "控制字符" in control.get_json()["error"]


def test_rescan_incremental_hash_backfill_and_full(app_client, tmp_path):
    _create(app_client)
    path = tmp_path / "world" / "characters" / "character_写盘测试角色.md"

    first = app_client.post("/api/world/rescan", json={}).get_json()
    assert first["scanned"] == 1
    assert first["unchanged"] == 1
    assert first["added"] == 0 and first["updated"] == 0

    stat = os.stat(path)
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    touched = app_client.post("/api/world/rescan", json={}).get_json()
    assert touched["updated"] == 1
    assert touched["unchanged"] == 0
    assert touched["conflicts"] == []
    metadata = get_orchestrator()._entities.metadata_view("character:写盘测试角色")
    assert metadata["world_mtime"] == os.stat(path).st_mtime_ns

    forced = app_client.post("/api/world/rescan", json={"full": True}).get_json()
    assert forced["updated"] == 1
    assert forced["unchanged"] == 0

    assert first["elapsed_ms"] >= 0
    assert first["db_path"].endswith("entities.json")


def test_rescan_conflict_and_deleted_file_semantics(app_client, tmp_path):
    _create(app_client)
    path = tmp_path / "world" / "characters" / "character_写盘测试角色.md"

    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("moral_spectrum: 中立", "moral_spectrum: 混沌"), encoding="utf-8")
    result = app_client.post("/api/world/rescan", json={}).get_json()
    assert result["updated"] == 1
    conflicts = {item["field"]: item for item in result["conflicts"]}
    assert conflicts["moral_spectrum"]["old_value"] == "中立"
    assert conflicts["moral_spectrum"]["new_value"] == "混沌"
    assert conflicts["moral_spectrum"]["file"].endswith("character_写盘测试角色.md")

    listed = app_client.get("/api/v2/entities?q=写盘测试").get_json()
    assert listed["items"][0]["public_attributes"]["moral_spectrum"] == "混沌"

    path.unlink()
    deleted = app_client.post("/api/world/rescan", json={}).get_json()
    assert deleted["updated"] == 1
    metadata = get_orchestrator()._entities.metadata_view("character:写盘测试角色")
    assert metadata["source_missing"] is True
    assert get_orchestrator()._entities.has_entity("character:写盘测试角色") is True


def test_rescan_skips_bad_yaml_without_overwriting(app_client, tmp_path):
    _create(app_client)
    broken = tmp_path / "world" / "characters" / "broken_file.md"
    broken_text = "---\nname: [未闭合\n---\n# 坏档案\n"
    broken.write_text(broken_text, encoding="utf-8")

    extra = tmp_path / "world" / "characters" / "character_反扫新增.md"
    extra.write_text(
        "---\nentity_id: character_反扫新增\nentity_type: character\nname: 反扫新增\nrace: 妖族\n---\n\n"
        "# 反扫新增\n\n手写正文。\n",
        encoding="utf-8",
    )

    result = app_client.post("/api/world/rescan", json={}).get_json()
    assert result["added"] == 1
    assert result["scanned"] == 3
    assert any(item["file"].endswith("broken_file.md") for item in result["skipped"])
    assert broken.read_text(encoding="utf-8") == broken_text
    assert get_orchestrator()._entities.has_entity("character:反扫新增")


def test_tree_is_a_disk_projection(app_client, tmp_path):
    _create(app_client)
    tree = app_client.get("/api/world/tree").get_json()
    nodes = _walk(tree["root"])
    assert "characters" in nodes
    assert "characters/character_写盘测试角色.md" in nodes
    file_node = nodes["characters/character_写盘测试角色.md"]
    assert file_node["type"] == "file"
    assert file_node["entity_id"] == "character:写盘测试角色"
    assert file_node["display_name"] == "写盘测试角色"
    assert file_node["source_missing"] is False
    assert tree["counts"]["files"] == 1
    assert tree["counts"]["dirs"] >= 3

    created = app_client.post("/api/world/mkdir", json={"path": "势力"})
    assert created.status_code == 200
    tree = app_client.get("/api/world/tree").get_json()
    assert "势力" in _walk(tree["root"])

    again = app_client.post("/api/world/mkdir", json={"path": "势力"})
    assert again.status_code == 409


def test_move_updates_faction_path_and_keeps_entity_id(app_client, tmp_path):
    created = _create(app_client).get_json()
    entity_id = created["entity"]["entity_id"]

    assert app_client.post("/api/world/mkdir", json={"path": "势力/学院"}).status_code == 200
    moved = app_client.post("/api/world/move", json={
        "source": "characters/character_写盘测试角色.md",
        "target_dir": "势力/学院",
    })
    assert moved.status_code == 200
    payload = moved.get_json()
    assert payload["path"] == "势力/学院/character_写盘测试角色.md"
    assert entity_id in payload["updated_entities"]

    detail = app_client.get(f"/api/world/entity/{entity_id}").get_json()
    assert detail["entity"]["entity_id"] == entity_id
    assert detail["entity"]["public_attributes"]["faction_path"] == "势力/学院"
    assert detail["file"]["path"] == "势力/学院/character_写盘测试角色.md"

    text = (tmp_path / "world" / payload["path"]).read_text(encoding="utf-8")
    frontmatter = yaml.safe_load(_split(text)[0])
    assert frontmatter["entity_id"] == "character_写盘测试角色"
    assert frontmatter["faction_path"] == "势力/学院"

    tree = app_client.get("/api/world/tree").get_json()
    nodes = _walk(tree["root"])
    assert "势力/学院/character_写盘测试角色.md" in nodes
    assert "characters/character_写盘测试角色.md" not in nodes


def test_delete_marks_source_missing_and_requires_recursive(app_client, tmp_path):
    created = _create(app_client).get_json()
    entity_id = created["entity"]["entity_id"]

    deleted = app_client.post("/api/world/delete", json={
        "path": "characters/character_写盘测试角色.md",
    })
    assert deleted.status_code == 200
    assert deleted.get_json()["marked_source_missing"] == [entity_id]

    detail = app_client.get(f"/api/world/entity/{entity_id}").get_json()
    assert detail["source_missing"] is True
    assert detail["file"]["exists"] is False
    assert get_orchestrator()._entities.has_entity(entity_id) is True

    assert app_client.post("/api/world/mkdir", json={"path": "空目录"}).status_code == 200
    blocked = app_client.post("/api/world/delete", json={"path": "空目录"})
    assert blocked.status_code == 400
    assert "recursive" in blocked.get_json()["error"]
    assert app_client.post(
        "/api/world/delete", json={"path": "空目录", "recursive": True}
    ).status_code == 200


def test_path_traversal_and_conflicts_are_rejected(app_client, tmp_path):
    assert app_client.post("/api/world/mkdir", json={"path": "../evil"}).status_code == 400
    assert app_client.post("/api/world/mkdir", json={"path": "/abs"}).status_code == 400
    assert app_client.post("/api/world/move", json={
        "source": "characters/character_写盘测试角色.md", "target_dir": "..",
    }).status_code in (400, 404)
    assert app_client.post("/api/world/delete", json={"path": ".."}).status_code == 400

    _create(app_client)
    assert app_client.post("/api/world/mkdir", json={"path": "势力"}).status_code == 200
    blocked = app_client.post("/api/world/move", json={
        "source": "characters/character_写盘测试角色.md",
        "target_dir": "characters",
    })
    assert blocked.status_code == 409


def test_entity_detail_and_changes(app_client, tmp_path):
    created = _create(app_client).get_json()
    entity_id = created["entity"]["entity_id"]

    detail = app_client.get(f"/api/world/entity/{entity_id}").get_json()
    assert detail["entity"]["visual"] == {
        "scenery_description": "旧城墙下的潮湿巷道",
        "clothing_description": "洗得发白的短打",
        "item_description": "一把缺口短刀",
    }
    assert detail["file"]["exists"] is True
    assert detail["file"]["path"] == created["markdown_path"]
    assert len(detail["file"]["hash"]) == 64
    assert detail["source"] == "file"
    assert detail["relations"] == []

    since = str((datetime.now(timezone.utc) - timedelta(seconds=10)).timestamp())
    changed = app_client.get(f"/api/world/changes?since={since}").get_json()
    assert changed["count"] == 1
    assert changed["changed"][0]["path"] == created["markdown_path"]

    future = str((datetime.now(timezone.utc) + timedelta(seconds=10)).timestamp())
    empty = app_client.get(f"/api/world/changes?since={future}").get_json()
    assert empty["count"] == 0

    assert app_client.get("/api/world/changes?since=not-a-time").status_code == 400


def test_rescan_and_file_ops_never_touch_event_chain_or_clock(app_client, tmp_path):
    _create(app_client)
    path = tmp_path / "world" / "characters" / "character_写盘测试角色.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("race: 人族", "race: 翼族"), encoding="utf-8")
    app_client.post("/api/world/mkdir", json={"path": "势力"})
    app_client.post("/api/world/move", json={
        "source": "characters/character_写盘测试角色.md", "target_dir": "势力",
    })

    stack = get_orchestrator()
    tick_before = stack._events.scene_snapshot()["tick"]
    app_client.post("/api/world/rescan", json={"full": True})
    assert stack._events.list_events(limit=0) == []
    assert stack._events.scene_snapshot()["tick"] == tick_before
    assert not (tmp_path / "data" / "events.jsonl").exists()
