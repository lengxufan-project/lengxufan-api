"""剧情大纲导出接口测试：内容分段、排序、limit、只读、404、JSON。"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import VirtualBeingOrchestrator  # noqa: E402


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "export_outline"
    base.mkdir()
    orchestrator = VirtualBeingOrchestrator(
        entities=EntityService(JsonEntityRepository(str(base / "entities.json"))),
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=EventService(JsonlEventRepository(
            str(base / "events.jsonl"),
            str(base / "scene.json"),
        )),
        memory=MemoryService(JsonMemoryRepository(str(base / "memories.json"))),
    )
    orchestrator.seed_defaults()
    return SimpleNamespace(base=base, orchestrator=orchestrator)


def _chat(stack, message, reply):
    return stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message=message,
        reply_engine=lambda context: reply,
    )


def test_markdown_has_sections_and_events_in_narrative_order(stack):
    _chat(stack, "第一句话。", "【冷旭帆】第一句回复。")
    _chat(stack, "第二句话。", "【冷旭帆】第二句回复。")

    result = stack.orchestrator.novel_outline(
        char_id="lengxufan",
        user_id="demo",
        thread_id="main",
        limit=3,
    )
    markdown = result["markdown"]

    assert "## 当前场景" in markdown
    assert "## 人物近况" in markdown
    assert "## 最近事件" in markdown
    assert "## 推进中的线索" in markdown
    assert "- 地点：307室" in markdown
    assert "冷旭帆" in markdown

    # 最近 3 条：AI1、User2、AI2；按 event_time 正序。
    first = markdown.index("第一句回复")
    second = markdown.index("第二句话")
    third = markdown.index("第二句回复")
    assert first < second < third
    assert "[AI]" in markdown
    assert "[User]" in markdown
    assert "[User] " in markdown and "第二句话" in markdown

    # 不得额外拼接实体秘密字段。
    for forbidden in ("secrets", "identity_core", "real_name"):
        assert forbidden not in markdown


def test_limit_works_and_json_meta_matches_markdown(stack):
    _chat(stack, "第一句话。", "【冷旭帆】第一句回复。")
    _chat(stack, "第二句话。", "【冷旭帆】第二句回复。")

    result = stack.orchestrator.novel_outline(
        char_id="lengxufan",
        user_id="demo",
        limit=2,
    )
    markdown = result["markdown"]
    meta = result["meta"]
    assert meta["event_count"] == 2
    assert meta["char_count"] == len(markdown)
    assert meta["tick"] > 0
    assert meta["generated_at"]


def test_export_is_read_only(stack):
    _chat(stack, "第一句话。", "【冷旭帆】第一句回复。")
    scene_before = stack.orchestrator._events.scene_snapshot()
    events_before = stack.orchestrator._events.list_events(limit=0)

    stack.orchestrator.novel_outline(char_id="lengxufan", user_id="demo")

    scene_after = stack.orchestrator._events.scene_snapshot()
    events_after = stack.orchestrator._events.list_events(limit=0)
    assert scene_before["tick"] == scene_after["tick"]
    assert scene_before["narrative_time"] == scene_after["narrative_time"]
    assert len(events_before) == len(events_after)


def test_empty_events_show_placeholder(stack):
    result = stack.orchestrator.novel_outline(char_id="lengxufan", user_id="demo")
    assert "## 最近事件" in result["markdown"]
    assert "暂无记录" in result["markdown"]


def test_route_headers_markdown_and_json(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.chat_v2_routes import chat_v2_bp
    from routes.export_routes import export_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "export_route"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(chat_v2_bp, url_prefix="/api")
    app.register_blueprint(export_bp, url_prefix="/api")

    try:
        client = app.test_client()
        assert client.post("/api/v2/chat", json={
            "message": "我是陆华望。",
            "char_id": "lengxufan",
            "user_id": "demo",
            "use_llm": False,
        }).status_code == 200

        response = client.get(
            "/api/export/novel_outline?char_id=lengxufan&user_id=demo&thread_id=main&limit=20"
        )
        assert response.status_code == 200
        assert response.content_type.startswith("text/markdown")
        assert 'inline; filename="novel_outline_lengxufan.md"' in response.headers["Content-Disposition"]
        body = response.get_data(as_text=True)
        assert "## 当前场景" in body
        assert "[User]" in body and "[AI]" in body

        payload = client.get(
            "/api/export/novel_outline?char_id=lengxufan&user_id=demo&format=json"
        ).get_json()
        assert payload["tick"] >= 1
        assert payload["event_count"] >= 1
        assert payload["generated_at"]
        assert payload["char_count"] == len(payload["markdown"])
        assert "## 当前场景" in payload["markdown"]
    finally:
        reset_orchestrator()


def test_route_validation_and_404(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.export_routes import export_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "export_404"))
    reset_orchestrator()
    app = Flask(__name__)
    app.register_blueprint(export_bp, url_prefix="/api")

    try:
        client = app.test_client()
        missing_char = client.get("/api/export/novel_outline?char_id=nobody")
        assert missing_char.status_code == 404

        missing_user = client.get(
            "/api/export/novel_outline?char_id=lengxufan&user_id=nobody"
        )
        assert missing_user.status_code == 404

        assert client.get("/api/export/novel_outline?limit=0").status_code == 400
        assert client.get("/api/export/novel_outline?limit=101").status_code == 400
        assert client.get("/api/export/novel_outline?limit=abc").status_code == 400
        assert client.get("/api/export/novel_outline?format=xml").status_code == 400
    finally:
        reset_orchestrator()
