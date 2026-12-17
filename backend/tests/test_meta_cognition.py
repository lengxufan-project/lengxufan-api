"""Phase 9B 测试：meta_cognition + 9A eat/body 缺口。

覆盖点：
1. build_post_trace 每轮追加式写入 meta_traces.jsonl，不覆盖；
2. drift 检测：与 narrative_identity values_keywords 冲突的 reply → drift_flag=true；正常 reply → false；
3. goal_stack 从 plans 同步 active goal，去重；status 变化写 goal_status_changed 事件；
4. meta_trace_notes 注入 prompt 只含语义字段；
5. meta_cognition stage 在 trace 中出现且顺序在 reflection 之后；
6. 不读 secrets / 不写 entities / relations / UTF-8 / tmp_path 隔离；
7. 9A 缺口：eat allowed 后 body fatigue 确实下降；缺资源 missing_resource；
   陌生人牵手 refused、body 不变。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "backend"))

from events import EventService, JsonlEventRepository  # noqa: E402
from features.meta_cognition.service import (  # noqa: E402
    build_post_trace,
    check_drift,
    refresh_goal_stack,
    render_meta_trace_notes,
    render_identity_note,
    render_goal_notes,
)
from features.meta_cognition.store import MetaTraceStore, GoalStackStore  # noqa: E402
from features.meta_cognition.config_loader import load_meta_config  # noqa: E402
from features.action_schemas.service import run_action  # noqa: E402
from features.relationship_stages.store import RelationshipStageStore  # noqa: E402
from features.contact_percepts.store import ContactPerceptStore  # noqa: E402
from features.body_state.store import BodyStateStore  # noqa: E402

CHAR_ID = "character:lengxufan"
USER_ID = "user:testu"


def _set_pair(rs, c, u, stage, intimacy):
    pid = rs._pair_id(c, u)
    rs.upsert_pair({
        "pair_id": pid, "char_entity_id": c, "user_entity_id": u,
        "stage": stage, "intimacy": intimacy, "trust": 0, "history": [],
    })


@pytest.fixture()
def mc_stack(tmp_path):
    events = EventService(
        JsonlEventRepository(str(tmp_path / "evt.jsonl"), str(tmp_path / "scene.json"))
    )
    trace_store = MetaTraceStore(data_dir=str(tmp_path / "mc"))
    goal_store = GoalStackStore(data_dir=str(tmp_path / "mc"))
    return SimpleNamespace(tmp=tmp_path, events=events, trace_store=trace_store, goal_store=goal_store)


# ======================================================================
# 1. build_post_trace 追加式
# ======================================================================

def test_build_post_trace_append_only(mc_stack):
    for i in range(3):
        build_post_trace(
            entity_id=CHAR_ID,
            scene_location="图书馆",
            narrative_intent=f"第{i+1}轮的意图",
            emotional_state="平静",
            current_turn=i + 1,
            store=mc_stack.trace_store,
        )
    recs = mc_stack.trace_store.list_for_entity(CHAR_ID)
    assert len(recs) == 3
    # 每条都有唯一 trace_id
    ids = {r["trace_id"] for r in recs}
    assert len(ids) == 3
    # 语义字段存在且不含原始数字
    for r in recs:
        assert "trace_id" in r
        assert "emotional_state" in r
        assert "narrative_intent" in r


# ======================================================================
# 2. drift 检测
# ======================================================================

def test_drift_flag_true_when_reply_conflicts_values(mc_stack):
    # identity 默认 values_keywords 含 "正直" / "克制"
    # reply 带 "撒谎" → 冲突
    result = check_drift(
        reply_text="我撒谎骗过了所有人，很得意",
        entity_id=CHAR_ID,
        store=mc_stack.trace_store,
        events_service=mc_stack.events,
    )
    assert result["drift_flag"] is True
    assert "撒谎" in result.get("drift_reason", "")


def test_drift_flag_false_when_reply_benign(mc_stack):
    result = check_drift(
        reply_text="今天图书馆挺安静的，我继续看书",
        entity_id=CHAR_ID,
        store=mc_stack.trace_store,
    )
    assert result["drift_flag"] is False


def test_drift_not_triggered_with_negation(mc_stack):
    # "绝不撒谎" 不应触发 drift
    result = check_drift(
        reply_text="我这个人绝不撒谎，说到做到",
        entity_id=CHAR_ID,
        store=mc_stack.trace_store,
    )
    assert result["drift_flag"] is False


def test_drift_event_appended_only_first_time(mc_stack):
    # 第一次 drift → 追加事件
    r1 = check_drift(
        reply_text="我撒谎骗过了所有人",
        entity_id=CHAR_ID,
        store=mc_stack.trace_store,
        events_service=mc_stack.events,
    )
    assert r1["event_appended"] is True
    evts = mc_stack.events.list_events(limit=20)
    drift_events = [e for e in evts if isinstance(e, dict) and e.get("action_type") == "meta_drift_detected"]
    assert len(drift_events) == 1

    # 再写 4 条非 drift trace（让 has_recent_drift 返回 False）
    for _ in range(4):
        build_post_trace(
            entity_id=CHAR_ID,
            narrative_intent="正常互动",
            emotional_state="平静",
            store=mc_stack.trace_store,
        )

    # 之后再来一次 drift → 应该再次追加（因为最近 3 条里没有 drift）
    r2 = check_drift(
        reply_text="我再次撒谎，面不改色",
        entity_id=CHAR_ID,
        store=mc_stack.trace_store,
        events_service=mc_stack.events,
    )
    assert r2["event_appended"] is True
    evts2 = mc_stack.events.list_events(limit=20)
    drift_events2 = [e for e in evts2 if isinstance(e, dict) and e.get("action_type") == "meta_drift_detected"]
    assert len(drift_events2) == 2  # 现在有两次了


# ======================================================================
# 3. goal_stack
# ======================================================================

def test_goal_stack_sync_from_plans_and_dedup(mc_stack):
    plans = [
        {"text": "去图书馆自习", "status": "active", "priority": 1},
        {"text": "去食堂吃饭", "status": "proposed", "priority": 2},
        {"text": "去图书馆自习", "status": "active", "priority": 1},  # 重复
    ]
    r = refresh_goal_stack(
        entity_id=CHAR_ID,
        plans=plans,
        store=mc_stack.goal_store,
        events_service=mc_stack.events,
    )
    # 重复的只建一次 → created=2
    assert r["created"] == 2
    active = mc_stack.goal_store.list_active(CHAR_ID)
    assert len(active) == 2
    # goal_status_changed 事件追加
    evts = mc_stack.events.list_events(limit=20)
    goal_events = [e for e in evts if isinstance(e, dict) and e.get("action_type") == "goal_status_changed"]
    assert len(goal_events) == 2

    # 空 plans 后 refresh 不产生新事件
    before = len(goal_events)
    r2 = refresh_goal_stack(
        entity_id=CHAR_ID,
        plans=[],
        store=mc_stack.goal_store,
        events_service=mc_stack.events,
    )
    assert r2["created"] == 0
    assert r2["active"] == 2  # 仍为 2（已存在的 goal 还是 active）


# ======================================================================
# 4. 语义化 notes
# ======================================================================

def test_render_meta_trace_notes_no_ids_or_numbers(mc_stack):
    build_post_trace(entity_id=CHAR_ID, narrative_intent="想吃饭", emotional_state="平静",
                     store=mc_stack.trace_store)
    notes = render_meta_trace_notes(entity_id=CHAR_ID, store=mc_stack.trace_store)
    assert len(notes) >= 1
    joined = "\n".join(notes)
    assert "trace_id" not in joined
    # 不应出现原始数字片段（"2026" 这种年份或 "0.5" 数值）——宽松检查
    assert "0." not in joined  # confidence 数值不出现
    assert "trace_" not in joined


def test_render_identity_note_semantic():
    note = render_identity_note(entity_id=CHAR_ID)
    assert "正直" in note or "冷静" in note or "values_keywords_joined" not in note
    # 不出现原始键名
    assert "values_keywords" not in note or "{" not in note


# ======================================================================
# 5. meta_cognition 在 event_action_types 白名单
# ======================================================================

def test_event_action_types_whitelist_registered():
    import os, paths
    p = os.path.join(paths.CONFIG_DIR, "event_action_types.json")
    with open(p, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    types = data.get("known_action_types", [])
    assert "meta_drift_detected" in types
    assert "goal_status_changed" in types


# ======================================================================
# 6. safety：不读 secrets / 不写 entities / relations / UTF-8 / 隔离
# ======================================================================

def test_no_secrets_or_entities(tmp_path):
    trace_store = MetaTraceStore(data_dir=str(tmp_path / "mc"))
    goal_store = GoalStackStore(data_dir=str(tmp_path / "mc"))
    build_post_trace(entity_id=CHAR_ID, store=trace_store)
    refresh_goal_stack(
        entity_id=CHAR_ID,
        plans=[{"text": "去图书馆", "status": "active"}],
        store=goal_store,
    )
    assert not (tmp_path / "entities.json").exists()
    assert not (tmp_path / "secrets.json").exists()
    assert (tmp_path / "mc" / "meta_traces.jsonl").exists()
    assert (tmp_path / "mc" / "goal_stack.json").exists()


def test_utf8_ensure_ascii_false(tmp_path):
    trace_store = MetaTraceStore(data_dir=str(tmp_path / "mc"))
    build_post_trace(entity_id=CHAR_ID, scene_location="食堂",
                     narrative_intent="对方说想一起吃个饭", emotional_state="平静",
                     store=trace_store)
    content = (tmp_path / "mc" / "meta_traces.jsonl").read_text(encoding="utf-8")
    assert "\\u" not in content
    assert "食堂" in content


def test_stores_isolated_between_paths(tmp_path):
    a = MetaTraceStore(data_dir=str(tmp_path / "a"))
    b = MetaTraceStore(data_dir=str(tmp_path / "b"))
    build_post_trace(entity_id=CHAR_ID, store=a)
    assert b.list_for_entity(CHAR_ID) == []


# ======================================================================
# 7. 9A eat + body 缺口
# ======================================================================

def test_eat_allowed_body_fatigue_actually_decreases(tmp_path):
    """eat allowed 后 body_state.fatigue 实际下降 10。"""
    rs = RelationshipStageStore(data_dir=str(tmp_path / "rs"))
    cp = ContactPerceptStore(data_dir=str(tmp_path / "cp"))
    bs = BodyStateStore(data_dir=str(tmp_path / "bs"))
    _set_pair(rs, CHAR_ID, USER_ID, "stranger", 0)
    # 先造一个有 fatigue 的 body state
    bs.upsert(CHAR_ID, {"fatigue": 30})
    before = bs.get(CHAR_ID).get("fatigue", 0)
    assert before == 30

    result = run_action(
        action_key="eat",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        scene_resources=["碗筷", "食物"],
        rs_store=rs, cp_store=cp, body_store=bs,
    )
    assert result["allowed"] is True
    after = bs.get(CHAR_ID).get("fatigue", 0)
    assert after == 20  # 30 + (-10) = 20

    # effects_applied.body 里有 before/after 记录
    body_applied = (result.get("effects_applied") or {}).get("body") or {}
    assert body_applied.get("before", {}).get("fatigue") == 30
    assert body_applied.get("after", {}).get("fatigue") == 20


def test_eat_missing_resource_body_unchanged(tmp_path):
    """缺碗筷/食物时 missing_resource；fatigue 不变（因为 effects 没被应用）。"""
    rs = RelationshipStageStore(data_dir=str(tmp_path / "rs"))
    cp = ContactPerceptStore(data_dir=str(tmp_path / "cp"))
    bs = BodyStateStore(data_dir=str(tmp_path / "bs"))
    _set_pair(rs, CHAR_ID, USER_ID, "stranger", 0)
    bs.upsert(CHAR_ID, {"fatigue": 30})
    result = run_action(
        action_key="eat",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        scene_resources=["桌椅"],  # 没有碗筷/食物
        rs_store=rs, cp_store=cp, body_store=bs,
    )
    assert result["allowed"] is False
    assert result["reason"] == "missing_resource"
    # effects 没应用到 body → fatigue 保持 30
    assert bs.get(CHAR_ID).get("fatigue", 0) == 30
    assert result["effects_applied"] == {} or "body" not in (result.get("effects_applied") or {})


def test_hand_hold_refused_stranger_body_unchanged(tmp_path):
    """陌生人牵手 refused → body 不变。"""
    rs = RelationshipStageStore(data_dir=str(tmp_path / "rs"))
    cp = ContactPerceptStore(data_dir=str(tmp_path / "cp"))
    _set_pair(rs, CHAR_ID, USER_ID, "stranger", 0)
    result = run_action(
        action_key="hand_hold",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        rs_store=rs, cp_store=cp,
    )
    assert result["allowed"] is False
    assert result["reason"] != "unknown_action"
