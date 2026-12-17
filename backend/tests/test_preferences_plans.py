"""Phase 6B: preferences + plans 端到端测试。

覆盖：
- preferences: 提取、重复 bump、owner 隔离、store 原子性、不写权威实体
- plans: 创建/状态变更/超时、participant 隔离、不写权威实体、事件只追加
- prompt_builder: 模板含占位符、偏好/计划 block 渲染
- orchestrator trace: 两轮 handle_chat 含 preferences / plans 等字段
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_BACKEND))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import VirtualBeingOrchestrator  # noqa: E402
from features.preferences.config_loader import load_preferences_config  # noqa: E402
from features.preferences.extractor import extract_preferences  # noqa: E402
from features.preferences.service import extract_and_record, get_preferences_notes  # noqa: E402
from features.preferences.store import PreferencesStore  # noqa: E402
from features.plans.config_loader import load_plans_config  # noqa: E402
from features.plans.extractor import check_status_change, extract_plan_candidates  # noqa: E402
from features.plans.service import check_expired_plans, extract_and_record_plan, get_active_plans  # noqa: E402
from features.plans.store import PlansStore  # noqa: E402


# ======================================================================
# Fixtures
# ======================================================================

@pytest.fixture()
def prefs_store(tmp_path):
    return PreferencesStore(data_dir=str(tmp_path))


@pytest.fixture()
def plans_store(tmp_path):
    return PlansStore(data_dir=str(tmp_path))


@pytest.fixture()
def events_svc(tmp_path):
    return EventService(JsonlEventRepository(
        str(tmp_path / "events.jsonl"),
        str(tmp_path / "scene.json"),
    ))


@pytest.fixture()
def full_stack(tmp_path):
    base = tmp_path / "e2e"
    base.mkdir()
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"), str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orch = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=memory,
        data_dir=str(base),
    )
    orch.seed_defaults()
    return SimpleNamespace(base=base, entities=entities, events=events,
                           memory=memory, orchestrator=orch)


# ======================================================================
# Preferences: 提取测试
# ======================================================================

def test_preferences_extract_like():
    r = extract_preferences("我喜欢吃火锅")
    assert len(r) >= 1
    assert r[0]["polarity"] == "like"
    assert "火锅" in r[0]["target_name"]


def test_preferences_extract_dislike():
    r = extract_preferences("我讨厌香菜")
    assert len(r) >= 1
    assert r[0]["polarity"] == "dislike"
    assert "香菜" in r[0]["target_name"]


def test_preferences_extract_avoid():
    r = extract_preferences("我不能吃海鲜")
    assert len(r) >= 1
    assert r[0]["polarity"] == "avoid"
    assert "海鲜" in r[0]["target_name"]


def test_preferences_extract_empty_on_unrelated():
    r = extract_preferences("今天天气不错")
    assert len(r) == 0


def test_preferences_extract_stop_words_not_in_target():
    """'我喜欢很辣的火锅' → target 不应含'很'或'的'。"""
    r = extract_preferences("我喜欢很辣的火锅")
    for c in r:
        assert "很" not in c["target_name"]
        assert "的" not in c["target_name"]


# ======================================================================
# Preferences: Store 测试
# ======================================================================

def test_preferences_store_upsert_new(prefs_store):
    r = prefs_store.upsert_preference(
        target_name="火锅",
        polarity="like",
        owner_user_id="user:demo",
        entity_id="character:lengxufan",
    )
    assert r["target_name"] == "火锅"
    assert r["polarity"] == "like"
    assert r["confidence"] == 0.4
    assert r["preference_id"].startswith("pref_")


def test_preferences_store_upsert_bump_confidence(prefs_store):
    prefs_store.upsert_preference(
        target_name="火锅", polarity="like",
        owner_user_id="user:demo", entity_id="character:lengxufan",
        confidence_initial=0.4, confidence_bump=0.15,
    )
    r = prefs_store.upsert_preference(
        target_name="火锅", polarity="like",
        owner_user_id="user:demo", entity_id="character:lengxufan",
        confidence_initial=0.4, confidence_bump=0.15,
    )
    assert round(r["confidence"], 3) == 0.55  # 0.4 + 0.15


def test_preferences_store_polarity_override(prefs_store):
    prefs_store.upsert_preference(
        target_name="火锅", polarity="like",
        owner_user_id="user:demo", entity_id="character:lengxufan",
    )
    r = prefs_store.upsert_preference(
        target_name="火锅", polarity="dislike",
        owner_user_id="user:demo", entity_id="character:lengxufan",
    )
    assert r["polarity"] == "dislike"
    assert r["confidence"] == 0.4  # 重置为 initial


def test_preferences_store_owner_isolation(prefs_store):
    prefs_store.upsert_preference(
        target_name="火锅", polarity="like",
        owner_user_id="user:demo", entity_id="character:lengxufan",
    )
    prefs_store.upsert_preference(
        target_name="火锅", polarity="dislike",
        owner_user_id="user:other", entity_id="character:lengxufan",
    )
    demo_prefs = prefs_store.preferences_for(owner_user_id="user:demo")
    other_prefs = prefs_store.preferences_for(owner_user_id="user:other")
    assert len(demo_prefs) == 1
    assert demo_prefs[0]["polarity"] == "like"
    assert len(other_prefs) == 1
    assert other_prefs[0]["polarity"] == "dislike"


def test_preferences_store_max_items_evicts_oldest(prefs_store):
    for i in range(5):
        prefs_store.upsert_preference(
            target_name=f"item{i}", polarity="like",
            owner_user_id="user:demo", entity_id="character:lengxufan",
            max_items=3,
        )
    all_prefs = prefs_store.preferences_for(owner_user_id="user:demo")
    assert len(all_prefs) <= 3


def test_preferences_store_utf8(tmp_path):
    store = PreferencesStore(data_dir=str(tmp_path))
    store.upsert_preference(
        target_name="火锅", polarity="like",
        owner_user_id="user:demo", entity_id="character:lengxufan",
    )
    # 直接读文件确认 UTF-8
    with open(os.path.join(str(tmp_path), "preferences.json"), "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    assert raw["preferences"][0]["target_name"] == "火锅"


# ======================================================================
# Preferences: Service + 事件测试
# ======================================================================

def test_preferences_service_newly_created(full_stack):
    r = extract_and_record(
        user_id="demo", char_entity_id="character:lengxufan",
        message="我喜欢吃火锅",
        user_event_id="evt_001",
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    assert len(r["newly_created"]) >= 1
    assert len(r["events_appended"]) >= 1


def test_preferences_service_second_mention_no_new_event(full_stack):
    extract_and_record(
        user_id="demo", char_entity_id="character:lengxufan",
        message="我喜欢吃火锅",
        user_event_id="evt_001",
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    events_before = len(full_stack.events.list_events(limit=0))
    extract_and_record(
        user_id="demo", char_entity_id="character:lengxufan",
        message="我真的很喜欢火锅",  # 再次提及
        user_event_id="evt_002",
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    events_after = len(full_stack.events.list_events(limit=0))
    # 重复提及不应追加新的 preference_recorded 事件
    new_events = [
        e for e in full_stack.events.list_events(limit=0)[events_before:]
        if e.get("action_type") == "preference_recorded"
    ]
    assert len(new_events) == 0


def test_preferences_service_does_not_write_entities(full_stack):
    entities_before = len(full_stack.entities.public_views())
    extract_and_record(
        user_id="demo", char_entity_id="character:lengxufan",
        message="我喜欢吃火锅",
        user_event_id="evt_001",
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    entities_after = len(full_stack.entities.public_views())
    assert entities_before == entities_after  # 不写权威实体


def test_preferences_notes_isolated(full_stack):
    extract_and_record(
        user_id="demo", char_entity_id="character:lengxufan",
        message="我喜欢吃火锅",
        user_event_id="evt_001",
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    extract_and_record(
        user_id="other", char_entity_id="character:lengxufan",
        message="我讨厌火锅",
        user_event_id="evt_002",
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    demo_notes = get_preferences_notes(
        user_id="demo", entity_id="character:lengxufan",
        data_dir=str(full_stack.base),
    )
    other_notes = get_preferences_notes(
        user_id="other", entity_id="character:lengxufan",
        data_dir=str(full_stack.base),
    )
    assert demo_notes[0]["polarity"] == "like"
    assert other_notes[0]["polarity"] == "dislike"


# ======================================================================
# Plans: 提取测试
# ======================================================================

def test_plans_extract_create():
    r = extract_plan_candidates("一起去吃饭")
    assert len(r) >= 1
    assert r[0]["goal"]


def test_plans_extract_with_time():
    r = extract_plan_candidates("明天去食堂吃饭")
    assert len(r) >= 1
    assert r[0]["planned_time_text"] or r[0]["goal"]


def test_plans_extract_empty_on_unrelated():
    r = extract_plan_candidates("今天天气不错")
    assert len(r) == 0


def test_plans_status_change_confirm():
    assert check_status_change("好") == "confirmed"
    assert check_status_change("行") == "confirmed"
    assert check_status_change("好的就这么定") == "confirmed"


def test_plans_status_change_complete():
    assert check_status_change("吃完了") == "completed"
    assert check_status_change("办完了") == "completed"


def test_plans_status_change_cancel():
    assert check_status_change("不去了") == "cancelled"
    assert check_status_change("算了") == "cancelled"


def test_plans_status_change_none_for_unrelated():
    assert check_status_change("今天天气不错") is None


# ======================================================================
# Plans: Store 测试
# ======================================================================

def test_plans_store_create(plans_store):
    r = plans_store.create_plan(
        participants=["user:demo", "character:lengxufan"],
        goal="吃饭",
        status="proposed",
    )
    assert r["plan_id"].startswith("plan_")
    assert r["status"] == "proposed"
    assert r["goal"] == "吃饭"


def test_plans_store_update_status(plans_store):
    p = plans_store.create_plan(
        participants=["user:demo", "character:lengxufan"],
        goal="吃饭", status="proposed",
    )
    updated = plans_store.update_status(p["plan_id"], "confirmed")
    assert updated["status"] == "confirmed"


def test_plans_store_no_dup_status_update(plans_store):
    p = plans_store.create_plan(
        participants=["user:demo", "character:lengxufan"],
        goal="吃饭", status="proposed",
    )
    # 状态没变 → 返回 None
    assert plans_store.update_status(p["plan_id"], "proposed") is None


def test_plans_store_active_filter(plans_store):
    plans_store.create_plan(participants=["u1"], goal="A", status="proposed")
    plans_store.create_plan(participants=["u1"], goal="B", status="confirmed")
    plans_store.create_plan(participants=["u1"], goal="C", status="completed")
    plans_store.create_plan(participants=["u1"], goal="D", status="cancelled")
    plans_store.create_plan(participants=["u1"], goal="E", status="expired")
    active = plans_store.active_plans()
    assert len(active) == 2  # proposed + confirmed


def test_plans_store_expire_overdue(plans_store):
    plans_store.create_plan(
        participants=["u1"], goal="吃饭", status="proposed",
        expires_turn=5,
    )
    plans_store.create_plan(
        participants=["u1"], goal="逛街", status="proposed",
        expires_turn=20,
    )
    expired = plans_store.expire_overdue(current_seq=10)
    assert len(expired) == 1
    active = plans_store.active_plans()
    assert len(active) == 1


def test_plans_store_participant_isolation(plans_store):
    plans_store.create_plan(
        participants=["user:demo", "char:A"], goal="吃饭",
    )
    plans_store.create_plan(
        participants=["user:other", "char:B"], goal="逛街",
    )
    demo_plans = plans_store.plans_for_participant("user:demo")
    assert len(demo_plans) == 1
    assert demo_plans[0]["goal"] == "吃饭"


# ======================================================================
# Plans: Service + 事件测试
# ======================================================================

def test_plans_service_create(full_stack):
    r = extract_and_record_plan(
        user_id="demo", char_entity_id="character:lengxufan",
        message="一起去吃饭",
        user_event_id="evt_001",
        current_seq=1,
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    assert len(r["plans_created"]) >= 1
    assert len(r["events_appended"]) >= 1


def test_plans_service_status_change(full_stack):
    # 先创建计划
    extract_and_record_plan(
        user_id="demo", char_entity_id="character:lengxufan",
        message="一起去吃饭",
        user_event_id="evt_001",
        current_seq=1,
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    # 然后确认
    events_before = len(full_stack.events.list_events(limit=0))
    r = extract_and_record_plan(
        user_id="demo", char_entity_id="character:lengxufan",
        message="好的",
        user_event_id="evt_002",
        current_seq=2,
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    assert len(r["status_changed"]) >= 1
    # 应该有 plan_updated 事件
    new_events = [
        e for e in full_stack.events.list_events(limit=0)[events_before:]
        if e.get("action_type") == "plan_updated"
    ]
    assert len(new_events) >= 1


def test_plans_service_does_not_write_entities(full_stack):
    entities_before = len(full_stack.entities.public_views())
    extract_and_record_plan(
        user_id="demo", char_entity_id="character:lengxufan",
        message="一起去吃饭",
        user_event_id="evt_001",
        current_seq=1,
        events_service=full_stack.events,
        data_dir=str(full_stack.base),
    )
    entities_after = len(full_stack.entities.public_views())
    assert entities_before == entities_after


def test_plans_event_only_appended(full_stack):
    """计划相关事件只追加，不修改既有事件。"""
    r1 = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="一起去吃饭",
    )
    all_events = full_stack.events.list_events(limit=0)
    seqs_before = [e["sequence"] for e in all_events]

    r2 = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="好的",
    )
    all_events_after = full_stack.events.list_events(limit=0)
    seqs_after = [e["sequence"] for e in all_events_after]

    # 新序列严格递增，旧事件内容不变
    assert seqs_after[: len(seqs_before)] == seqs_before
    assert seqs_after == sorted(seqs_after)


# ======================================================================
# Prompt Builder 测试
# ======================================================================

def test_v2_system_template_has_preference_and_plan_placeholders():
    """v2_system.md 必须包含 {{PREFERENCE_LINE}} 和 {{PLAN_LINE}} 占位符。"""
    template_path = Path(_BACKEND) / "config" / "prompts" / "v2_system.md"
    content = template_path.read_text(encoding="utf-8")
    assert "{{PREFERENCE_LINE}}" in content, "v2_system.md 缺少 {{PREFERENCE_LINE}}"
    assert "{{PLAN_LINE}}" in content, "v2_system.md 缺少 {{PLAN_LINE}}"


def test_prompt_builder_renders_preference_block():
    from services.prompt_builder import build_v2_system_prompt
    context = {
        "character": {"name": "冷栩凡", "gender": "男", "public_attributes": {}},
        "user": {"name": "访客"},
        "scene": {"location": "307室", "narrative_time": "晚上8点"},
        "beliefs": [],
        "memories": [],
        "recent_dialogue": "",
        "preferences_notes": [
            {"target_name": "火锅", "polarity": "like", "polarity_label": "喜欢", "category": "food"},
            {"target_name": "香菜", "polarity": "dislike", "polarity_label": "讨厌", "category": "food"},
        ],
        "plans_notes": [
            {"goal": "吃饭", "location": "食堂", "planned_time_text": "明天", "status": "proposed"},
        ],
        "user_lore_notes": [],
        "network_notes": [],
    }
    prompt = build_v2_system_prompt(context)
    assert "火锅" in prompt
    assert "香菜" in prompt
    assert "吃饭" in prompt
    # 确认不展示 event_id / confidence 数字
    assert "0.4" not in prompt
    assert "pref_" not in prompt
    assert "plan_" not in prompt


def test_prompt_builder_no_placeholder_leftover():
    """渲染后不应有残余的 {{XXX}} 占位符。"""
    from services.prompt_builder import build_v2_system_prompt
    context = {
        "character": {"name": "冷栩凡", "gender": "男", "public_attributes": {}},
        "user": {"name": "访客"},
        "scene": {"location": "307室", "narrative_time": "晚上8点"},
        "beliefs": [],
        "memories": [],
        "recent_dialogue": "",
        "preferences_notes": [],
        "plans_notes": [],
        "user_lore_notes": [],
        "network_notes": [],
    }
    prompt = build_v2_system_prompt(context)
    assert "{{" not in prompt
    assert "}}" not in prompt


# ======================================================================
# Orchestrator 端到端 Trace 测试
# ======================================================================

def test_handle_chat_trace_has_preferences_and_plans(full_stack):
    """一轮 handle_chat 的 trace 必须含 preferences 和 plans stage。"""
    result = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan",
        message="我喜欢吃火锅，一起去食堂吃饭吧",
    )
    stages = {item["stage"] for item in result["trace"]}
    assert "preferences" in stages, f"trace 缺少 preferences stage: {stages}"
    assert "plans" in stages, f"trace 缺少 plans stage: {stages}"


def test_handle_chat_two_rounds_full_trace(full_stack):
    """两轮对话 trace 必须覆盖所有预期字段。"""
    r1 = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan",
        message="我喜欢吃火锅，讨厌香菜。一起去食堂吃饭吧。",
    )
    r2 = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan",
        message="好的，明天见。",
    )

    for label, result in [("round1", r1), ("round2", r2)]:
        stages = {item["stage"] for item in result["trace"]}
        expected = {
            "entities", "user_event", "user_lore", "preferences", "plans",
            "memory_recall", "reply", "consistency_gate", "hostility",
            "knowledge_network",
        }
        missing = expected - stages
        assert not missing, f"{label} trace 缺少 stage: {missing}"

    # preferences trace 数据正确
    pref_stage_r1 = next(t for t in r1["trace"] if t["stage"] == "preferences")
    assert pref_stage_r1["upserted"] >= 1

    # plans trace 数据正确
    plans_stage_r1 = next(t for t in r1["trace"] if t["stage"] == "plans")
    assert plans_stage_r1["created"] >= 1


def test_handle_chat_preferences_events_appended(full_stack):
    """新偏好追加 preference_recorded 系统事件。"""
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan",
        message="我喜欢吃火锅",
    )
    all_events = full_stack.events.list_events(limit=0)
    pref_events = [e for e in all_events if e.get("action_type") == "preference_recorded"]
    assert len(pref_events) >= 1


def test_handle_chat_plans_events_appended(full_stack):
    """新计划追加 plan_created 系统事件。"""
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan",
        message="一起去吃饭",
    )
    all_events = full_stack.events.list_events(limit=0)
    plan_events = [e for e in all_events if e.get("action_type") == "plan_created"]
    assert len(plan_events) >= 1


def test_verify_integrity_passes(full_stack):
    """两轮对话后 verify_integrity 必须通过。"""
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="我喜欢火锅",
    )
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="一起去吃饭",
    )
    assert full_stack.orchestrator.verify_integrity() is True


def test_authority_enums_unchanged(full_stack):
    """新增功能不应改变 authority 标准枚举。"""
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan",
        message="我朋友王小明也在这个圈子，我喜欢火锅，一起吃饭吧",
    )
    # 检查 entities 里没有被写入的新权威实体
    entities = full_stack.entities.public_views()
    for e in entities:
        name = str(e.get("name") or "")
        assert name not in {"王小明", "火锅"}, f"权威实体被污染: {name}"


# ======================================================================
# Config 完整性测试
# ======================================================================

def test_preferences_config_loads():
    cfg = load_preferences_config()
    assert cfg["enabled"] is True
    assert "like" in cfg["patterns"]
    assert "dislike" in cfg["patterns"]
    assert "avoid" in cfg["patterns"]
    assert 0 < cfg["confidence_initial"] < 1
    assert cfg["max_items"] >= 5


def test_plans_config_loads():
    cfg = load_plans_config()
    assert cfg["enabled"] is True
    assert cfg["default_status"] in {"proposed", "confirmed"}
    assert cfg["ttl_turns"] >= 1
    assert "create" in cfg["patterns"]
    assert "confirm" in cfg["patterns"]
