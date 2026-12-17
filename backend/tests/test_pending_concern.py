"""pending_concern 最小 MVP 测试。

硬约束验证：
- 不读 secrets / identity_core
- 不写 entities.json / relations.jsonl
- UTF-8 ensure_ascii=False
- 全部 tmp_path 隔离
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from typing import Any, Dict, List, Mapping

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def _reload_pending_concern_config():
    """每个测试前强制 reload 配置，确保用最新的 trigger_patterns / resolve_signals。"""
    from features.pending_concern.config_loader import reload_pending_concern_config
    reload_pending_concern_config()


# ---- fixtures ----

@pytest.fixture
def pc_store(tmp_path):
    from features.pending_concern.store import PendingConcernStore
    return PendingConcernStore(data_dir=str(tmp_path))


@pytest.fixture
def tmp_events_jsonl(tmp_path):
    """创建空的 events.jsonl 占位文件（不依赖真实 EventService）。"""
    p = tmp_path / "events.jsonl"
    p.write_text("", encoding="utf-8")
    return str(p)


# ---- helpers ----

class _FakeEventsService:
    """极简 mock EventService，只记录 append_event 调用。"""
    def __init__(self):
        self.calls: List[Dict[str, Any]] = []

    def append_event(self, **kwargs):
        self.calls.append(dict(kwargs))
        # 返回一个 mock event 带 event_id
        class _Evt:
            event_id = f"evt_{uuid.uuid4().hex[:8]}"
        return _Evt()


class _FakeMemoryService:
    """极简 mock MemoryService。"""
    def __init__(self):
        self.calls: List[Dict[str, Any]] = []

    def remember(self, **kwargs):
        self.calls.append(dict(kwargs))
        return {"memory_id": f"mem_{uuid.uuid4().hex[:8]}"}


class _FakeRelationshipService:
    """极简 mock RelationshipService：advance_intimacy_from_behavior / get_stage / adjust_intimacy。"""
    def __init__(self):
        self.adv_calls: List[Dict[str, Any]] = []
        self.get_stage_calls: List[Dict[str, Any]] = []
        self.intimacy = 30  # 初始 intimacy

    def get_stage(self, a, b, data_dir=None, **kw):
        self.get_stage_calls.append({"a": a, "b": b})
        return {"intimacy": self.intimacy, "stage": "stranger", "label": "陌生人"}

    def advance_intimacy_from_behavior(self, *args, **kwargs):
        self.adv_calls.append({"args": args, "kwargs": kwargs})
        return {"changed": False, "intimacy_delta_applied": 0}

    def adjust_intimacy(self, a, b, *, delta, reason="", event_id="", **kw):
        # 受 max_delta_per_turn clamp（relationship_stages.json 默认 3）
        max_delta = 3
        d = max(-max_delta, min(max_delta, delta))
        self.intimacy = max(0, min(100, self.intimacy + d))
        self.adv_calls.append({"adjust_intimacy": d, "reason": reason})
        return {"intimacy_delta_applied": d, "new_intimacy": self.intimacy}


def _find_event(events_service, action_type):
    """从 mock events 里找指定 action_type 的调用。"""
    for c in events_service.calls:
        if str(c.get("action_type") or "") == action_type:
            return c
    return None


# ======================================================================
# 测试 1：trigger 创建 concern + 重复提及合并去重（observer/user 双向）
# ======================================================================

class TestObservationTriggerAndDedup:
    def test_cold_foot_trigger_user_is_subject(self, pc_store, tmp_path):
        """user 说"光脚地板凉" → observer=char 创建 concern（char 观察到 user 光脚）。"""
        from features.pending_concern.service import record_observation

        events = _FakeEventsService()
        result = record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉啊",
            source_event_id="evt_test1",
            turn=5,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )

        assert "cold_foot" in result["hits"]
        assert result["created"] == 1
        assert result["updated"] == 0
        assert "pending_concern_created" in result["events_appended"]

        # 系统事件正确
        evt = _find_event(events, "pending_concern_created")
        assert evt is not None
        assert evt["payload"]["observer_entity_id"] == "character:lengxufan"
        assert evt["payload"]["subject_entity_id"] == "user:alice"
        assert evt["payload"]["concern_type"] == "cold_foot"

        # store 里有 1 条 open
        assert pc_store.count_open() == 1
        open_list = pc_store.get_open_for_observer("character:lengxufan")
        assert len(open_list) == 1
        assert open_list[0]["status"] == "open"

    def test_duplicate_mentions_merge(self, pc_store, tmp_path):
        """同一 observer+subject+concern_type 重复提及合并去重，不追加重复事件。"""
        from features.pending_concern.service import record_observation

        events = _FakeEventsService()
        # 第一次
        r1 = record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_1",
            turn=5,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        assert r1["created"] == 1
        assert r1["updated"] == 0

        # 第二次（不同的 user_event_id，同一 message 模式）
        r2 = record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="地板太凉了，我没穿鞋",
            source_event_id="evt_2",
            turn=6,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        assert r2["created"] == 0   # 不新建
        assert r2["updated"] == 1   # 去重合并
        # pending_concern_created 事件应该只追加了 1 次（第一次）
        created_events = [c for c in events.calls if c.get("action_type") == "pending_concern_created"]
        assert len(created_events) == 1
        assert pc_store.count_open() == 1

    def test_subject_filter_char_vs_user(self, pc_store, tmp_path):
        """trigger_patterns.subject 过滤：当 subject 是 char:* 时，只有 subject=["char"] 的 pattern 会触发。"""
        from features.pending_concern.service import record_observation

        events = _FakeEventsService()
        # 这里 subject 是 char → subject_target="char" → 只有 patterns 里 subject 包含 "char" 的才触发
        result = record_observation(
            observer_entity_id="user:alice",
            subject_entity_id="character:lengxufan",
            message="他手很凉",
            source_event_id="evt_x",
            turn=3,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        # cold_hand 的 subject=["char","user"] → 包含 "char" → 能命中
        assert result["created"] == 1
        concern = pc_store.get_open_for_observer("user:alice")[0]
        assert concern["subject_entity_id"] == "character:lengxufan"


# ======================================================================
# 测试 2：resolve 检测 + relationship intimacy 微调 + memory 写 + 事件追加
# ======================================================================

class TestResolveAndSideEffects:
    def test_resolve_via_scene_props_visible_items(self, pc_store, tmp_path):
        """scene 里 visible_items 出现"地毯"→ cold_foot 类型 concern resolved。"""
        from features.pending_concern.service import record_observation, maybe_resolve

        events = _FakeEventsService()
        memory = _FakeMemoryService()
        rs = _FakeRelationshipService()

        # 先创建 concern
        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_create",
            turn=5,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )

        # 然后 scene 出现地毯
        scene_props = {"visible_items": ["地毯", "餐桌", "沙发"], "environment": "客厅"}
        resolve_result = maybe_resolve(
            subject_entity_id="user:alice",
            message="我铺了个地毯",
            scene_props=scene_props,
            source_event_id="evt_resolve",
            turn=6,
            store=pc_store,
            events_service=events,
            memory_service=memory,
            relationship_service=rs,
            data_dir=str(tmp_path),
        )

        assert len(resolve_result["resolved"]) == 1
        assert "pending_concern_resolved" in resolve_result["events_appended"]

        resolved_concern = resolve_result["resolved"][0]
        assert resolved_concern["status"] == "resolved"
        assert resolved_concern["resolved_by_event_id"] == "evt_resolve"
        assert resolved_concern["resolved_at_turn"] == 6

        # 系统事件
        evt = _find_event(events, "pending_concern_resolved")
        assert evt is not None
        assert evt["payload"]["resolved_by_event_id"] == "evt_resolve"
        assert evt["payload"]["resolve_bonus_applied"] > 0

        # intimacy 微调（adjust_intimacy 被调用，delta clamp 在 FakeRelationshipService 里模拟）
        # resolve_result 的 resolution_details 里 bonus_applied 应该是 +1
        detail = resolve_result["resolution_details"][0]
        assert detail["concern_type"] == "cold_foot"
        assert detail["bonus_applied"] == 1  # resolve_bonus 默认 +1
        assert detail["memory_written"] is True

        # memory 写入验证
        mem_call = memory.calls[-1]
        assert mem_call["tags"] == ("pending_concern_resolved",)
        assert mem_call["anchor"]["origin"] == "pending_concern"
        assert mem_call["anchor"]["concern_id"] == resolved_concern["concern_id"]

    def test_intimacy_delta_clamped(self, pc_store, tmp_path):
        """resolve_bonus 受 max_delta_per_turn clamp（relationship_stages 默认 3）。"""
        from features.pending_concern.service import record_observation, maybe_resolve

        events = _FakeEventsService()
        rs = _FakeRelationshipService()

        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="手很凉",
            source_event_id="evt_x",
            turn=10,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )

        resolve_result = maybe_resolve(
            subject_entity_id="user:alice",
            message="戴上手套了",
            scene_props={"visible_items": ["手套"]},
            source_event_id="evt_y",
            turn=11,
            store=pc_store,
            events_service=events,
            relationship_service=rs,
            data_dir=str(tmp_path),
        )

        assert len(resolve_result["resolved"]) == 1
        # adjust_intimacy 实际只调了 1 次（resolve_bonus 默认 1），clamp 到 max_delta=3 后仍为 1
        adjust_calls = [c for c in rs.adv_calls if "adjust_intimacy" in c]
        assert len(adjust_calls) == 1
        assert adjust_calls[0]["adjust_intimacy"] == 1

    def test_resolve_does_not_apply_to_subject_of_other_observer(self, pc_store, tmp_path):
        """只有 observer=当前 observer 的 concern 会被 resolve；subject 视角不会被动触发。"""
        from features.pending_concern.service import record_observation, maybe_resolve

        events = _FakeEventsService()

        # observer=user 观察到 char 咳嗽
        record_observation(
            observer_entity_id="user:alice",
            subject_entity_id="character:lengxufan",
            message="他咳嗽了几声",
            source_event_id="evt_a",
            turn=1,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )

        # 然后用 subject=alice 去 resolve（错方向）—— 不会 resolve
        bad_resolve = maybe_resolve(
            subject_entity_id="user:alice",
            message="他没事了",
            scene_props={"visible_items": []},
            source_event_id="evt_bad",
            turn=2,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        assert len(bad_resolve["resolved"]) == 0

        # 正确方向：subject=char 有变化
        good_resolve = maybe_resolve(
            subject_entity_id="character:lengxufan",
            message="买了药",
            scene_props={"visible_items": ["感冒药"]},
            source_event_id="evt_good",
            turn=2,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        assert len(good_resolve["resolved"]) == 1
        assert good_resolve["resolved"][0]["status"] == "resolved"


# ======================================================================
# 测试 3：observer-only —— notes 渲染隔离
# ======================================================================

class TestObserverOnlyIsolation:
    def test_render_notes_only_for_observer(self, pc_store, tmp_path):
        """char 的 prompt 里能看到自己观察到的；user 侧（subject）不会收到别人的 notes。"""
        from features.pending_concern.service import record_observation, render_concern_notes

        events = _FakeEventsService()

        # char 观察 user 的关切
        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_a",
            turn=1,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )

        # char 作为 observer 能看到
        char_notes = render_concern_notes(
            observer_entity_id="character:lengxufan",
            turn=1,
            store=pc_store,
            data_dir=str(tmp_path),
        )
        assert len(char_notes) == 1
        assert char_notes[0]["status"] == "open"

        # subject（user:alice）作为 observer——应该看不到（因为 observer 是 char）
        user_notes = render_concern_notes(
            observer_entity_id="user:alice",
            turn=1,
            store=pc_store,
            data_dir=str(tmp_path),
        )
        assert len(user_notes) == 0  # alice 没观察过谁，所以没有 notes

        # 反向：user 也观察了 char
        record_observation(
            observer_entity_id="user:alice",
            subject_entity_id="character:lengxufan",
            message="他手很凉",
            source_event_id="evt_b",
            turn=2,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        user_notes = render_concern_notes(
            observer_entity_id="user:alice",
            turn=2,
            store=pc_store,
            data_dir=str(tmp_path),
        )
        assert len(user_notes) == 1

    def test_notes_no_concern_id_or_raw_numbers(self, pc_store, tmp_path):
        """render_concern_notes 输出不含 concern_id / 原始数字。"""
        from features.pending_concern.service import record_observation, render_concern_notes

        events = _FakeEventsService()
        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_a",
            turn=1,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        notes = render_concern_notes(
            observer_entity_id="character:lengxufan",
            turn=1,
            store=pc_store,
            data_dir=str(tmp_path),
        )
        text = notes[0]["text"]
        assert "concern_id" not in text.lower()
        assert "conc_" not in text
        # 不含数字（ttl、turn 等）
        for ch in text:
            assert not ch.isdigit(), f"notes 包含数字: {text}"


# ======================================================================
# 测试 4：ttl 超期 expired
# ======================================================================

class TestTTLExpiry:
    def test_expire_overdue_turns(self, pc_store, tmp_path):
        """超过 ttl_turns 的 open concern 标 expired；不追加事件。"""
        from features.pending_concern.service import record_observation, expire_overdue

        events = _FakeEventsService()

        # turn=1 创建
        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_a",
            turn=1,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )

        # ttl_turns=20，当前 turn=10 → 未过期
        expired = expire_overdue(current_turn=10, store=pc_store, ttl_turns=20, data_dir=str(tmp_path))
        assert expired == 0
        assert pc_store.count_open() == 1

        # 当前 turn=25 → 过期
        expired = expire_overdue(current_turn=25, store=pc_store, ttl_turns=20, data_dir=str(tmp_path))
        assert expired == 1
        assert pc_store.count_open() == 0  # 没有 open 了

        # expired concern 不出现在 render_notes 里
        notes = []
        for c in pc_store.all():
            if c["status"] == "expired":
                notes.append(c)
        assert len(notes) == 1

    def test_expired_not_rendered_in_notes(self, pc_store, tmp_path):
        """expired concern 不出现在 render_concern_notes 输出。"""
        from features.pending_concern.service import record_observation, expire_overdue, render_concern_notes

        events = _FakeEventsService()
        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_a",
            turn=1,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        expire_overdue(current_turn=25, store=pc_store, ttl_turns=20, data_dir=str(tmp_path))

        notes = render_concern_notes(
            observer_entity_id="character:lengxufan",
            turn=25,
            store=pc_store,
            data_dir=str(tmp_path),
        )
        assert len(notes) == 0  # expired 不出现在 notes 里

    def test_expired_no_event_appended(self, pc_store, tmp_path):
        """expire_overdue 不追加任何系统事件（只更新 store）。"""
        from features.pending_concern.service import record_observation, expire_overdue

        events = _FakeEventsService()
        record_observation(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            message="光脚地板凉",
            source_event_id="evt_a",
            turn=1,
            store=pc_store,
            events_service=events,
            data_dir=str(tmp_path),
        )
        created_events_before = len(events.calls)  # 1 条 pending_concern_created

        expire_overdue(current_turn=25, store=pc_store, ttl_turns=20, data_dir=str(tmp_path))

        # expired 不追加事件 → events.calls 长度不变
        assert len(events.calls) == created_events_before


# ======================================================================
# 测试 5/6/7：硬约束 + verify_integrity
# ======================================================================

class TestHardConstraints:
    def test_store_utf8_ensure_ascii_false(self, tmp_path):
        """JSON 存储必须是 UTF-8 + ensure_ascii=False（中文描述不应被转义成 \\uXXXX）。"""
        from features.pending_concern.store import PendingConcernStore
        store = PendingConcernStore(data_dir=str(tmp_path))
        store.upsert_concern(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            concern_type="cold_foot",
            description="对方没穿鞋，地板凉",
            source_event_id="evt_test",
            current_turn=5,
        )
        # 直接读文件
        path = os.path.join(str(tmp_path), "pending_concerns.json")
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
        # ensure_ascii=False → 中文原样存在
        assert "地板凉" in raw

    def test_store_no_entities_or_relations_write(self, tmp_path):
        """store 不写 entities.json / relations.jsonl。"""
        from features.pending_concern.store import PendingConcernStore
        store = PendingConcernStore(data_dir=str(tmp_path))
        store.upsert_concern(
            observer_entity_id="character:lengxufan",
            subject_entity_id="user:alice",
            concern_type="cold_foot",
            description="test",
            source_event_id="evt",
            current_turn=1,
        )
        # entities.json / relations.jsonl 不应出现
        entities_path = os.path.join(str(tmp_path), "entities.json")
        relations_path = os.path.join(str(tmp_path), "relations.jsonl")
        assert not os.path.exists(entities_path)
        assert not os.path.exists(relations_path)

    def test_verify_integrity_real_orchestrator(self, tmp_path):
        """真实 orchestrator 的 handle_chat + verify_integrity 通过（端到端最小验证）。"""
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

        from orchestrator import build_orchestrator

        orch = build_orchestrator(
            data_dir=str(tmp_path),
        )

        # init identity
        orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

        # 跑一轮包含 trigger 关键词的 handle_chat
        result1 = orch.handle_chat(
            user_id="alice",
            char_id="lengxufan",
            message="光脚地板凉啊",
        )
        assert isinstance(result1, dict)
        assert "reply" in result1

        # 跑第二轮 resolve
        result2 = orch.handle_chat(
            user_id="alice",
            char_id="lengxufan",
            message="我铺了个地毯",
        )
        assert isinstance(result2, dict)
        assert "reply" in result2

        # verify_integrity
        assert orch.verify_integrity() is True

        # trace 里有 pending_concern
        trace1 = result1.get("trace") or []
        pc_traces = [t for t in trace1 if t.get("stage") == "pending_concern"]
        assert len(pc_traces) >= 1
        first_pc = pc_traces[0]
        assert "created" in first_pc
        assert "expired" in first_pc
        assert "resolved" in first_pc

        # trace 里有 behavior_intent（Part 0 排查需要的）
        bi_traces = [t for t in trace1 if t.get("stage") == "behavior_intent"]
        if bi_traces:
            bi = bi_traces[0]
            print(f"\n[behavior_intent trace] allowed={bi.get('allowed')}, refused={bi.get('refused')}, action_keys={bi.get('action_keys')}")
            # 不硬断言 eat 状态——Part 0 只排查，不强行改

        # pending_concerns.json 存在
        pc_path = os.path.join(str(tmp_path), "pending_concerns.json")
        assert os.path.exists(pc_path)
        with open(pc_path, "r", encoding="utf-8") as fh:
            pc_data = json.load(fh)
        assert "concerns" in pc_data
        concerns = pc_data["concerns"]
        assert len(concerns) >= 1
        # 至少一个 open 或 resolved
        statuses = {c["status"] for c in concerns}
        assert statuses & {"open", "resolved", "expired"}


# ======================================================================
# 端到端：prompt 里 PENDING_CONCERN_LINE 渲染
# ======================================================================

class TestPromptIntegration:
    def test_pending_concern_line_in_prompt_when_notes_exist(self, tmp_path):
        """当 pending_concern_notes 非空时，prompt 里有语义化段。"""
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

        from orchestrator import build_orchestrator

        orch = build_orchestrator(
            data_dir=str(tmp_path),
        )
        orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

        # 触发 pending_concern
        result = orch.handle_chat(
            user_id="alice",
            char_id="lengxufan",
            message="你看她光着脚，地板凉",
        )
        assert "reply" in result

        # trace 里 pending_concern 有 created > 0
        trace = result.get("trace") or []
        pc_trace = next((t for t in trace if t.get("stage") == "pending_concern"), None)
        assert pc_trace is not None
        assert pc_trace.get("created", 0) > 0, "expect at least one pending_concern created"


# ======================================================================
# action_types 白名单验证
# ======================================================================

class TestActionTypeWhitelist:
    def test_event_action_types_whitelist_contains_pending_concern(self):
        """event_action_types.json 白名单包含 pending_concern_created / pending_concern_resolved。"""
        import paths
        import json as _json
        cfg_path = os.path.join(paths.CONFIG_DIR, "event_action_types.json")
        with open(cfg_path, "r", encoding="utf-8") as fh:
            data = _json.load(fh)
        whitelist = data.get("known_action_types") or []
        assert "pending_concern_created" in whitelist
        assert "pending_concern_resolved" in whitelist


# ======================================================================
# pending_concern.json 配置完整性
# ======================================================================

class TestConfigIntegrity:
    def test_pending_concern_config_loadable(self):
        """config_loader 能正常加载；配置里 trigger_patterns / resolve_signals 非空。"""
        from features.pending_concern.config_loader import load_pending_concern_config
        cfg = load_pending_concern_config()
        assert cfg["enabled"] is True
        assert int(cfg["ttl_turns"]) > 0
        assert int(cfg["max_open"]) > 0
        assert cfg["trigger_patterns"], "trigger_patterns 不应为空"
        assert cfg["resolve_signals"], "resolve_signals 不应为空"

    def test_store_data_dir_is_v2_data_dir_default(self, tmp_path):
        """store 默认走 paths.V2_DATA_DIR；显式 data_dir 优先。"""
        import paths
        from features.pending_concern.store import PendingConcernStore
        # 显式 data_dir
        store = PendingConcernStore(data_dir=str(tmp_path))
        assert store._dir == os.path.abspath(str(tmp_path))
        # 用默认
        store2 = PendingConcernStore()
        assert store2._dir == paths.V2_DATA_DIR
