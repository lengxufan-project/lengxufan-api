"""Phase 8A 测试补全：body_state + contact_percepts。

覆盖点：
1. 受伤事件写入 injuries/pain → advance_body_state 缓慢恢复
2. body_notes 语义化文本，不含原始数字
3. contact_percepts consent：陌生人拒绝亲密接触，professional_contact 允许
4. standing contact 创建、持续时长更新、结束写 contact_ended
5. 双方 notes 各自生成，旁观者无触觉
6. 不读 secrets、不写 entities/relations、UTF-8、tmp_path 隔离
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "backend"))

from features.body_state.store import BodyStateStore  # noqa: E402
from features.body_state.service import (  # noqa: E402
    advance_body_state,
    apply_event_effect,
    get_body_notes,
)
from features.contact_percepts.store import ContactPerceptStore, evaluate_consent  # noqa: E402
from features.contact_percepts.service import (  # noqa: E402
    advance_contacts,
    create_contact,
    end_contact,
    get_contact_notes,
)


CHAR_ID = "character:lengxufan"
USER_ID = "user:test"


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture()
def body_store(tmp_path):
    return BodyStateStore(data_dir=str(tmp_path / "body"))


@pytest.fixture()
def contact_store(tmp_path):
    return ContactPerceptStore(data_dir=str(tmp_path / "contact"))


# ============================================================
# 1. 受伤事件 → 写入 injuries/pain → 缓慢恢复
# ============================================================

class TestBodyStateEventEffectsAndRecovery:

    def test_injury_writes_injury_and_pain(self, body_store):
        result = body_store.apply_event_effects(
            CHAR_ID, "injury", body_part="左肩",
            source_event_id="evt_inj1", cause="被撞",
        )
        assert result["pain"].get("左肩", 0) >= 5
        assert len(result["injuries"]) == 1
        inj = result["injuries"][0]
        assert inj["part"] == "左肩"
        assert inj["cause"] == "被撞"
        assert inj["severity"] >= 4
        assert inj["source_event_id"] == "evt_inj1"

    def test_severe_injury_writes_higher_pain(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "severe_injury", body_part="左臂", source_event_id="evt_s1")
        state = body_store.get(CHAR_ID)
        assert state["pain"].get("左臂", 0) >= 8

    def test_running_raises_hr_breathing_fatigue(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "running", source_event_id="evt_run1")
        state = body_store.get(CHAR_ID)
        assert state["heart_rate"] >= 100
        assert state["breathing"] >= 25
        assert state["fatigue"] >= 20

    def test_advance_body_state_pain_decays(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "injury", body_part="左肩", source_event_id="evt_x1")
        before = body_store.get(CHAR_ID)["pain"].get("左肩", 10)
        # 推进 60 分钟
        body_store.advance_body_state(CHAR_ID, minutes_elapsed=60)
        after = body_store.get(CHAR_ID)["pain"].get("左肩", 0)
        assert after < before, f"pain 应衰减: before={before} after={after}"

    def test_advance_body_state_injury_severity_decays(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "injury", body_part="左肩", source_event_id="evt_x2")
        # 推进多轮，severity 应逐步降到 0 并被清除
        for _ in range(10):
            body_store.advance_body_state(CHAR_ID, minutes_elapsed=60)
        state = body_store.get(CHAR_ID)
        assert len(state["injuries"]) == 0, "severity 归 0 的 injury 应被清除"

    def test_advance_body_state_running_recovers(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "running", source_event_id="evt_run2")
        hr_before = body_store.get(CHAR_ID)["heart_rate"]
        # 推进 30 分钟
        body_store.advance_body_state(CHAR_ID, minutes_elapsed=30)
        hr_after = body_store.get(CHAR_ID)["heart_rate"]
        assert hr_after < hr_before

    def test_store_persistence_on_disk(self, tmp_path):
        store = BodyStateStore(data_dir=str(tmp_path / "body_disk"))
        store.apply_event_effects(CHAR_ID, "injury", body_part="胸", source_event_id="evt_disk1")
        p = tmp_path / "body_disk" / "body_state.json"
        assert p.exists()
        content = p.read_text(encoding="utf-8")
        # UTF-8 ensure_ascii=False → 无 \u 转义
        assert "\\u" not in content
        assert "左肩" not in content  # 我们写的是 胸


# ============================================================
# 2. body_notes 语义化，不含原始数字
# ============================================================

class TestBodyNotesSemanticNoDigits:

    def test_healthy_state_no_digits(self, body_store):
        notes = body_store.render_body_notes(CHAR_ID)
        for n in notes:
            for ch in n:
                assert not ch.isdigit(), f"note 含数字: {n!r}"

    def test_injured_state_no_digits(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "severe_injury", body_part="左肩", source_event_id="evt_x3")
        notes = body_store.render_body_notes(CHAR_ID)
        assert len(notes) >= 1
        # 语义标签验证
        joined = "、".join(notes)
        assert any("左肩" in n for n in notes), f"应提及左肩旧伤: {joined}"
        assert any(("疼痛" in n) or ("剧痛" in n) or ("严重" in n) for n in notes), joined
        for n in notes:
            for ch in n:
                assert not ch.isdigit(), f"note 含数字: {n!r}"

    def test_fever_state_no_digits(self, body_store):
        # 人为改体温
        s = body_store.get(CHAR_ID)
        s["temperature"] = 39.2
        body_store.upsert(CHAR_ID, s)
        notes = body_store.render_body_notes(CHAR_ID)
        joined = "、".join(notes)
        assert "发烧" in joined or "体温偏高" in joined or "发热" in joined
        for n in notes:
            for ch in n:
                assert not ch.isdigit(), f"note 含数字: {n!r}"

    def test_running_state_hr_label_not_number(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "running", source_event_id="evt_run3")
        notes = body_store.render_body_notes(CHAR_ID)
        joined = "、".join(notes)
        assert "心率" in joined
        # 验证没有出现 "心率100" 这种数字
        assert not any("心率" in n and any(ch.isdigit() for ch in n) for n in notes)

    def test_weather_triggers_old_injury_hint(self, body_store):
        body_store.apply_event_effects(CHAR_ID, "injury", body_part="右肩", source_event_id="evt_x4")
        notes = body_store.render_body_notes(CHAR_ID, weather_hint="阴天")
        joined = "、".join(notes)
        # 阴天 → 旧伤发紧（weather_awareness_hints 里有）
        assert "发紧" in joined or "酸痛" in joined, f"阴天应触发旧伤 hint: {notes}"


# ============================================================
# 3. contact_percepts consent 规则
# ============================================================

class TestContactConsent:

    def test_stranger_rejects_kiss_lip(self):
        assert evaluate_consent(
            contact_type="kiss_lip", intimacy_level=5,
            relationship_level="stranger",
        ) == "denied"

    def test_stranger_rejects_hug(self):
        assert evaluate_consent(
            contact_type="hug", intimacy_level=4,
            relationship_level="stranger",
        ) == "denied"

    def test_stranger_allows_hand_shake(self):
        assert evaluate_consent(
            contact_type="hand_shake", intimacy_level=1,
            relationship_level="stranger",
        ) == "accepted"

    def test_friend_allows_hand_hold(self):
        assert evaluate_consent(
            contact_type="hand_hold", intimacy_level=1,
            relationship_level="friend",
        ) == "accepted"

    def test_professional_contact_allowed_for_doctor(self):
        """doctor 在 medical 场景下接触 hand 部位应允许。"""
        assert evaluate_consent(
            contact_type="hand_hold", intimacy_level=1,
            relationship_level="stranger",
            is_professional=True, professional_role="doctor", body_part="hand",
        ) == "accepted"

    def test_emergency_context_allows_any(self):
        assert evaluate_consent(
            contact_type="kiss_lip", intimacy_level=5,
            relationship_level="stranger",
            context="emergency",
        ) == "accepted"

    def test_comforting_allows_hug_for_acquaintance(self):
        assert evaluate_consent(
            contact_type="hug", intimacy_level=4,
            relationship_level="acquaintance",
            context="comforting",
        ) == "accepted"


# ============================================================
# 4. standing contact 生命周期：创建 → 持续 → 结束
# ============================================================

class TestContactLifecycle:

    def test_create_contact_writes_store(self, contact_store):
        c = contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="pat_shoulder", body_part="shoulder",
            duration_minutes=2,
        )
        assert c["contact_id"]
        assert c["active"] is True
        assert c["elapsed_minutes"] == 0.0
        assert c["contact_label"]
        # 文件持久化
        from pathlib import Path
        p = Path(contact_store._path)
        assert p.exists()
        content = p.read_text(encoding="utf-8")
        assert "\\u" not in content

    def test_advance_contacts_updates_duration(self, contact_store):
        contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="pat_shoulder", body_part="shoulder",
            duration_minutes=10,
        )
        contact_store.advance_contacts(minutes_elapsed=5)
        active = contact_store.list_active(entity_id=CHAR_ID)
        assert len(active) == 1
        assert active[0]["elapsed_minutes"] == pytest.approx(5.0)

    def test_advance_contacts_auto_ends_after_duration(self, contact_store):
        contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="pat_shoulder", body_part="shoulder",
            duration_minutes=1,
        )
        # 推进 40 分钟（duration=1 + expire_quiet=30 → 超过自动结束）
        ended = contact_store.advance_contacts(minutes_elapsed=40)
        assert len(ended) >= 1
        assert ended[0]["active"] is False
        assert ended[0]["ended_at"]
        # 无 active
        assert len(contact_store.list_active()) == 0

    def test_end_contact_explicitly(self, contact_store):
        c = contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="hug", duration_minutes=5,
        )
        ended = contact_store.end_contact(c["contact_id"])
        assert ended is not None
        assert ended["active"] is False
        assert ended["ended_at"]


# ============================================================
# 5. 双方 notes 各自生成，旁观者无触觉
# ============================================================

class TestContactNotesBilateral:

    def test_both_parties_get_notes(self, contact_store):
        contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="hug", body_part="chest",
        )
        a_notes = contact_store.render_contact_notes(CHAR_ID)
        b_notes = contact_store.render_contact_notes(USER_ID)
        assert len(a_notes) >= 1
        assert len(b_notes) >= 1
        # 各自方向不同
        a_str = "、".join(a_notes)
        b_str = "、".join(b_notes)
        # 一方应是"你拥抱了..."，另一方应是"...拥抱了你"
        assert ("你" in a_str and "拥抱" in a_str) or ("拥抱" in b_str and "了你" in b_str)

    def test_bystander_gets_no_contact_notes(self, contact_store):
        """未参与的实体（旁观者）render_contact_notes 返回空列表。"""
        contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="hug",
        )
        bystander = "character:huangjingyun"
        notes = contact_store.render_contact_notes(bystander)
        assert notes == []

    def test_denied_consent_note(self, contact_store):
        """consent_state='denied' 时，notes 应明确表达回避。"""
        contact_store.create_contact(
            party_a=CHAR_ID, party_b=USER_ID,
            contact_type="kiss_lip",
            consent_state="denied",
        )
        notes = contact_store.render_contact_notes(CHAR_ID)
        joined = "、".join(notes)
        assert "回避" in joined or "拒" in joined or "回避" in joined

    def test_service_get_contact_notes(self, contact_store):
        contact_store.create_contact(party_a=CHAR_ID, party_b=USER_ID, contact_type="pat_back")
        notes = get_contact_notes(entity_id=CHAR_ID, store=contact_store)
        assert len(notes) >= 1


# ============================================================
# 6. 隔离 & 不读取 secrets / UTF-8 / 不写主数据
# ============================================================

class TestIsolationAndSafety:

    def test_body_store_does_not_touch_secrets_or_entities(self, tmp_path):
        store = BodyStateStore(data_dir=str(tmp_path / "bs"))
        store.apply_event_effects(CHAR_ID, "injury", body_part="头", source_event_id="evt_safe1")
        # 确认没有写入 entities.json / relations.jsonl
        root = tmp_path / "bs"
        assert not (root / "entities.json").exists()
        assert not (root / "relations.jsonl").exists()
        # 只写 body_state.json
        assert (root / "body_state.json").exists()

    def test_contact_store_does_not_touch_secrets_or_entities(self, tmp_path):
        store = ContactPerceptStore(data_dir=str(tmp_path / "cp"))
        store.create_contact(party_a=CHAR_ID, party_b=USER_ID, contact_type="hand_hold")
        root = tmp_path / "cp"
        assert not (root / "entities.json").exists()
        assert not (root / "relations.jsonl").exists()
        assert (root / "contact_percepts.json").exists()

    def test_utf8_ensure_ascii_false(self, tmp_path):
        store = BodyStateStore(data_dir=str(tmp_path / "utf"))
        store.apply_event_effects(CHAR_ID, "injury", body_part="右肩", source_event_id="evt_utf1")
        p = tmp_path / "utf" / "body_state.json"
        content = p.read_text(encoding="utf-8")
        assert "右肩" in content
        assert "\\u" not in content

    def test_store_isolated_between_tmp_paths(self, tmp_path):
        a = BodyStateStore(data_dir=str(tmp_path / "iso_a"))
        b = BodyStateStore(data_dir=str(tmp_path / "iso_b"))
        a.apply_event_effects(CHAR_ID, "injury", body_part="头", source_event_id="evt_iso1")
        # b 不应看到 a 的 injury
        assert b.get(CHAR_ID)["injuries"] == []

    def test_body_notes_smoke_via_service(self, body_store):
        notes = get_body_notes(entity_id=CHAR_ID, store=body_store)
        assert isinstance(notes, list)
        # 默认 state 也应返回基础语义
        joined = "、".join(notes)
        assert "心率" in joined or "体温" in joined or "体力" in joined
