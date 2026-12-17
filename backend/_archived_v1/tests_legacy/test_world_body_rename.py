"""Markdown 正文写回与重命名测试。"""
import os
import sys

import pytest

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


def _create(client, name="正文测试角色"):
    return client.post("/api/v2/entities", json={
        "name": name,
        "entity_type": "character",
        "public_attributes": {
            "race": "人族",
            "moral_spectrum": "中立",
            "faction": "天机阁",
            "scenery_description": "旧城墙下的潮湿巷道",
            "clothing_description": "洗得发白的短打",
            "item_description": "一把缺口短刀",
        },
    }).get_json()


def _split(text):
    lines = text.splitlines(keepends=True)
    assert lines[0].strip() == "---"
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "".join(lines[:index + 1]), "".join(lines[index + 1:])
    raise AssertionError("frontmatter 未闭合")


def _detail(client, entity_id):
    return client.get(f"/api/world/entity/{entity_id}").get_json()


def test_body_replace_append_and_hash_baseline(app_client, tmp_path):
    created = _create(app_client)
    entity_id = created["entity"]["entity_id"]
    path = tmp_path / "world" / created["markdown_path"]
    original = path.read_text(encoding="utf-8")
    prefix_before, _body_before = _split(original)

    detail = _detail(app_client, entity_id)
    assert detail["file"]["hash"]

    replaced = app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "# 正文测试角色\n\n第一段正文。\n",
        "expected_hash": detail["file"]["hash"],
        "mode": "replace",
    })
    assert replaced.status_code == 200
    payload = replaced.get_json()
    assert payload["entity_id"] == entity_id
    assert payload["path"] == created["markdown_path"]
    assert payload["mode"] == "replace"
    assert payload["hash"] != detail["file"]["hash"]
    assert len(payload["hash"]) == 64

    text = path.read_text(encoding="utf-8")
    prefix_after, body_after = _split(text)
    assert prefix_after == prefix_before
    assert body_after == "\n# 正文测试角色\n\n第一段正文。\n"
    assert _detail(app_client, entity_id)["file"]["hash"] == payload["hash"]

    appended = app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "第二段追加。\n",
        "expected_hash": payload["hash"],
        "mode": "append",
    })
    assert appended.status_code == 200
    text = path.read_text(encoding="utf-8")
    _prefix, body = _split(text)
    assert body.endswith("第一段正文。\n第二段追加。\n")
    assert prefix_after == _prefix


def test_body_stale_409_never_overwrites(app_client, tmp_path):
    created = _create(app_client)
    entity_id = created["entity"]["entity_id"]
    path = tmp_path / "world" / created["markdown_path"]

    detail = _detail(app_client, entity_id)
    first = app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "# 正文测试角色\n\n原始正文。\n",
        "expected_hash": detail["file"]["hash"],
        "mode": "replace",
    })
    assert first.status_code == 200
    stale_hash = first.get_json()["hash"]

    text = path.read_text(encoding="utf-8")
    prefix, _body = _split(text)
    external = prefix + "\n# 正文测试角色\n\n外部手工修改（不得被覆盖）。\n"
    path.write_text(external, encoding="utf-8")

    blocked = app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "# 正文测试角色\n\n接口写入（不应生效）。\n",
        "expected_hash": stale_hash,
        "mode": "replace",
    })
    assert blocked.status_code == 409
    payload = blocked.get_json()
    assert payload["code"] == "stale_write"
    assert payload["current_hash"] != stale_hash
    assert len(payload["current_hash"]) == 64
    assert payload["current_mtime"]
    assert payload["current_size"] == path.stat().st_size

    assert path.read_text(encoding="utf-8") == external
    assert "外部手工修改" in path.read_text(encoding="utf-8")
    assert "接口写入" not in path.read_text(encoding="utf-8")

    assert app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "无基线",
    }).status_code == 400


def test_body_preserves_bom_and_crlf(app_client, tmp_path):
    created = _create(app_client)
    entity_id = created["entity"]["entity_id"]
    path = tmp_path / "world" / created["markdown_path"]

    text = path.read_text(encoding="utf-8")
    crlf_text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    path.write_bytes(b"\xef\xbb\xbf" + crlf_text.encode("utf-8"))
    hash_with_bom = _detail(app_client, entity_id)["file"]["hash"]

    response = app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "# 正文测试角色\n\n新正文一。\n新正文二。\n",
        "expected_hash": hash_with_bom,
        "mode": "replace",
    })
    assert response.status_code == 200

    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in raw
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert "新正文一。".encode("utf-8") in raw
    assert _detail(app_client, entity_id)["file"]["hash"] == response.get_json()["hash"]


def test_body_rejects_sensitive_keys_and_bad_mode(app_client, tmp_path):
    created = _create(app_client)
    entity_id = created["entity"]["entity_id"]
    detail = _detail(app_client, entity_id)

    for content in ("entity_id: character:evil", "secrets: 真实身份是间谍", "identity_core: 核心"):
        response = app_client.put(f"/api/world/entity/{entity_id}/body", json={
            "content": content,
            "expected_hash": detail["file"]["hash"],
        })
        assert response.status_code == 400
        assert "敏感字段" in response.get_json()["error"]

    bad_mode = app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "正文",
        "expected_hash": detail["file"]["hash"],
        "mode": "prepend",
    })
    assert bad_mode.status_code == 400
    assert _detail(app_client, entity_id)["file"]["hash"] == detail["file"]["hash"]


def test_rename_keeps_entity_id_and_updates_metadata(app_client, tmp_path):
    created = _create(app_client, name="改名测试角色")
    entity_id = created["entity"]["entity_id"]
    old_rel = created["markdown_path"]
    old_path = tmp_path / "world" / old_rel
    frontmatter_before, _body = _split(old_path.read_text(encoding="utf-8"))
    assert f"entity_id: {entity_id.replace(':', '_')}" in frontmatter_before

    tree_before = app_client.get("/api/world/tree").get_json()
    assert _find_node(tree_before["root"], old_rel)["entity_id"] == entity_id

    renamed = app_client.post("/api/world/rename", json={
        "path": old_rel,
        "new_name": "沈见山",
    })
    assert renamed.status_code == 200
    payload = renamed.get_json()
    assert payload["source"] == old_rel
    assert payload["path"] == "characters/沈见山.md"
    assert payload["updated_entities"] == [entity_id]
    assert not old_path.exists()
    assert (tmp_path / "world" / "characters" / "沈见山.md").exists()

    detail = _detail(app_client, entity_id)
    assert detail["entity"]["entity_id"] == entity_id
    assert detail["file"]["path"] == "characters/沈见山.md"
    assert detail["file"]["exists"] is True
    frontmatter_after, _ = _split(
        (tmp_path / "world" / "characters" / "沈见山.md").read_text(encoding="utf-8")
    )
    assert frontmatter_after == frontmatter_before

    tree_after = app_client.get("/api/world/tree").get_json()
    assert _find_node(tree_after["root"], old_rel) is None
    node = _find_node(tree_after["root"], "characters/沈见山.md")
    assert node and node["entity_id"] == entity_id
    assert get_orchestrator()._entities.metadata_view(entity_id)["world_file"] == "characters/沈见山.md"


def test_rename_rejects_traversal_and_duplicates(app_client, tmp_path):
    first = _create(app_client, name="改名测试角色")
    old_rel = first["markdown_path"]
    existing = _create(app_client, name="已存在角色")["markdown_path"]

    assert app_client.post("/api/world/rename", json={
        "path": old_rel, "new_name": os.path.basename(existing)[:-3],
    }).status_code == 409
    assert app_client.post("/api/world/rename", json={
        "path": old_rel, "new_name": "../越界",
    }).status_code == 400
    assert app_client.post("/api/world/rename", json={
        "path": "../evil.md", "new_name": "ok",
    }).status_code == 400
    assert app_client.post("/api/world/rename", json={
        "path": old_rel, "new_name": r"C:\Windows\evil",
    }).status_code == 400
    (tmp_path / "world" / "characters" / "note.txt").write_text("x", encoding="utf-8")
    assert app_client.post("/api/world/rename", json={
        "path": "characters/note.txt", "new_name": "ok.md",
    }).status_code == 400
    assert app_client.post("/api/world/rename", json={
        "path": "characters/不存在.md", "new_name": "ok.md",
    }).status_code == 404

    assert (tmp_path / "world" / existing).exists()
    assert (tmp_path / "world" / old_rel).exists()


def test_body_and_rename_never_touch_event_chain_or_clock(app_client, tmp_path):
    created = _create(app_client)
    entity_id = created["entity"]["entity_id"]
    detail = _detail(app_client, entity_id)
    stack = get_orchestrator()
    tick_before = stack._events.scene_snapshot()["tick"]

    app_client.put(f"/api/world/entity/{entity_id}/body", json={
        "content": "# 正文测试角色\n\n只写正文。\n",
        "expected_hash": detail["file"]["hash"],
    })
    app_client.post("/api/world/rename", json={
        "path": created["markdown_path"], "new_name": "无事件角色",
    })

    assert stack._events.scene_snapshot()["tick"] == tick_before
    assert stack._events.list_events(limit=0) == []
    assert not (tmp_path / "data" / "events.jsonl").exists()


def _find_node(node, path):
    if node.get("path") == path:
        return node
    for child in node.get("children") or []:
        found = _find_node(child, path)
        if found is not None:
            return found
    return None
