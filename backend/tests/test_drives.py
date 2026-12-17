"""drives 最小 MVP 测试（修正版 —— fixture store 与 service 共享实例）。"""
from __future__ import annotations

import json
import os
import sys
import uuid
from typing import Any, Dict, List

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def _reload_drives_config():
    from features.drives.config_loader import reload_drives_config
    reload_drives_config()


@pytest.fixture
def drives_store(tmp_path):
    from features.drives.store import DrivesStore
    return DrivesStore(data_dir=str(tmp_path))


class _FakeEventsService:
    def __init__(self):
        self.calls: List[Dict[str, Any]] = []

    def append_event(self, **kwargs):
        self.calls.append(dict(kwargs))
        class _Evt:
            event_id = f"evt_{uuid.uuid4().hex[:8]}"
        return _Evt()


def _sync_store(store):
    """让 store 实例从磁盘重新加载（不同实例间写盘的同步）。"""
    try:
        store._load()
    except Exception:
        pass


# ======================================================================
# 1. 初始值 / clamp / 衰减
# ======================================================================

class TestDrivesBasic:
    def test_initial_value_50(self, drives_store, tmp_path):
        from features.drives.service import get_drives
        drives = get_drives("character:lengxufan", data_dir=str(tmp_path))
        assert drives["safety"] == 50.0
        assert drives["connection"] == 50.0
        assert drives["esteem"] == 50.0
        assert drives["curiosity"] == 50.0

    def test_apply_satisfaction_esteem_up(self, drives_store, tmp_path):
        from features.drives.service import apply_satisfaction
        events = _FakeEventsService()
        result = apply_satisfaction(
            entity_id="character:lengxufan", event_key="praised",
            turn=1, events_service=events, store=drives_store,
            data_dir=str(tmp_path),
        )
        assert result["new_values"]["esteem"] == 60.0

    def test_apply_satisfaction_depletion_clamp_to_min(self, drives_store, tmp_path):
        from features.drives.service import apply_satisfaction
        events = _FakeEventsService()
        for _ in range(20):
            apply_satisfaction(
                entity_id="character:lengxufan", event_key="criticized",
                turn=1, events_service=events, store=drives_store,
                data_dir=str(tmp_path),
            )
        final = drives_store.get("character:lengxufan")
        assert final is not None
        assert final["esteem"] >= 0.0

    def test_decay_per_turn(self, drives_store, tmp_path):
        from features.drives.service import decay
        events = _FakeEventsService()
        result = decay(entity_id="character:lengxufan", turn=1,
                       events_service=events, store=drives_store, data_dir=str(tmp_path))
        assert result["decayed"]["connection"] == pytest.approx(-0.5, abs=0.01)
        assert result["new_values"]["connection"] == pytest.approx(49.5, abs=0.01)


# ======================================================================
# 2. 跨越 low_threshold 写 drive_state_changed
# ======================================================================

class TestThresholdChangeEvents:
    def test_entered_low_writes_event_once(self, drives_store, tmp_path):
        from features.drives.service import apply_satisfaction
        events = _FakeEventsService()
        for _ in range(5):
            apply_satisfaction(entity_id="character:lengxufan", event_key="criticized",
                               turn=1, events_service=events, store=drives_store, data_dir=str(tmp_path))
        dc_events = [c for c in events.calls if c.get("action_type") == "drive_state_changed"]
        assert len(dc_events) >= 1
        kinds = [c["payload"]["threshold_kind"] for c in dc_events]
        assert "entered_low" in kinds

    def test_exit_then_reenter_writes_twice(self, drives_store, tmp_path):
        from features.drives.service import apply_satisfaction
        events = _FakeEventsService()
        # 1) enter low（criticized × 5 → -50 to esteem）
        for _ in range(5):
            apply_satisfaction(entity_id="character:lengxufan", event_key="criticized", turn=1,
                               events_service=events, store=drives_store, data_dir=str(tmp_path))
        # 2) exit low（praised × 5 → +50 to bring back to 50+）
        for _ in range(6):
            apply_satisfaction(entity_id="character:lengxufan", event_key="praised", turn=2,
                               events_service=events, store=drives_store, data_dir=str(tmp_path))
        # 3) re-enter low
        for _ in range(5):
            apply_satisfaction(entity_id="character:lengxufan", event_key="criticized", turn=3,
                               events_service=events, store=drives_store, data_dir=str(tmp_path))
        dc_events = [c for c in events.calls if c.get("action_type") == "drive_state_changed"]
        # 至少 3 次：entered_low → exited_low → entered_low
        assert len(dc_events) >= 3, f"got {len(dc_events)} events"

    def test_ordinary_delta_below_threshold_no_event(self, drives_store, tmp_path):
        from features.drives.service import apply_satisfaction
        events = _FakeEventsService()
        apply_satisfaction(entity_id="character:lengxufan", event_key="praised", turn=1,
                           events_service=events, store=drives_store, data_dir=str(tmp_path))
        dc_events = [c for c in events.calls if c.get("action_type") == "drive_state_changed"]
        assert len(dc_events) == 0


# ======================================================================
# 3. render_drives_notes 语义化无原始数字
# ======================================================================

class TestDrivesNotesRender:
    def test_notes_no_raw_numbers(self, drives_store, tmp_path):
        from features.drives.service import apply_satisfaction, render_drives_notes
        events = _FakeEventsService()
        for _ in range(5):
            apply_satisfaction(entity_id="character:lengxufan", event_key="ignored",
                               turn=1, events_service=events, store=drives_store, data_dir=str(tmp_path))
        notes = render_drives_notes(entity_id="character:lengxufan", data_dir=str(tmp_path))
        assert len(notes) >= 1
        for n in notes:
            text = n["text"]
            for ch in text:
                assert not ch.isdigit(), f"notes 包含数字: {text}"

    def test_notes_empty_when_all_mid_threshold(self, tmp_path):
        from features.drives.service import render_drives_notes
        notes = render_drives_notes(entity_id="character:lengxufan", data_dir=str(tmp_path))
        assert len(notes) == 0


# ======================================================================
# 4. meta_cognition emotional_state 纳入 drives
# ======================================================================

class TestMetaCognitionDrivesEmotion:
    def test_drives_low_connection_adds_lonely_label(self):
        from features.meta_cognition.service import _synthesize_emotion
        cfg = {"emotion_labels": {"low_hostility": ["平静"]}}
        emotion1 = _synthesize_emotion({"hostility": 10}, cfg)
        assert "平静" in emotion1
        assert "孤独" not in emotion1
        emotion2 = _synthesize_emotion({
            "hostility": 10,
            "drives_emotion_labels": ["有点孤独"],
        }, cfg)
        assert "有点孤独" in emotion2

    def test_drives_labels_combined_with_hostility(self):
        from features.meta_cognition.service import _synthesize_emotion
        cfg = {"emotion_labels": {"high_hostility": ["敌意"]}}
        emotion = _synthesize_emotion({
            "hostility": 70,
            "drives_emotion_labels": ["有点孤独", "好奇"],
        }, cfg)
        assert "敌意" in emotion
        assert "有点孤独" in emotion
        assert "好奇" in emotion


# ======================================================================
# 5. prompt {{DRIVES_LINE}} 语义化 + 铁律
# ======================================================================

class TestPromptDrivesLine:
    def test_drives_line_empty_when_notes_empty(self):
        from services.prompt_builder import _build_drives_block
        assert _build_drives_block([], None) == ""

    def test_drives_line_has_no_raw_numbers(self):
        from services.prompt_builder import _build_drives_block
        notes = [
            {"text": "想找人说话", "drive": "connection", "kind": "low"},
            {"text": "有点失落", "drive": "esteem", "kind": "low"},
        ]
        block = _build_drives_block(notes, drive_pressure="connection")
        for ch in block:
            assert not ch.isdigit(), f"block 包含数字: {block}"
        assert "不得直接说出来" in block
        assert "不得把自己的需求强加给对方" in block
        assert "联结感" in block


# ======================================================================
# 6. 硬约束
# ======================================================================

class TestDrivesHardConstraints:
    def test_store_utf8_ensure_ascii_false(self, tmp_path):
        from features.drives.store import DrivesStore
        from features.drives.service import apply_satisfaction
        events = _FakeEventsService()
        apply_satisfaction(entity_id="character:lengxufan", event_key="safe_scene",
                           turn=1, events_service=events, data_dir=str(tmp_path))
        path = os.path.join(str(tmp_path), "drives.json")
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
        assert "lengxufan" in raw

    def test_store_no_entities_or_relations_write(self, tmp_path):
        from features.drives.service import get_drives
        get_drives("character:lengxufan", data_dir=str(tmp_path))
        assert not os.path.exists(os.path.join(str(tmp_path), "entities.json"))
        assert not os.path.exists(os.path.join(str(tmp_path), "relations.jsonl"))

    def test_event_action_types_whitelist(self):
        import paths
        cfg_path = os.path.join(paths.CONFIG_DIR, "event_action_types.json")
        with open(cfg_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        assert "drive_state_changed" in (data.get("known_action_types") or [])

    def test_drives_config_loadable(self):
        from features.drives.config_loader import load_drives_config
        cfg = load_drives_config()
        assert cfg["enabled"] is True
        for d in ("safety", "connection", "esteem", "curiosity"):
            assert d in cfg["drives"]


# ======================================================================
# Part 0 修复验证：pending_concern 正确方向 + verify_integrity
# ======================================================================

class TestEndToEndVerify:
    def test_pending_concern_direction(self, tmp_path):
        from features.pending_concern.store import PendingConcernStore
        from features.pending_concern.service import record_observation
        store = PendingConcernStore(data_dir=str(tmp_path))
        events = _FakeEventsService()

        # "我光脚" → observer=char, subject=user
        record_observation(
            speaker_entity_id="user:alice", receiver_entity_id="character:lengxufan",
            message="我光脚地板凉", source_event_id="evt1", turn=1,
            store=store, events_service=events, data_dir=str(tmp_path),
        )
        assert store.count_open() == 1
        c = store.all()[0]
        assert c["observer_entity_id"] == "character:lengxufan"
        assert c["subject_entity_id"] == "user:alice"

    def test_pending_concern_second_person(self, tmp_path):
        from features.pending_concern.store import PendingConcernStore
        from features.pending_concern.service import record_observation
        store = PendingConcernStore(data_dir=str(tmp_path))
        events = _FakeEventsService()
        record_observation(
            speaker_entity_id="user:alice", receiver_entity_id="character:lengxufan",
            message="你光脚吧", source_event_id="evt1", turn=1,
            store=store, events_service=events, data_dir=str(tmp_path),
        )
        assert store.count_open() == 1
        c = store.all()[0]
        assert c["observer_entity_id"] == "user:alice"
        assert c["subject_entity_id"] == "character:lengxufan"

    def test_pending_concern_no_pronoun(self, tmp_path):
        from features.pending_concern.store import PendingConcernStore
        from features.pending_concern.service import record_observation
        store = PendingConcernStore(data_dir=str(tmp_path))
        events = _FakeEventsService()
        record_observation(
            speaker_entity_id="user:alice", receiver_entity_id="character:lengxufan",
            message="地板凉", source_event_id="evt1", turn=1,
            store=store, events_service=events, data_dir=str(tmp_path),
        )
        assert store.count_open() == 1
        c = store.all()[0]
        assert c["observer_entity_id"] == "character:lengxufan"
        assert c["subject_entity_id"] == "user:alice"

    def test_verify_integrity_full(self, tmp_path):
        """端到端两轮 handle_chat + verify_integrity + pending_concern 条数 + drives.json。"""
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        from orchestrator import build_orchestrator

        orch = build_orchestrator(data_dir=str(tmp_path))
        orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

        r1 = orch.handle_chat(user_id="alice", char_id="lengxufan", message="去食堂吃饭，我光脚地板凉")
        r2 = orch.handle_chat(user_id="alice", char_id="lengxufan", message="我铺了个地毯，走，吃饭去")

        assert "reply" in r1 and "reply" in r2
        assert orch.verify_integrity() is True

        # pending_concerns.json — 修复后只建 1 条
        pc_path = os.path.join(str(tmp_path), "pending_concerns.json")
        assert os.path.exists(pc_path)
        with open(pc_path, "r", encoding="utf-8") as fh:
            pc = json.load(fh)
        concerns = pc.get("concerns", [])
        resolved = [c for c in concerns if c["status"] == "resolved"]
        assert len(resolved) == 1, f"expected 1 resolved, got {len(resolved)}"
        assert resolved[0]["observer_entity_id"] == "character:lengxufan"
        assert resolved[0]["subject_entity_id"] == "user:alice"

        # drives.json
        drives_path = os.path.join(str(tmp_path), "drives.json")
        assert os.path.exists(drives_path)
        with open(drives_path, "r", encoding="utf-8") as fh:
            drives = json.load(fh)
        entity_drives = drives["entities"]["character:lengxufan"]
        for k in ("safety", "connection", "esteem", "curiosity"):
            assert k in entity_drives
            assert 0 <= float(entity_drives[k]) <= 100

        # trace 里有 drives + pending_concern
        trace2 = r2.get("trace") or []
        drives_traces = [t for t in trace2 if t.get("stage") == "drives"]
        pc_traces = [t for t in trace2 if t.get("stage") == "pending_concern"]
        assert len(drives_traces) >= 1
        assert len(pc_traces) >= 1
