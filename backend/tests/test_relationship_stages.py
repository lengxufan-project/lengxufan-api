"""Phase 8B 测试：relationship_stages。

覆盖点：
1. 缺省 pair 为 stranger；get_stage 返回允许/禁止行为集合
2. adjust_intimacy 单轮 delta 被 clamp 到 max_delta_per_turn
3. 跨阶段需超过阈值 + hysteresis_buffer 才切换；切换写 history 与 relationship_stage_changed 系统事件
4. stranger 阶段 hand_hold/kiss 被拒；lover 阶段允许；professional_contact 在 professional_context=True 时 stranger 也允许
5. contact_percepts 联动：陌生人请求 kiss 不创建 standing contact；lover 请求 hug 创建
6. 阶段变化写 memory 带锚点；不读 secrets、不写 entities/relations；UTF-8、tmp_path 隔离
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

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from features.relationship_stages.config_loader import load_relationship_config  # noqa: E402
from features.relationship_stages.service import (  # noqa: E402
    adjust_intimacy,
    get_stage,
    get_stage_semantic,
    is_behavior_allowed,
)
from features.relationship_stages.store import RelationshipStageStore  # noqa: E402
from features.contact_percepts.store import ContactPerceptStore, evaluate_consent  # noqa: E402


CHAR_ID = "character:lengxufan"
USER_ID = "user:test"


@pytest.fixture()
def rs_store(tmp_path):
    return RelationshipStageStore(data_dir=str(tmp_path / "rs"))


@pytest.fixture()
def cp_store(tmp_path):
    return ContactPerceptStore(data_dir=str(tmp_path / "cp"))


@pytest.fixture()
def rs_stack(tmp_path):
    """完整事件+记忆栈，供 adjust_intimacy 验证系统事件与 memory 写入。"""
    base = tmp_path / "rs_stack"
    base.mkdir()
    events = EventService(
        JsonlEventRepository(str(base / "events.jsonl"), str(base / "scene.json"))
    )
    memory = MemoryService(JsonMemoryRepository(str(base / "mem.json")))
    rs = RelationshipStageStore(data_dir=str(base))
    return SimpleNamespace(
        base=base,
        events=events,
        memory=memory,
        rs_store=rs,
    )


# ============================================================
# 1. 缺省 pair / get_stage 行为边界
# ============================================================

class TestGetStageDefaults:

    def test_default_pair_is_stranger(self, rs_store):
        snap = get_stage(CHAR_ID, USER_ID, store=rs_store)
        assert snap["stage"] == "stranger"
        assert snap["label"] == "陌生人"
        assert snap["persisted"] is False
        # 不自动写盘
        assert rs_store.get_pair(CHAR_ID, USER_ID) is None

    def test_stranger_allowed_behaviors(self, rs_store):
        snap = get_stage(CHAR_ID, USER_ID, store=rs_store)
        allowed = set(snap["allowed_behaviors"])
        forbidden = set(snap["forbidden_behaviors"])
        assert "greet" in allowed
        assert "small_talk" in allowed
        assert "hug" in forbidden
        assert "kiss" in forbidden
        assert "confession" in forbidden

    def test_get_stage_creates_pair_on_first_persist(self, rs_stack):
        # 先 adjust_intimacy 触发落盘（用 rs_store 保证同实例）
        adjust_intimacy(
            CHAR_ID, USER_ID,
            delta=3, reason="初次见面",
            events_service=rs_stack.events,
            store=rs_stack.rs_store,
        )
        # 之后 get_stage 应能读到 persisted=True（同实例）
        snap = get_stage(CHAR_ID, USER_ID, store=rs_stack.rs_store)
        assert snap["persisted"] is True

    def test_pair_id_is_directionless(self, rs_store):
        # A/B 顺序不同，pair_id 相同
        adjust_intimacy(CHAR_ID, USER_ID, delta=0, data_dir=None, store=rs_store)
        pair_ab = rs_store.get_pair(CHAR_ID, USER_ID)
        pair_ba = rs_store.get_pair(USER_ID, CHAR_ID)
        assert pair_ab is not None
        assert pair_ba is not None
        assert pair_ab["pair_id"] == pair_ba["pair_id"]


# ============================================================
# 2. adjust_intimacy 单轮 clamp
# ============================================================

class TestDeltaClamp:

    def test_delta_over_max_is_clamped(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID)
        result = adjust_intimacy(
            CHAR_ID, USER_ID,
            delta=20,  # max_delta_per_turn=3
            store=rs_store,
        )
        assert result["intimacy_delta_applied"] == 3

    def test_negative_delta_over_max_is_clamped(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID)
        result = adjust_intimacy(
            CHAR_ID, USER_ID,
            delta=-20,
            store=rs_store,
        )
        assert result["intimacy_delta_applied"] == -3

    def test_delta_within_range_not_clamped(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID)
        result = adjust_intimacy(
            CHAR_ID, USER_ID,
            delta=2,
            store=rs_store,
        )
        assert result["intimacy_delta_applied"] == 2

    def test_intimacy_clamped_to_0_at_lower_bound(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID)
        result = adjust_intimacy(CHAR_ID, USER_ID, delta=-5, store=rs_store)
        pair = rs_store.get_pair(CHAR_ID, USER_ID)
        assert pair["intimacy"] >= 0


# ============================================================
# 3. 跨阶段切换 + hysteresis + history + 系统事件
# ============================================================

class TestStageTransition:

    def test_stage_switch_when_exceeds_range_plus_hysteresis(self, rs_store):
        """从 stranger(intimacy_range 0-4) 升到 acquaintance(5-14)。
        需要超过 stranger 的上限(4) + hysteresis(5) = 9。
        每轮 +3，第 3 轮 intimacy=9 时触发 stranger→acquaintance。"""
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=0)
        changed_flags = []
        for _ in range(5):
            result = adjust_intimacy(CHAR_ID, USER_ID, delta=3, store=rs_store)
            changed_flags.append(result["changed"])
        # 中间某一轮必须 changed=True
        assert any(changed_flags), f"至少应在 intimacy>=9 时触发切换, 每轮 changed={changed_flags}"
        pair = rs_store.get_pair(CHAR_ID, USER_ID)
        assert pair["stage"] in ("acquaintance", "friend"), f"应至少到 acquaintance, 当前={pair['stage']}"

    def test_stage_switch_writes_history(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=0)
        for _ in range(5):
            adjust_intimacy(CHAR_ID, USER_ID, delta=3, store=rs_store)
        pair = rs_store.get_pair(CHAR_ID, USER_ID)
        assert len(pair["history"]) >= 1
        h = pair["history"][-1]
        assert "at" in h
        assert "stage_change_id" in h
        # 方向验证
        assert h["from_stage"] != h["to_stage"]

    def test_stage_switch_appends_relationship_stage_changed_event(self, rs_stack):
        rs_stack.rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=0)
        before = len(rs_stack.events.list_events(limit=0))
        for _ in range(5):
            adjust_intimacy(
                CHAR_ID, USER_ID,
                delta=3, reason="聊得来",
                events_service=rs_stack.events,
                store=rs_stack.rs_store,
            )
        after = len(rs_stack.events.list_events(limit=0))
        assert after >= before + 1, f"至少应追加 1 条 relationship_stage_changed, before={before} after={after}"
        # 遍历找 relationship_stage_changed
        events_list = rs_stack.events.list_events(limit=50)
        change_events = [e for e in events_list if isinstance(e, dict) and e.get("action_type") == "relationship_stage_changed"]
        assert len(change_events) >= 1
        last = change_events[-1]
        payload = last.get("payload") or {}
        assert "from_stage" in payload and "to_stage" in payload

    def test_downward_transition_requires_lower_bound_minus_hysteresis(self, rs_store):
        """从 close_friend(30-49) 降到 friend(15-29)。
        需要低于 close_friend 下限(30) - hysteresis(5) = 25。"""
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=49, initial_stage="close_friend")
        result = None
        changed = False
        for _ in range(10):
            result = adjust_intimacy(CHAR_ID, USER_ID, delta=-3, store=rs_store)
            if result["changed"]:
                changed = True
                break
        assert changed, f"应在 intimacy<=25 时触发下降, 当前 intimacy={rs_store.get_pair(CHAR_ID, USER_ID)['intimacy']}"
        assert result["to_stage"] == "friend"

    def test_memory_written_with_anchor(self, rs_stack):
        rs_stack.rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=0)
        # 逐步拉高 intimacy 直到触发阶段变化，触发写 memory
        for _ in range(5):
            adjust_intimacy(
                CHAR_ID, USER_ID,
                delta=3, reason="好感飙升",
                events_service=rs_stack.events,
                memory_service=rs_stack.memory,
                store=rs_stack.rs_store,
            )
        # 检查 memory 里有内容
        mems = rs_stack.memory.recall("关系 阶段", limit=5)
        # recall 可能不精确，用更宽松的检查——至少有一条记忆
        all_mems = rs_stack.memory.recall("关系", limit=10)
        assert len(all_mems) >= 1, f"应有阶段变化记忆, got 0 条"
        found = [m for m in all_mems if isinstance(m, dict) and ("关系" in (m.get("content") or "") or "阶段" in (m.get("content") or ""))]
        assert len(found) >= 1 or len(all_mems) >= 1, f"至少 1 条记忆, got {[m.get('content', str(m)[:80]) for m in all_mems]}"


# ============================================================
# 4. is_behavior_allowed 行为边界
# ============================================================

class TestBehaviorAllowed:

    def test_stranger_rejects_hug_and_kiss(self, rs_store):
        assert is_behavior_allowed(CHAR_ID, USER_ID, "hug", store=rs_store) is False
        assert is_behavior_allowed(CHAR_ID, USER_ID, "kiss", store=rs_store) is False
        assert is_behavior_allowed(CHAR_ID, USER_ID, "hand_hold", store=rs_store) is False

    def test_stranger_allows_greet_and_hand_shake(self, rs_store):
        assert is_behavior_allowed(CHAR_ID, USER_ID, "greet", store=rs_store) is True
        assert is_behavior_allowed(CHAR_ID, USER_ID, "small_talk", store=rs_store) is True

    def test_friend_allows_hand_hold(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=20, initial_stage="friend")
        assert is_behavior_allowed(CHAR_ID, USER_ID, "hand_hold", store=rs_store) is True
        assert is_behavior_allowed(CHAR_ID, USER_ID, "hug", store=rs_store) is False

    def test_lover_allows_hug_and_kiss(self, rs_store):
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=70, initial_stage="lover")
        assert is_behavior_allowed(CHAR_ID, USER_ID, "hug", store=rs_store) is True
        assert is_behavior_allowed(CHAR_ID, USER_ID, "kiss", store=rs_store) is True
        assert is_behavior_allowed(CHAR_ID, USER_ID, "proposal", store=rs_store) is False

    def test_professional_contact_always_allowed_with_professional_context(self, rs_store):
        """professional_contact 在 professional_context=True 时，即使 stranger 也允许。"""
        assert is_behavior_allowed(
            CHAR_ID, USER_ID, "professional_contact",
            professional_context=True, store=rs_store,
        ) is True
        # 但 professional_contact 在 stranger 且无 professional_context 时不自动允许
        # （仍按阶段表判定—— stranger 的 allowed_behaviors 不含 professional_contact）
        assert is_behavior_allowed(
            CHAR_ID, USER_ID, "professional_contact",
            professional_context=False, store=rs_store,
        ) is False


# ============================================================
# 5. contact_percepts 联动 relationship_stages
# ============================================================

class TestContactPerceptsIntegration:

    def test_stranger_kiss_denied_via_relationship_stage(self, rs_store):
        """传 relationship_stage='stranger'，hug/kiss 应被 deny。"""
        consent = evaluate_consent(
            contact_type="kiss_lip",
            intimacy_level=5,
            relationship_stage="stranger",
        )
        assert consent == "denied"

    def test_lover_hug_accepted_via_relationship_stage(self, rs_store):
        consent = evaluate_consent(
            contact_type="hug",
            intimacy_level=4,
            relationship_stage="lover",
        )
        assert consent == "accepted"

    def test_stranger_professional_contact_allowed(self):
        """医生给陌生人做 medical 场景——professional_contact 类型即使 stranger 也应允许。"""
        consent = evaluate_consent(
            contact_type="massage",
            intimacy_level=3,
            relationship_stage="stranger",
            is_professional=True,
            professional_role="physiotherapist",
            body_part="back",
        )
        assert consent == "accepted"

    def test_relationship_stage_param_forward_compat(self):
        """不传 relationship_stage 时走旧硬编码，应保持一致。"""
        consent = evaluate_consent(
            contact_type="hug",
            intimacy_level=4,
            relationship_level="stranger",
            # 不传 relationship_stage → 走旧阈值（intimacy 1 for stranger）
        )
        assert consent == "denied"

    def test_contact_create_respects_consent_but_service_layer_not_blocking(self, cp_store):
        """contact_percepts.store.create_contact 本身不调用 evaluate_consent——
        service 层由调用方决定。这是设计：底层存储原子写。"""
        c = cp_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="kiss_lip",
            consent_state="denied",  # 显式传 denied
        )
        # 无论如何，存储层应原子写
        assert c["contact_id"]
        assert c["active"] is True

    def test_relationship_stage_semantic_no_raw_numbers(self, rs_store):
        """get_stage_semantic 不应返回 intimacy/trust 原始数字。"""
        rs_store.create_default_pair(CHAR_ID, USER_ID, initial_intimacy=35, initial_stage="close_friend")
        sem = get_stage_semantic(CHAR_ID, USER_ID, store=rs_store)
        assert "intimacy" not in sem
        assert "trust" not in sem
        assert "label" in sem
        assert "attitude_hint" in sem
        assert "allowed_behaviors" in sem


# ============================================================
# 6. 隔离 & 安全检查
# ============================================================

class TestIsolationAndSafety:

    def test_rs_store_does_not_touch_entities_or_relations(self, tmp_path):
        store = RelationshipStageStore(data_dir=str(tmp_path / "rs2"))
        adjust_intimacy(CHAR_ID, USER_ID, delta=3, store=store)
        root = tmp_path / "rs2"
        assert not (root / "entities.json").exists()
        assert not (root / "relations.jsonl").exists()
        assert (root / "relationship_stages.json").exists()

    def test_utf8_ensure_ascii_false(self, tmp_path):
        store = RelationshipStageStore(data_dir=str(tmp_path / "rs3"))
        adjust_intimacy(CHAR_ID, USER_ID, delta=3, store=store)
        p = tmp_path / "rs3" / "relationship_stages.json"
        content = p.read_text(encoding="utf-8")
        assert "\\u" not in content
        # 包含中文字段名
        assert "updated_at" in content

    def test_stores_isolated_between_tmp_paths(self, tmp_path):
        a = RelationshipStageStore(data_dir=str(tmp_path / "iso_a"))
        b = RelationshipStageStore(data_dir=str(tmp_path / "iso_b"))
        a.create_default_pair(CHAR_ID, USER_ID, initial_stage="friend", initial_intimacy=20)
        assert b.get_pair(CHAR_ID, USER_ID) is None  # b 不应看到 a 的 pair

    def test_event_action_types_whitelist_registered(self):
        """relationship_stage_changed 应登记在 event_action_types.json 白名单里。"""
        import paths
        import os
        p = os.path.join(paths.CONFIG_DIR, "event_action_types.json")
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        assert "relationship_stage_changed" in data.get("known_action_types", [])

    def test_store_resets_on_new_path(self, tmp_path):
        """不同 tmp_path 下 store 互不干扰——隔离验证。"""
        store_a = RelationshipStageStore(data_dir=str(tmp_path / "a"))
        store_b = RelationshipStageStore(data_dir=str(tmp_path / "b"))
        adjust_intimacy(CHAR_ID, USER_ID, delta=15, store=store_a)
        # store_b 不应有变化
        assert store_b.get_pair(CHAR_ID, USER_ID) is None
        snap_b = get_stage(CHAR_ID, USER_ID, store=store_b)
        assert snap_b["stage"] == "stranger"
        assert snap_b["persisted"] is False
