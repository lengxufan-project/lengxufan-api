"""v2 后端新增能力测试：状态快照、场景状态机、主线控制与能力档位。

这些用例只覆盖新增行为，既有 v2 架构/秘密拦截用例保持不变。
"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, IdentityCore, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository, SceneState  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import OrchestrationError, VirtualBeingOrchestrator  # noqa: E402


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "v2_features"
    base.mkdir()
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"),
        str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=memory,
    )
    orchestrator.seed_defaults()
    return SimpleNamespace(
        base=base,
        entities=entities,
        events=events,
        memory=memory,
        orchestrator=orchestrator,
    )


def _post_chat(client, **overrides):
    payload = {
        "message": "你好。",
        "char_id": "lengxufan",
        "user_id": "demo",
        "use_llm": False,
    }
    payload.update(overrides)
    return client.post("/api/v2/chat", json=payload)


# ---- 任务 1：GET /api/v2/state ----


def test_state_view_is_read_only_and_has_required_fields(stack):
    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我是陆华望，你还记得我吗？",
    )
    scene_before = stack.events.scene_snapshot()
    events_before = stack.events.list_events(limit=0)

    snapshot = stack.orchestrator.state_view(char_id="lengxufan", user_id="demo")

    scene_after = stack.events.scene_snapshot()
    events_after = stack.events.list_events(limit=0)
    assert scene_before["tick"] == scene_after["tick"]
    assert scene_before["narrative_time"] == scene_after["narrative_time"]
    # handle_chat 每轮至少追加 user + ai 两条；同场景有第三方在场时，co_presence 会为
    # user 消息与 char reply 各追加一条 scene_overheard（最多 2 条），还可能有
    # world_tick / user_lore_claim 系统事件。
    assert len(events_before) == len(events_after) >= 2
    assert len(events_after) <= 6  # user + ai + world_tick + 2x scene_overheard + user_lore_claim(optional)

    assert snapshot["version"] == "v2"
    assert snapshot["character"]["entity_id"] == "character:lengxufan"
    assert snapshot["user"]["entity_id"] == "user:demo"
    assert snapshot["cognition_snapshot"]["subject_id"] == "user:demo"
    assert set(snapshot["cognition_snapshot"]) >= {
        "active_beliefs", "misconceptions", "private_note_count",
    }
    assert snapshot["cognition_snapshot"]["active_beliefs"]
    assert snapshot["scene_state"]["tick"] == scene_before["tick"]
    assert snapshot["scene_state"]["mainline_thread"]

    # 最近 5 条、最新在前，且带归属/双时态字段。
    # handle_chat 可能追加 world_tick / user_lore_claim 等 system 事件；
    # knowledge_network_backward / reflection 依赖 ai_event，可能紧接 ai 之后追加，
    # 所以只要求「最新一条对话事件(user/ai)是 ai」，并要求存在 user。
    initiator_kinds = [item["initiator_kind"] for item in snapshot["recent_events"]]
    dialogue_kinds = [kind for kind in initiator_kinds if kind in ("user", "ai")]
    assert dialogue_kinds and dialogue_kinds[0] == "ai"
    assert "user" in dialogue_kinds
    for item in snapshot["recent_events"]:
        assert set(item) >= {
            "initiator", "initiator_kind", "event_time", "record_time",
            "action", "ownership", "sealed",
        }

    dumped = json.dumps(snapshot, ensure_ascii=False)
    assert '"secrets":' not in dumped
    assert '"identity_core":' not in dumped
    assert '"real_name":' not in dumped
    # Phase 11A：user:demo 已解绑陆华望；其 secret 文本不应泄露到公开快照。
    # （冷旭帆 persona 公开提及「陆华望」是合法公开信息，不再作为泄露拦截。）
    assert "真实身份与队内锚点关系尚未登记" not in dumped


def test_state_view_recent_events_limit_five_and_thread_filter(stack):
    for index in range(3):
        stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message=f"第{index}句话。",
            thread_id="thread_a",
        )
    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="另一条线。",
        thread_id="thread_b",
    )

    snapshot = stack.orchestrator.state_view(char_id="lengxufan", thread_id="thread_a")
    assert len(snapshot["recent_events"]) == 5
    assert {item["thread_id"] for item in snapshot["recent_events"]} == {"thread_a"}


def test_flask_v2_state_endpoint(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.chat_v2_routes import chat_v2_bp
    from routes.state_v2_routes import state_v2_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "route_state"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(chat_v2_bp, url_prefix="/api")
    app.register_blueprint(state_v2_bp, url_prefix="/api")

    try:
        client = app.test_client()
        assert _post_chat(client, message="我叫小明。").status_code == 200

        response = client.get("/api/v2/state?char_id=lengxufan&user_id=demo")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["version"] == "v2"
        assert payload["cognition_snapshot"]["active_beliefs"]
        _recent = payload["recent_events"]
        _dialogue = [e for e in _recent if e["initiator_kind"] in ("user", "ai")]
        assert _dialogue and _dialogue[0]["initiator_kind"] == "ai"
        assert payload["scene_state"]["tick"] >= 1

        missing = client.get("/api/v2/state?char_id=lengxufan&user_id=nobody")
        assert missing.status_code == 404
        assert "用户实体不存在" in missing.get_json()["error"]

        missing_char = client.get("/api/v2/state?char_id=nobody")
        assert missing_char.status_code == 404
    finally:
        reset_orchestrator()


# ---- 任务 2：场景状态机 ----


def test_scene_moves_only_on_explicit_intent_and_persists(stack):
    first = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="你好。",
    )
    assert first["scene"]["location"] == "307室"
    present_names = {item["name"] for item in first["scene"]["present_entities"]}
    assert present_names == {"冷旭帆", "来访者"}
    assert first["scene"]["info_channels"]
    assert first["trace"][1]["moved"] is False

    moved = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去吃饭吧。",
    )
    assert moved["scene"]["location"] == "食堂"
    assert moved["trace"][1]["moved"] is True
    assert any("食堂" in item for item in moved["scene"]["info_channels"])

    stayed = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="今天天气不错。",
    )
    assert stayed["scene"]["location"] == "食堂"
    assert stayed["trace"][1]["moved"] is False

    # 场景字段已持久化到 scene.json，重新加载仍然存在。
    reloaded = JsonlEventRepository(
        str(stack.base / "events.jsonl"),
        str(stack.base / "scene.json"),
    ).load_scene()
    assert reloaded.location == "食堂"
    assert reloaded.present_entities
    assert reloaded.info_channels


def test_scene_state_backward_compatible_without_new_fields():
    legacy = {
        "scene_id": "default",
        "location": "307室",
        "narrative_time": "2026-09-01T08:30:00",
        "tick": 30,
        "event_count": 10,
        "last_event_id": "evt_legacy",
        "mainline_thread": "main",
    }
    scene = SceneState.from_dict(legacy)
    assert scene.present_entities == []
    assert scene.info_channels == []
    assert scene.location == "307室"


def test_prompt_builder_injects_scene_present_entities_and_channels(stack):
    from services.prompt_builder import build_v2_system_prompt

    captured = {}

    def capture_engine(context):
        captured.update(context)
        return "【冷旭帆看你一眼】……嗯。"

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去医务室。",
        reply_engine=capture_engine,
    )

    scene = captured["scene"]
    assert scene["location"] == "医务室"
    assert scene["present_entities"]
    assert any("医务室" in item for item in scene["info_channels"])

    prompt = build_v2_system_prompt(captured)
    assert "地点：医务室" in prompt
    assert "【在场者】" in prompt and "冷旭帆" in prompt
    assert "可获取信息" in prompt and "病历" in prompt


# ---- 任务 3：事件主线控制 ----


def test_new_task_creates_mainline_thread_and_events_follow_it(stack):
    started = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去吃饭吧。",
    )
    mainline_thread = started["scene"]["mainline_thread"]
    assert mainline_thread.startswith("thread_")
    assert started["scene"]["mainline_status"] == "active"
    assert "吃饭" in started["scene"]["mainline_goal"]
    assert started["events"]["user"]["thread_id"] == mainline_thread
    assert started["events"]["ai"]["thread_id"] == mainline_thread

    continued = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="今天有什么吃的？",
    )
    assert continued["scene"]["mainline_thread"] == mainline_thread
    assert continued["scene"]["mainline_turns"] == 1
    assert continued["events"]["user"]["thread_id"] == mainline_thread

    # 完成这一轮事件仍落在原主线，随后主线回到 main，不会锁死。
    completed = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="到了。",
    )
    assert completed["events"]["user"]["thread_id"] == mainline_thread
    assert completed["scene"]["mainline_status"] == "completed"
    assert completed["scene"]["mainline_thread"] == "main"


def test_new_task_supersedes_previous_mainline(stack):
    first = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去车里。",
    )
    first_thread = first["scene"]["mainline_thread"]

    second = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去办事。",
    )
    second_thread = second["scene"]["mainline_thread"]
    assert second_thread.startswith("thread_")
    assert second_thread != first_thread
    assert second["scene"]["mainline_status"] == "active"
    assert second["scene"]["mainline_turns"] == 0


def test_mainline_expires_after_max_turns(stack):
    from events.mainline_rules import MAX_MAINLINE_TURNS

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去医务室。",
    )
    for _ in range(MAX_MAINLINE_TURNS):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="随便说说。",
        )
    assert result["scene"]["mainline_status"] == "completed"
    assert result["scene"]["mainline_thread"] == "main"


def test_prompt_injects_mainline_and_completion_criteria(stack):
    from services.prompt_builder import build_v2_system_prompt

    captured = {}

    def capture_engine(context):
        captured.update(context)
        return "【冷旭帆跟上你】……走。"

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去吃饭吧。",
        reply_engine=capture_engine,
    )
    prompt = build_v2_system_prompt(captured)
    assert "【当前主线】" in prompt
    assert "吃饭" in prompt
    assert captured["scene"]["mainline_thread"] in prompt
    assert "完成判据" in prompt


def test_state_view_exposes_mainline_fields(stack):
    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我们去吃饭吧。",
    )
    snapshot = stack.orchestrator.state_view(char_id="lengxufan", user_id="demo")
    scene = snapshot["scene_state"]
    assert scene["mainline_status"] == "active"
    assert scene["mainline_thread"].startswith("thread_")
    assert scene["mainline_goal"]
    assert scene["mainline_turns"] == 0


# ---- 任务 4：能力档位与常识检索占位 ----


def test_capability_tier_resolution_defaults_without_error():
    from services.prompt_builder import (
        DEFAULT_CAPABILITY_TIER,
        resolve_capability_tier,
    )

    assert resolve_capability_tier({}) == DEFAULT_CAPABILITY_TIER
    assert resolve_capability_tier({"capability_tier": "学渣"}) == "struggling"
    assert resolve_capability_tier({"capability_tier": "天才"}) == "genius"
    assert resolve_capability_tier({"capability_tier": "unknown"}) == DEFAULT_CAPABILITY_TIER
    assert resolve_capability_tier({"capability_tier": 123}) == DEFAULT_CAPABILITY_TIER


def test_prompt_appends_capability_constraint_by_tier(stack):
    from services.prompt_builder import build_v2_system_prompt

    default_captured = {}

    def default_engine(context):
        default_captured.update(context)
        return "【冷旭帆看你一眼】……嗯。"

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="你好。",
        reply_engine=default_engine,
    )
    assert "[系统约束：你是普通人" in build_v2_system_prompt(default_captured)

    stack.entities.update_profile(
        "character:lengxufan",
        public_attributes={"capability_tier": "学渣"},
    )
    struggling_captured = {}

    def struggling_engine(context):
        struggling_captured.update(context)
        return "【冷旭帆皱眉】……我不太懂这个。"

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="这个医学问题怎么看？",
        reply_engine=struggling_engine,
    )
    prompt = build_v2_system_prompt(struggling_captured)
    assert "[系统约束：你是学渣" in prompt
    assert "禁止给出诊断或结论" in prompt


def test_knowledge_api_hit_and_miss_placeholder():
    from memory.knowledge_api import query_knowledge

    hit = query_knowledge("感冒了要请几天病假")
    assert hit is not None
    assert "3 天" in hit["fact"]
    assert query_knowledge("感冒了要请几天病假", category="medical") is not None
    assert query_knowledge("感冒了要请几天病假", category="common_sense") is None
    assert query_knowledge("今天天气不错") is None
    assert query_knowledge("") is None


def test_knowledge_injected_only_on_hit(stack):
    from services.prompt_builder import build_v2_system_prompt

    hit_captured = {}

    def hit_engine(context):
        hit_captured.update(context)
        return "【冷旭帆想了想】……医务室说普通感冒三天。"

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="感冒了要请几天病假？",
        reply_engine=hit_engine,
    )
    assert "3 天" in hit_captured["knowledge_fact"]
    assert "【可核实事实】" in build_v2_system_prompt(hit_captured)

    miss_captured = {}

    def miss_engine(context):
        miss_captured.update(context)
        return "【冷旭帆看你一眼】……嗯。"

    stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="你好。",
        reply_engine=miss_engine,
    )
    assert miss_captured["knowledge_fact"] is None
    assert "【可核实事实】" not in build_v2_system_prompt(miss_captured)


# ---- 追加：GET /api/v2/entities ----


def test_entities_default_pagination_and_stable_sort(stack):
    result = stack.orchestrator.list_entities()
    assert result["version"] == "v2"
    assert result["type"] == "all"
    assert result["total"] == 10
    assert result["limit"] == 50
    assert result["offset"] == 0
    assert len(result["items"]) == 10

    keys = [(item["entity_type"], item["name"]) for item in result["items"]]
    assert keys == sorted(keys)
    assert {key[0] for key in keys} == {"character", "item", "user"}


def test_entities_type_filter_and_faction_empty(stack):
    characters = stack.orchestrator.list_entities(entity_type="character")
    assert characters["type"] == "character"
    assert characters["total"] == 8
    assert all(item["entity_type"] == "character" for item in characters["items"])

    faction = stack.orchestrator.list_entities(entity_type="faction")
    assert faction["type"] == "faction"
    assert faction["total"] == 0
    assert faction["items"] == []


def test_entities_q_matches_name_and_public_attributes(stack):
    stack.entities.update_profile(
        "character:lengxufan",
        public_attributes={"nickname": "IceBlade"},
    )

    by_name = stack.orchestrator.list_entities(q="冷旭")
    # 冷旭帆 name 命中；陆华望 public persona 公开提及「冷旭帆」也会命中，故 total>=1。
    assert by_name["total"] >= 1
    assert any(i["entity_id"] == "character:lengxufan" for i in by_name["items"])

    by_attr = stack.orchestrator.list_entities(q="iceblade")
    assert by_attr["total"] == 1
    assert by_attr["items"][0]["entity_id"] == "character:lengxufan"

    by_chinese_attr = stack.orchestrator.list_entities(q="学院")
    assert by_chinese_attr["total"] >= 1


def test_entities_limit_offset_and_validation(stack):
    page = stack.orchestrator.list_entities(limit=2, offset=2)
    assert page["total"] == 10
    assert page["limit"] == 2
    assert page["offset"] == 2
    assert len(page["items"]) == 2

    beyond = stack.orchestrator.list_entities(offset=10)
    assert beyond["total"] == 10
    assert beyond["items"] == []

    with pytest.raises(OrchestrationError):
        stack.orchestrator.list_entities(entity_type="user")
    with pytest.raises(OrchestrationError):
        stack.orchestrator.list_entities(limit=0)
    with pytest.raises(OrchestrationError):
        stack.orchestrator.list_entities(limit=201)
    with pytest.raises(OrchestrationError):
        stack.orchestrator.list_entities(offset=-1)


def test_entities_read_only_and_no_secret_fields(stack):
    scene_before = stack.events.scene_snapshot()
    events_before = stack.events.list_events(limit=0)
    entities_before = stack.entities.public_views()

    result = stack.orchestrator.list_entities()

    assert stack.events.scene_snapshot()["tick"] == scene_before["tick"]
    assert stack.events.scene_snapshot()["narrative_time"] == scene_before["narrative_time"]
    assert len(stack.events.list_events(limit=0)) == len(events_before)
    assert len(stack.entities.public_views()) == len(entities_before)

    dumped = json.dumps(result, ensure_ascii=False)
    for forbidden in ('"secrets":', '"identity_core":', '"real_name":'):
        assert forbidden not in dumped


def test_entities_route_contract_and_errors(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.state_v2_routes import state_v2_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "entities_route"))
    reset_orchestrator()
    app = Flask(__name__)
    app.register_blueprint(state_v2_bp, url_prefix="/api")

    try:
        client = app.test_client()
        response = client.get("/api/v2/entities?type=character&limit=5&offset=0")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["version"] == "v2"
        assert payload["type"] == "character"
        assert payload["total"] == 8
        assert payload["limit"] == 5
        assert payload["offset"] == 0
        assert all(item["entity_type"] == "character" for item in payload["items"])

        assert client.get("/api/v2/entities?type=faction").get_json()["total"] == 0
        assert client.get("/api/v2/entities?type=user").status_code == 400
        assert client.get("/api/v2/entities?limit=0").status_code == 400
        assert client.get("/api/v2/entities?limit=201").status_code == 400
        assert client.get("/api/v2/entities?offset=-1").status_code == 400
        assert client.get("/api/v2/entities?limit=abc").status_code == 400
        assert client.get("/api/v2/entities?offset=abc").status_code == 400
    finally:
        reset_orchestrator()
