"""parse_text 预览模式（dry_run）测试。"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator import get_orchestrator, reset_orchestrator  # noqa: E402


PREVIEW_MD = """# 试炼者

## 类型
角色

## 属性
- 身份: 边防巡夜人
- 驻地: 北门哨所

## 关系
- 未登记势力 | 敌对 | 拒绝承认其通行凭证
"""


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    from flask import Flask

    from routes.import_routes import import_bp
    from routes.state_v2_routes import state_v2_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "world"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(state_v2_bp, url_prefix="/api")
    app.register_blueprint(import_bp, url_prefix="/api")
    try:
        yield app.test_client()
    finally:
        reset_orchestrator()


def _snapshot(tmp_path):
    data = tmp_path / "data"
    files = {}
    for name in ("entities.json", "relations.jsonl", "import_ledger.jsonl"):
        path = data / name
        if path.exists():
            stat = path.stat()
            files[name] = (stat.st_size, stat.st_mtime_ns)
        else:
            files[name] = None

    world = tmp_path / "world"
    world_files = []
    if world.exists():
        for path in sorted(world.rglob("*")):
            if path.is_file():
                stat = path.stat()
                world_files.append((str(path.relative_to(world)), stat.st_size, stat.st_mtime_ns))
    return {"files": files, "world_files": world_files}


def _shape(value):
    if isinstance(value, dict):
        return {key: _shape(child) for key, child in value.items() if key != "created_at"}
    if isinstance(value, list):
        return [_shape(child) for child in value]
    return type(value).__name__


def test_dry_run_returns_full_preview_without_any_write(app_client, tmp_path):
    stack = get_orchestrator()
    before = _snapshot(tmp_path)

    response = app_client.post("/api/import/parse_text", json={
        "files": [{"name": "preview.md", "content": PREVIEW_MD}],
        "use_llm": False,
        "dry_run": True,
    })
    assert response.status_code == 200
    payload = response.get_json()

    assert payload["dry_run"] is True
    assert payload["persisted"] is False
    assert set(payload.keys()) == {
        "imported", "skipped", "issues", "items", "parse_mode", "dry_run", "persisted",
    }
    assert payload["imported"]["entities"] == 1
    assert payload["imported"]["relations"] == 1

    entity = payload["items"]["entities"][0]
    assert entity["name"] == "试炼者"
    assert entity["import_action"] == "created"
    assert entity["source_anchor"]["file"] == "preview.md"
    assert entity["public_attributes"]["身份"] == "边防巡夜人"

    relation = payload["items"]["relations"][0]
    assert relation["target_entity_id"] is None
    assert relation["target_name"] == "未登记势力"
    assert relation["type"] == "敌对"
    assert any(issue["code"] == "relation_target_unresolved" for issue in payload["issues"])

    after = _snapshot(tmp_path)
    assert after == before
    assert after["files"]["entities.json"] is not None
    assert after["files"]["relations.jsonl"] is None
    assert after["files"]["import_ledger.jsonl"] is None
    assert after["world_files"] == []

    assert stack._entities.public_views()
    assert stack._relations.list_relations(limit=1)["total"] == 0


def test_dry_run_and_real_import_share_response_shape(app_client, tmp_path):
    dry = app_client.post("/api/import/parse_text", json={
        "files": [{"name": "preview.md", "content": PREVIEW_MD}],
        "use_llm": False,
        "dry_run": True,
    }).get_json()

    real = app_client.post("/api/import/parse_text", json={
        "files": [{"name": "preview.md", "content": PREVIEW_MD}],
        "use_llm": False,
    }).get_json()

    assert dry["dry_run"] is True and dry["persisted"] is False
    assert real["dry_run"] is False and real["persisted"] is True
    assert _shape(dry) == _shape(real)
    assert dry["imported"] == real["imported"]
    assert dry["skipped"] == real["skipped"]
    assert dry["parse_mode"] == real["parse_mode"]

    dry_entity = dry["items"]["entities"][0]
    real_entity = real["items"]["entities"][0]
    assert dry_entity["entity_id"] == real_entity["entity_id"]
    assert dry_entity["import_action"] == real_entity["import_action"]
    assert dry_entity["public_attributes"] == real_entity["public_attributes"]

    dry_relation = dry["items"]["relations"][0]
    real_relation = real["items"]["relations"][0]
    assert dry_relation["relation_id"] == real_relation["relation_id"]
    assert dry_relation["target_name"] == real_relation["target_name"]
    assert dry_relation["target_entity_id"] is None
    assert real_relation["target_entity_id"] is None

    assert (tmp_path / "data" / "import_ledger.jsonl").exists()
    reset_orchestrator()


def test_dry_run_rejects_invalid_payload_without_writing(app_client, tmp_path):
    get_orchestrator()
    before = _snapshot(tmp_path)
    response = app_client.post("/api/import/parse_text", json={
        "files": [{"name": "bad.md", "content": "# " + "字" * 20000}],
        "dry_run": True,
    })
    assert response.status_code == 413
    assert _snapshot(tmp_path) == before
