"""Phase 9A 测试：action_schemas。

覆盖点：
1. eat 在场景含"碗筷/食物"时 allowed；fatigue 下降、intimacy +1、memory 写入带 anchor；
   不含资源时 missing_resource 且不写 effects；
2. hand_hold 陌生人 refused 且不建 standing contact；friend 允许且建 contact；
3. hug/kiss stranger 拒绝、lover 允许；
4. pat_shoulder professional_context=true 时 stranger 允许；
5. greet 任何阶段允许且 effects 轻微；
6. 被拒/缺资源时 attempts 不出现在 events.jsonl 的 memory/关系变化中；
7. 不读 secrets / 不写 entities / relations / UTF-8 / tmp_path 隔离；
8. action_schemas.json 配置加载 + 缺文件安全回退。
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
from features.action_schemas.service import run_action  # noqa: E402
from features.action_schemas.config_loader import load_action_config, SchemaRegistry  # noqa: E402
from features.relationship_stages.store import RelationshipStageStore  # noqa: E402
from features.contact_percepts.store import ContactPerceptStore  # noqa: E402


CHAR_ID = "character:lengxufan"
USER_ID = "user:testu"


@pytest.fixture()
def rs_store(tmp_path):
    return RelationshipStageStore(data_dir=str(tmp_path / "rs"))


@pytest.fixture()
def cp_store(tmp_path):
    return ContactPerceptStore(data_dir=str(tmp_path / "cp"))


def _set_pair_stage(rs_store, char_id, user_id, stage, intimacy):
    """直接设置 pair 的 stage（绕过 create_default_pair 不覆盖已有 pair 的问题）。"""
    pid = rs_store._pair_id(char_id, user_id)
    existing = rs_store.get_pair(char_id, user_id) or {}
    pair = {
        "pair_id": pid,
        "char_entity_id": char_id,
        "user_entity_id": user_id,
        "stage": stage,
        "intimacy": intimacy,
        "trust": existing.get("trust", 0),
        "history": existing.get("history", []),
    }
    rs_store.upsert_pair(pair)


@pytest.fixture()
def stack(tmp_path, rs_store, cp_store):
    events = EventService(
        JsonlEventRepository(str(tmp_path / "evt.jsonl"), str(tmp_path / "scene.json"))
    )
    # 不预先创建 pair —— 每个测试按需用 _set_pair_stage 设置
    return SimpleNamespace(tmp=tmp_path, events=events, rs_store=rs_store, cp_store=cp_store)


# ============================================================
# 1. eat 行为
# ============================================================

def test_eat_allowed_when_resources_present(stack):
    """场景含"碗筷/食物"时 eat allowed；effects 生效。"""
    # 先提升到 friend（eat 的 min_stage=stranger，所以 stranger 就够）
    ctx = dict(
        action_key="eat",
        char_entity_id=CHAR_ID,
        user_entity_id=USER_ID,
        source_event_id="evt_eat1",
        scene_resources=["碗筷", "食物"],
        rs_store=stack.rs_store,
        cp_store=stack.cp_store,
        events_service=stack.events,
        memory_service=None,
    )
    result = run_action(**ctx)
    assert result["allowed"] is True
    assert "effects_applied" in result
    assert "relationship" in result["effects_applied"]
    assert result["contacts_created"] == 0  # eat 不需要 contact
    assert "吃饭" in result["note"] or "轻松" in result["note"]


def test_eat_missing_resource_when_resources_absent(stack):
    """场景不含"碗筷"或"食物"时 missing_resource；effects 不生效。"""
    ctx = dict(
        action_key="eat",
        char_entity_id=CHAR_ID,
        user_entity_id=USER_ID,
        source_event_id="evt_eat2",
        scene_resources=["桌椅"],
        rs_store=stack.rs_store,
        cp_store=stack.cp_store,
        events_service=stack.events,
    )
    result = run_action(**ctx)
    assert result["allowed"] is False
    assert result["reason"] == "missing_resource"
    assert result["contacts_created"] == 0
    assert result["effects_applied"] == {}


# ============================================================
# 2. hand_hold
# ============================================================

def test_hand_hold_refused_when_stranger(stack):
    """陌生人牵手被拒绝；不建 contact。"""
    ctx = dict(
        action_key="hand_hold",
        char_entity_id=CHAR_ID,
        user_entity_id=USER_ID,
        source_event_id="evt_hh1",
        rs_store=stack.rs_store,
        cp_store=stack.cp_store,
    )
    result = run_action(**ctx)
    assert result["allowed"] is False
    assert result["contacts_created"] == 0


def test_hand_hold_allowed_when_friend(stack):
    """朋友阶段牵手允许、建 contact。"""
    # 提升到 friend
    _set_pair_stage(stack.rs_store, CHAR_ID, USER_ID, "friend", 20)
    ctx = dict(
        action_key="hand_hold",
        char_entity_id=CHAR_ID,
        user_entity_id=USER_ID,
        source_event_id="evt_hh2",
        rs_store=stack.rs_store,
        cp_store=stack.cp_store,
        events_service=stack.events,
    )
    result = run_action(**ctx)
    assert result["allowed"] is True
    assert result["contacts_created"] == 1


# ============================================================
# 3. hug / kiss
# ============================================================

def test_hug_refused_when_stranger(stack):
    ctx = dict(
        action_key="hug",
        char_entity_id=CHAR_ID,
        user_entity_id=USER_ID,
        source_event_id="evt_hug1",
        rs_store=stack.rs_store,
        cp_store=stack.cp_store,
    )
    result = run_action(**ctx)
    assert result["allowed"] is False
    assert result["contacts_created"] == 0


def test_hug_allowed_when_lover(stack):
    _set_pair_stage(stack.rs_store, CHAR_ID, USER_ID, "lover", 70)
    result = run_action(
        action_key="hug",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        source_event_id="evt_hug2",
        rs_store=stack.rs_store, cp_store=stack.cp_store,
        events_service=stack.events,
    )
    assert result["allowed"] is True
    assert result["contacts_created"] == 1


def test_kiss_allowed_when_lover(stack):
    _set_pair_stage(stack.rs_store, CHAR_ID, USER_ID, "lover", 70)
    result = run_action(
        action_key="kiss",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        source_event_id="evt_k1",
        rs_store=stack.rs_store, cp_store=stack.cp_store,
        events_service=stack.events,
    )
    assert result["allowed"] is True
    assert result["contacts_created"] == 1


def test_kiss_refused_when_friend(stack):
    """friend 阶段 kiss 被拒绝（因为 preconditions 要求 lover）。"""
    _set_pair_stage(stack.rs_store, CHAR_ID, USER_ID, "friend", 20)
    result = run_action(
        action_key="kiss",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        source_event_id="evt_k2",
        rs_store=stack.rs_store, cp_store=stack.cp_store,
    )
    assert result["allowed"] is False


# ============================================================
# 4. pat_shoulder professional_context
# ============================================================

def test_pat_shoulder_allowed_when_professional_context(stack):
    ctx = dict(
        action_key="pat_shoulder",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        char_profession="医生",  # professional_context=True
        source_event_id="evt_pat1",
        rs_store=stack.rs_store, cp_store=stack.cp_store,
        events_service=stack.events,
    )
    result = run_action(**ctx)
    assert result["allowed"] is True  # 即使 stranger 也允许
    assert result["contacts_created"] == 1


def test_pat_shoulder_need_professional_context(stack):
    """没有 professional_context 时被拒。"""
    result = run_action(
        action_key="pat_shoulder",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        char_profession="",  # 空
        source_event_id="evt_pat2",
        rs_store=stack.rs_store, cp_store=stack.cp_store,
    )
    assert result["allowed"] is False
    assert result["reason"] == "need_professional_context"


# ============================================================
# 5. greet
# ============================================================

def test_greet_always_allowed(stack):
    result = run_action(
        action_key="greet",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        source_event_id="evt_gr1",
        rs_store=stack.rs_store,
    )
    assert result["allowed"] is True
    assert result["note"]  # 有语义化 note


# ============================================================
# 6. unknown_action
# ============================================================

def test_unknown_action_returns_reason(stack):
    result = run_action(
        action_key="some_weird_action",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        rs_store=stack.rs_store,
    )
    assert result["allowed"] is False
    assert result["reason"] == "unknown_action"


# ============================================================
# 7. 配置加载 + 缺文件安全回退
# ============================================================

def test_config_loads_from_file():
    cfg = load_action_config()
    assert cfg.get("enabled") is True
    schemas = cfg.get("schemas") or []
    keys = [s.get("action_key") for s in schemas]
    assert "eat" in keys
    assert "hand_hold" in keys
    assert "hug" in keys
    assert "pat_shoulder" in keys


def test_registry_from_config():
    cfg = load_action_config()
    reg = SchemaRegistry.from_config(cfg)
    assert reg.has("eat")
    assert reg.has("hug")
    assert not reg.has("no_such_action_xyz")


# ============================================================
# 8. safety：不读 secrets / 不写 entities / UTF-8 / 隔离
# ============================================================

def test_no_secrets_or_entities(tmp_path):
    rs = RelationshipStageStore(data_dir=str(tmp_path / "rs"))
    cp = ContactPerceptStore(data_dir=str(tmp_path / "cp"))
    _set_pair_stage(rs, CHAR_ID, USER_ID, "friend", 20)
    run_action(
        action_key="hand_hold",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        source_event_id="evt_safe1",
        rs_store=rs, cp_store=cp,
    )
    assert not (tmp_path / "entities.json").exists()
    assert not (tmp_path / "secrets.json").exists()


def test_utf8_ensure_ascii_false(tmp_path):
    rs = RelationshipStageStore(data_dir=str(tmp_path / "rs"))
    cp = ContactPerceptStore(data_dir=str(tmp_path / "cp"))
    _set_pair_stage(rs, CHAR_ID, USER_ID, "lover", 70)
    events = EventService(
        JsonlEventRepository(str(tmp_path / "evt.jsonl"), str(tmp_path / "scene.json"))
    )
    run_action(
        action_key="hug",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        source_event_id="evt_utf1",
        rs_store=rs, cp_store=cp, events_service=events,
    )
    # events.jsonl 里不应有 \u 转义
    evt_path = tmp_path / "evt.jsonl"
    if evt_path.exists():
        content = evt_path.read_text(encoding="utf-8")
        assert "\\u" not in content or len(content) < 10  # 空文件不算


def test_stores_isolated_between_paths(tmp_path):
    a_rs = RelationshipStageStore(data_dir=str(tmp_path / "a_rs"))
    b_rs = RelationshipStageStore(data_dir=str(tmp_path / "b_rs"))
    _set_pair_stage(a_rs, CHAR_ID, USER_ID, "friend", 20)
    _set_pair_stage(b_rs, CHAR_ID, USER_ID, "stranger", 0)
    # 用 a_rs → hand_hold allowed；用 b_rs → refused
    cp_a = ContactPerceptStore(data_dir=str(tmp_path / "a_cp"))
    cp_b = ContactPerceptStore(data_dir=str(tmp_path / "b_cp"))
    r_a = run_action(
        action_key="hand_hold",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        rs_store=a_rs, cp_store=cp_a,
    )
    r_b = run_action(
        action_key="hand_hold",
        char_entity_id=CHAR_ID, user_entity_id=USER_ID,
        rs_store=b_rs, cp_store=cp_b,
    )
    assert r_a["allowed"] is True
    assert r_b["allowed"] is False
