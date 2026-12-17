"""宏观词汇解构与打开世界目录测试。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator import get_orchestrator, reset_orchestrator  # noqa: E402
from services.world_decompose import WorldDecomposeService  # noqa: E402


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


def test_decompose_returns_complete_structure(app_client):
    response = app_client.post("/api/world/decompose", json={
        "keyword": "犯罪",
        "entity_type": "faction",
        "use_llm": False,
        "depth": 2,
        "limit": 2,
    })
    assert response.status_code == 200
    payload = response.get_json()

    assert payload["keyword"] == "犯罪"
    assert payload["model"] == "rule"
    assert payload["degraded"] is False
    assert payload["degraded_reason"] is None
    assert payload["dry_run"] is True
    assert payload["persisted"] is False
    assert payload["definition"]
    assert payload["entity_type"] == "faction"

    assert len(payload["categories"]) >= 3
    assert all(item["name"] for item in payload["categories"])
    assert len(payload["severity_levels"]) >= 3
    assert all(item["level"] for item in payload["severity_levels"])
    assert len(payload["organization_logic"]) == 3  # depth + 1
    assert all(item["name"] and item["summary"] for item in payload["organization_logic"])

    assert len(payload["suggested_entities"]) == 2
    assert all(item["type"] == "faction" for item in payload["suggested_entities"])
    assert all(
        item["name"] and item["parent_hint"].startswith("factions/") and item["summary"]
        for item in payload["suggested_entities"]
    )


def test_decompose_generic_keyword_and_validation(app_client):
    generic = app_client.post("/api/world/decompose", json={
        "keyword": "潮汐",
        "use_llm": False,
    })
    assert generic.status_code == 200
    payload = generic.get_json()
    assert payload["definition"]
    assert payload["categories"]
    assert payload["suggested_entities"]
    assert payload["suggested_entities"][0]["parent_hint"].startswith("characters/潮汐")

    assert app_client.post("/api/world/decompose", json={"keyword": ""}).status_code == 400
    assert app_client.post("/api/world/decompose", json={"keyword": "x" * 41}).status_code == 400
    assert app_client.post("/api/world/decompose", json={
        "keyword": "犯罪", "entity_type": "item",
    }).status_code == 400
    assert app_client.post("/api/world/decompose", json={
        "keyword": "犯罪", "depth": 9,
    }).status_code == 400


def test_decompose_llm_failure_falls_back_to_rule(app_client):
    stack = get_orchestrator()
    stack._decompose = WorldDecomposeService(
        llm_client=lambda messages: "这不是 JSON"
    )
    response = app_client.post("/api/world/decompose", json={
        "keyword": "犯罪",
        "use_llm": True,
    })
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["model"] == "rule"
    assert payload["degraded"] is True
    assert "非法 JSON" in payload["degraded_reason"]
    assert payload["definition"]

    stack._decompose = WorldDecomposeService(
        llm_client=lambda messages: (_ for _ in ()).throw(RuntimeError("网络不可用"))
    )
    failed = app_client.post("/api/world/decompose", json={
        "keyword": "资源",
        "use_llm": True,
    })
    assert failed.status_code == 200
    payload = failed.get_json()
    assert payload["model"] == "rule"
    assert payload["degraded"] is True
    assert "异常" in payload["degraded_reason"]
    assert payload["definition"]


def test_decompose_llm_success_is_normalized(app_client):
    def fake_llm(messages):
        return json.dumps({
            "definition": "契约是把不确定的未来写进可执行条款的技术。",
            "categories": [{"name": "口头契约", "examples": ["承诺", "担保"]}],
            "severity_levels": [{"level": "轻微", "description": "可撤销"}],
            "organization_logic": [{"name": "见证人", "summary": "第三方把私下承诺变成公开约束。"}],
            "suggested_entities": [
                {"name": "见证人", "type": "character",
                 "parent_hint": "characters/契约", "summary": "负责记住条款的人。"},
            ],
        }, ensure_ascii=False)

    stack = get_orchestrator()
    stack._decompose = WorldDecomposeService(llm_client=fake_llm)
    response = app_client.post("/api/world/decompose", json={
        "keyword": "契约",
        "use_llm": True,
    })
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["model"] == "llm"
    assert payload["degraded"] is False
    assert payload["definition"].startswith("契约是把不确定")
    assert payload["suggested_entities"][0]["name"] == "见证人"


def test_open_folder_only_opens_directories_inside_world(app_client, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(os, "startfile", lambda path: opened.append(path), raising=False)

    ok = app_client.post("/api/world/open_folder", json={"path": "characters"})
    assert ok.status_code == 200
    payload = ok.get_json()
    assert payload["opened"] is True
    assert payload["path"] == "characters"
    assert opened and os.path.basename(opened[0]) == "characters"

    root = app_client.post("/api/world/open_folder", json={})
    assert root.status_code == 200
    assert root.get_json()["path"] == "."

    for bad_path in ("../evil", "/tmp", "C:\\Windows", "characters/../factions"):
        response = app_client.post("/api/world/open_folder", json={"path": bad_path})
        assert response.status_code == 400, bad_path
        assert ".." in response.get_json()["error"] or "相对" in response.get_json()["error"]

    (tmp_path / "world" / "characters" / "note.md").write_text("# 文件", encoding="utf-8")
    file_path = app_client.post("/api/world/open_folder", json={
        "path": "characters/note.md",
    })
    assert file_path.status_code == 400
    assert "目录" in file_path.get_json()["error"]

    missing = app_client.post("/api/world/open_folder", json={"path": "not-there"})
    assert missing.status_code == 404


def test_world_helpers_never_touch_event_chain_or_clock(app_client, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(os, "startfile", lambda path: opened.append(path), raising=False)
    stack = get_orchestrator()
    tick_before = stack._events.scene_snapshot()["tick"]

    app_client.post("/api/world/decompose", json={"keyword": "犯罪", "use_llm": False})
    app_client.post("/api/world/open_folder", json={"path": "factions"})

    assert stack._events.list_events(limit=0) == []
    assert stack._events.scene_snapshot()["tick"] == tick_before
    assert not (tmp_path / "data" / "events.jsonl").exists()
    assert list((tmp_path / "world").rglob("*.md")) == []
    assert stack._entities.public_views()  # 种子实体存在，但没有新增档案
    assert opened
