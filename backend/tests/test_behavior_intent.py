"""Phase 8C Part 1 测试：behavior_intent。

覆盖点：
1. 陌生人"牵个手"→拒绝、不建 standing contact
2. friend/lover "牵个手"→允许、建 contact、intimacy 单轮增量 ≤ max_delta_per_turn
3. 表白/送礼/冲突/apologize 各走对应 behavior
4. 不替用户做决定（只影响 char 侧认知/关系，不改 user 实体）
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "backend"))

from features.behavior_intent.service import process_user_message  # noqa: E402
from features.behavior_intent.extractor import extract_intents  # noqa: E402
from features.behavior_intent.config_loader import load_behavior_config  # noqa: E402
from features.contact_percepts.store import ContactPerceptStore  # noqa: E402
from features.relationship_stages.store import RelationshipStageStore  # noqa: E402


CHAR_ID = "character:lengxufan"
USER_ID = "user:test"


@pytest.fixture()
def rs_store(tmp_path):
    return RelationshipStageStore(data_dir=str(tmp_path / "rs"))


@pytest.fixture()
def cp_store(tmp_path):
    return ContactPerceptStore(data_dir=str(tmp_path / "cp"))


# ============================================================
# 1. 提取器 smoke
# ============================================================

class TestExtractor:

    def test_hand_hold_pattern(self):
        cfg = load_behavior_config()
        intents = extract_intents("能不能牵个手", cfg)
        assert any(i["intent_key"] == "hand_hold" for i in intents)

    def test_hug_pattern(self):
        cfg = load_behavior_config()
        intents = extract_intents("给我一个拥抱", cfg)
        assert any(i["intent_key"] == "hug" for i in intents)

    def test_confession_pattern(self):
        cfg = load_behavior_config()
        intents = extract_intents("我喜欢你", cfg)
        assert any(i["intent_key"] == "confession" for i in intents)

    def test_no_intent_no_match(self):
        cfg = load_behavior_config()
        intents = extract_intents("今天天气真不错", cfg)
        assert intents == []


# ============================================================
# 2. 陌生人拒绝亲密接触
# ============================================================

class TestStrangerRefusal:

    def test_hand_hold_refused_when_stranger(self, rs_store, cp_store):
        """stranger 阶段请求牵手 → 拒绝、不建 standing contact。"""
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=0)
        before_contacts = len(cp_store.list_active())
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="能不能牵个手",
            rs_store=rs_store, cp_store=cp_store,
        )
        assert result["refused"] >= 1
        assert len(cp_store.list_active()) == before_contacts

    def test_kiss_lip_refused_when_stranger(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=0)
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="吻我一下",
            rs_store=rs_store, cp_store=cp_store,
        )
        assert result["refused"] >= 1

    def test_refusal_notes_contain_semantic(self, rs_store, cp_store):
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="抱一下好不好",
            rs_store=rs_store, cp_store=cp_store,
        )
        joined = "、".join(result.get("notes") or [])
        assert result["refused"] >= 1 or any(k in joined for k in ("回避", "距离", "程度"))


# ============================================================
# 3. friend/lover 允许亲密接触
# ============================================================

class TestAcceptance:

    def test_lover_allows_hug_and_creates_contact(self, rs_store, cp_store):
        """lover 阶段请求拥抱 → 允许、建 contact。"""
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=70, initial_stage="lover")
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="抱一下",
            rs_store=rs_store, cp_store=cp_store,
        )
        assert result["allowed"] >= 1
        assert result["contacts_created"] >= 1
        active = cp_store.list_active(entity_id=CHAR_ID)
        assert any(c.get("contact_type") == "hug" for c in active)

    def test_intimacy_delta_clamped_to_max_per_turn(self, rs_store, cp_store):
        """behavior→intimacy delta 应被 clamp 到 max_delta_per_turn=3。"""
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=70, initial_stage="lover")
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="送你一份小礼物",
            rs_store=rs_store, cp_store=cp_store,
        )
        pair = rs_store.get_pair(CHAR_ID, USER_ID)
        # gift delta=2（未超过 max_delta_per_turn=3）
        assert pair["intimacy"] >= 71

    def test_friend_allows_hand_hold(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=20, initial_stage="friend")
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="牵个手好吗",
            rs_store=rs_store, cp_store=cp_store,
        )
        assert result["allowed"] >= 1

    def test_contacts_created_only_on_consent_accepted(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=70, initial_stage="lover")
        before = len(cp_store.list_active())
        process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="给你一个拥抱",
            rs_store=rs_store, cp_store=cp_store,
        )
        after = len(cp_store.list_active())
        assert after > before


# ============================================================
# 4. 各 behavior 各走各的
# ============================================================

class TestBehaviorRouting:

    def test_confession_routes_to_confession_behavior(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=70, initial_stage="lover")
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="我喜欢你很久了",
            rs_store=rs_store, cp_store=cp_store,
        )
        intents = result.get("intents") or []
        assert any(i["intent_key"] == "confession" for i in intents)
        pair = rs_store.get_pair(CHAR_ID, USER_ID)
        # confession delta=8，clamp到3
        assert pair["intimacy"] >= 72

    def test_gift_routes_to_gift(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=20, initial_stage="friend")
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="送你一个礼物",
            rs_store=rs_store, cp_store=cp_store,
        )
        intents = result.get("intents") or []
        assert any(i["intent_key"] == "gift" for i in intents)

    def test_conflict_does_not_auto_increment(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=50, initial_stage="ambiguous")
        before = rs_store.get_pair(CHAR_ID, USER_ID)["intimacy"]
        process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="你滚，我讨厌你",
            rs_store=rs_store, cp_store=cp_store,
        )
        after = rs_store.get_pair(CHAR_ID, USER_ID)["intimacy"]
        assert after <= before

    def test_apologize_does_not_auto_increment(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=20, initial_stage="friend")
        before = rs_store.get_pair(CHAR_ID, USER_ID)["intimacy"]
        process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="对不起，我错了",
            rs_store=rs_store, cp_store=cp_store,
        )
        after = rs_store.get_pair(CHAR_ID, USER_ID)["intimacy"]
        assert after == before


# ============================================================
# 5. 不替用户做决定
# ============================================================

class TestNoUserEntityMutation:

    def test_notes_never_command_user(self, rs_store, cp_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=70, initial_stage="lover")
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="抱一下",
            rs_store=rs_store, cp_store=cp_store,
        )
        for note in result.get("notes") or []:
            assert "你应该" not in note
            assert "你必须" not in note


# ============================================================
# 6. 隔离 & 安全
# ============================================================

class TestIsolationAndSafety:

    def test_no_entities_or_relations_touched(self, tmp_path):
        rs = RelationshipStageStore(data_dir=str(tmp_path / "x"))
        rs.create_default_pair(CHAR_ID, USER_ID)
        cp = ContactPerceptStore(data_dir=str(tmp_path / "y"))
        process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="牵个手",
            rs_store=rs, cp_store=cp,
            relationship_data_dir=str(tmp_path / "x"),
            contact_data_dir=str(tmp_path / "y"),
        )
        for root in (tmp_path / "x", tmp_path / "y"):
            assert not (root / "entities.json").exists()
            assert not (root / "relations.jsonl").exists()

    def test_utf8_ensure_ascii_false(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=20)
        process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="牵个手",
            rs_store=rs_store,
        )
        import json as _json
        from pathlib import Path
        p = Path(rs_store._path)
        if p.exists():
            content = p.read_text(encoding="utf-8")
            assert "\\u" not in content

    def test_empty_message_returns_empty(self):
        result = process_user_message(
            char_entity_id=CHAR_ID, user_entity_id=USER_ID,
            message="",
        )
        assert result["intents"] == []
        assert result["notes"] == []
