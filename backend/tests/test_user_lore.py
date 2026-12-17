"""Phase 4C: user_lore（用户共创）测试。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from features.user_lore.config_loader import load_user_lore_config, reset_cache as _reset_ul_cache  # noqa: E402
from features.user_lore.extractor import extract_claims  # noqa: E402
from features.user_lore.service import (  # noqa: E402
    approve_promotion,
    get_user_lore_notes,
    process_user_lore,
    request_promotion,
)
from features.user_lore.store import UserLoreStore  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import VirtualBeingOrchestrator, default_reply_engine  # noqa: E402
from paths import V2_DATA_DIR  # noqa: E402


# ---- Fixtures ----

@pytest.fixture()
def lore_store(tmp_path):
    return UserLoreStore(data_dir=str(tmp_path / "user_lore_test"))


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "v2_user_lore"
    base.mkdir()
    orchestrator = VirtualBeingOrchestrator(
        entities=EntityService(JsonEntityRepository(str(base / "entities.json"))),
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=EventService(JsonlEventRepository(
            str(base / "events.jsonl"),
            str(base / "scene.json"),
        )),
        memory=MemoryService(JsonMemoryRepository(str(base / "memories.json"))),
        reply_engine=default_reply_engine,
        data_dir=str(base),  # 关键：user_lore.json 也隔离在 tmp_path 下
    )
    orchestrator.seed_defaults()
    _reset_ul_cache()
    return SimpleNamespace(
        base=base,
        orchestrator=orchestrator,
        events=orchestrator._events,
        entities=orchestrator._entities,
        cognition=orchestrator._cognition,
        memory=orchestrator._memory,
    )


# ============================================================
# 提取器测试
# ============================================================

class TestExtractor:
    def test_extract_friend(self):
        claims = extract_claims("我认识林一涵", char_name="冷旭帆")
        names = [c["claimed_name"] for c in claims]
        assert "林一涵" in names

    def test_extract_roommate(self):
        claims = extract_claims("林一涵是我室友", char_name="冷旭帆")
        assert len(claims) >= 1
        claim = [c for c in claims if c["claimed_name"] == "林一涵"][0]
        assert claim.get("claimed_relation_to_user") == "室友"

    def test_extract_classmate(self):
        claims = extract_claims("我同学周子墨也住在306", char_name="冷旭帆")
        names = [c["claimed_name"] for c in claims]
        assert "周子墨" in names

    def test_extract_multiple(self):
        claims = extract_claims("我认识林一涵，还有周子墨和方芷晴", char_name="冷旭帆")
        names = [c["claimed_name"] for c in claims]
        assert len(names) >= 2

    def test_ignore_pronoun(self):
        claims = extract_claims("我认识她", char_name="冷旭帆")
        assert len(claims) == 0

    def test_ignore_char_self(self):
        """角色姓名不能被当作用户声称认识的人。"""
        claims = extract_claims("冷旭帆是我朋友", char_name="冷旭帆")
        names = [c["claimed_name"] for c in claims]
        assert "冷旭帆" not in names

    def test_empty_message(self):
        assert extract_claims("", char_name="冷旭帆") == []

    def test_garbage_message(self):
        assert extract_claims("你好吃饭了吗", char_name="冷旭帆") == []


# ============================================================
# Store 测试（原子写 + owner 隔离）
# ============================================================

class TestUserLoreStore:
    def test_store_upsert_new(self, lore_store):
        c = lore_store.upsert_claim(
            owner_user_id="user_a",
            claimed_name="林一涵",
            claimed_entity_type="person",
            claimed_relation_to_user="朋友",
            details=["也住在307"],
            mention_bump=1,
            confidence_bump=0.25,
            event_id="evt_test1",
            source_events=["evt_test1"],
        )
        assert c["status"] == "draft"
        assert c["mention_count"] == 1
        assert c["owner_user_id"] == "user_a"

    def test_store_upsert_increment(self, lore_store):
        lore_store.upsert_claim(
            owner_user_id="user_a",
            claimed_name="林一涵",
            confidence_bump=0.25,
            mention_bump=1,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        lore_store.upsert_claim(
            owner_user_id="user_a",
            claimed_name="林一涵",
            confidence_bump=0.15,
            mention_bump=1,
            provisional_confidence_threshold=0.6,
            source_events=["evt_2"],
        )
        claims = lore_store.claims_for("user_a")
        assert len(claims) == 1
        assert claims[0]["mention_count"] == 2

    def test_store_owner_isolation(self, lore_store):
        """不同用户的 claim 互不干扰。"""
        lore_store.upsert_claim(
            owner_user_id="user_a", claimed_name="林一涵", confidence_bump=0.25,
            mention_bump=1, source_events=["evt_a"],
        )
        lore_store.upsert_claim(
            owner_user_id="user_b", claimed_name="林一涵", confidence_bump=0.25,
            mention_bump=1, source_events=["evt_b"],
        )
        assert len(lore_store.claims_for("user_a")) == 1
        assert len(lore_store.claims_for("user_b")) == 1
        assert len(lore_store.all_claims()) == 2

    def test_store_promotes_to_provisional(self, lore_store):
        """confidence 达到 provisional_confidence 时自动升级。"""
        cfg = load_user_lore_config()
        thresh = float(cfg.get("provisional_confidence", 0.6))
        for i in range(5):
            lore_store.upsert_claim(
                owner_user_id="user_x",
                claimed_name="林一涵",
                confidence_bump=0.15,
                mention_bump=1,
                provisional_confidence_threshold=thresh,
                source_events=[f"evt_{i}"],
            )
        claims = lore_store.claims_for("user_x")
        # 5 次 × 0.15 = 0.75，超过 0.6 阈值
        assert any(c["status"] == "provisional" for c in claims)

    def test_store_file_is_valid_json(self, lore_store):
        lore_store.upsert_claim(
            owner_user_id="test", claimed_name="张三", confidence_bump=0.25,
            mention_bump=1, source_events=["evt_1"],
        )
        with open(lore_store._path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        assert "claims" in data
        assert len(data["claims"]) == 1

    def test_store_utf8(self, lore_store):
        lore_store.upsert_claim(
            owner_user_id="test_utf8", claimed_name="张得美", confidence_bump=0.25,
            mention_bump=1, source_events=["evt_utf8"],
            details=["住在307室真不错"],
        )
        with open(lore_store._path, "r", encoding="utf-8") as fh:
            text = fh.read()
        assert "张得美" in text
        assert "住在307室真不错" in text


# ============================================================
# Service 测试（process_user_lore 全链路）
# ============================================================

class TestProcessUserLore:
    def test_new_claim_creates_event(self, stack):
        result = process_user_lore(
            user_id="demo",
            message="我认识林一涵",
            user_event_id="evt_placeholder",
            char_entity_id="character:lengxufan",
            char_name="冷旭帆",
            entities=stack.entities,
            cognition=stack.cognition,
            memory=stack.memory,
            events=stack.events,
        )
        assert len(result["claims_extracted"]) >= 1
        assert len(result["claims_upserted"]) >= 1
        # 新 claim 应该追加事件
        assert len(result["events_appended"]) >= 1

    def test_cognition_gets_low_confidence_belief(self, stack):
        # 先写一条 user_event 作为 anchor（process_user_lore 需要真实 event）
        user_event = stack.events.append_user_message(
            initiator="demo", action="我室友林一涵", thread_id="main",
        )
        process_user_lore(
            user_id="demo",
            message="我室友林一涵",
            user_event_id=user_event.event_id,
            char_entity_id="character:lengxufan",
            char_name="冷旭帆",
            entities=stack.entities,
            cognition=stack.cognition,
            memory=stack.memory,
            events=stack.events,
        )
        snapshot = stack.cognition.snapshot("character:lengxufan")
        beliefs = snapshot["active_beliefs"]
        # 应该有一条 user_claimed_entity 或 user_claimed_relation
        user_lore_beliefs = [b for b in beliefs if b["predicate"] in ("user_claimed_entity", "user_claimed_relation")]
        assert len(user_lore_beliefs) >= 1, f"cognition 应该有低置信 belief，实际 beliefs={beliefs}"
        # confidence 必须 ≤ 0.45（低置信）
        for b in user_lore_beliefs:
            assert b["confidence"] <= 0.45, f"confidence={b['confidence']} 超过 0.45"

    def test_memory_gets_user_lore_claim(self, stack):
        user_event = stack.events.append_user_message(
            initiator="demo", action="我认识林一涵，她也住307", thread_id="main",
        )
        result = process_user_lore(
            user_id="demo",
            message="我认识林一涵，她也住307",
            user_event_id=user_event.event_id,
            char_entity_id="character:lengxufan",
            char_name="冷旭帆",
            entities=stack.entities,
            cognition=stack.cognition,
            memory=stack.memory,
            events=stack.events,
        )
        # process_user_lore 返回值里应标注 memory_updates
        assert len(result["memory_updates"]) >= 1, (
            f"memory 应有写入，实际 memory_updates={result['memory_updates']}"
        )

    def test_does_not_write_authoritative_entities(self, stack):
        """process_user_lore 不直接改 entities.json（authoritative promotion 默认关闭）。"""
        entities_before = len(stack.entities._repository.all())
        user_event = stack.events.append_user_message(
            initiator="demo", action="我认识林一涵", thread_id="main",
        )
        process_user_lore(
            user_id="demo",
            message="我认识林一涵",
            user_event_id=user_event.event_id,
            char_entity_id="character:lengxufan",
            char_name="冷旭帆",
            entities=stack.entities,
            cognition=stack.cognition,
            memory=stack.memory,
            events=stack.events,
        )
        entities_after = len(stack.entities._repository.all())
        assert entities_after == entities_before, "user_lore 不应直接写入 entities.json"

    def test_hash_chain_preserved_after_lore_event(self, stack):
        """追加 user_lore_claim 事件后 verify_integrity 仍通过。"""
        before = stack.events.verify_integrity()
        assert before is True
        process_user_lore(
            user_id="demo",
            message="我认识林一涵",
            user_event_id="evt_test_hc",
            char_entity_id="character:lengxufan",
            char_name="冷旭帆",
            entities=stack.entities,
            cognition=stack.cognition,
            memory=stack.memory,
            events=stack.events,
        )
        after = stack.events.verify_integrity()
        assert after is True, "user_lore_claim 追加后哈希链断裂"


# ============================================================
# Orchestrator 集成测试
# ============================================================

class TestOrchestratorUserLore:
    def test_trace_has_user_lore_stage(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="我认识林一涵",
        )
        trace_stages = {t["stage"] for t in result["trace"]}
        assert "user_lore" in trace_stages
        ul_trace = [t for t in result["trace"] if t["stage"] == "user_lore"][0]
        assert "claims_seen" in ul_trace
        assert "events_appended" in ul_trace

    def test_repeated_mention_increments_confidence(self, stack):
        """多次提及同一人 → mention_count +1，confidence 递增。"""
        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        store_path = os.path.join(str(stack.base), "user_lore.json")
        with open(store_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        first = next(c for c in data["claims"] if c["claimed_name"] == "林一涵")
        first_mention = first["mention_count"]
        first_confidence = first["confidence"]

        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="林一涵是我朋友",
        )
        with open(store_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        second = next(c for c in data["claims"] if c["claimed_name"] == "林一涵")
        assert second["mention_count"] == first_mention + 1
        assert second["confidence"] > first_confidence, (
            f"confidence 未递增: first={first_confidence}, second={second['confidence']}"
        )

    def test_reply_is_always_string(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        assert isinstance(result["reply"], str)

    def test_consistency_gate_still_works(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        gate = [t for t in result["trace"] if t["stage"] == "consistency_gate"][0]
        assert gate["passed"] is True

    def test_event_only_appended(self, stack):
        before = len(stack.events.list_events(limit=0))
        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        after = len(stack.events.list_events(limit=0))
        # 至少 +2（user + ai），+ world_tick + user_lore 等
        assert after > before
        sequences = [ev["sequence"] for ev in stack.events.list_events(limit=0)]
        assert sequences == sorted(sequences), "事件序列号应该严格递增"


# ============================================================
# get_user_lore_notes + prompt 集成
# ============================================================

class TestUserLoreNotes:
    def test_notes_loaded_for_user(self, stack, tmp_path):
        # 先让 orchestrator 触发 user_lore 写入
        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        notes = get_user_lore_notes(user_id="demo")
        assert len(notes) >= 1
        assert notes[0]["claimed_name"] == "林一涵"

    def test_notes_not_loaded_for_other_user(self, stack):
        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        notes = get_user_lore_notes(user_id="other_user")
        assert notes == []

    def test_prompt_contains_user_lore_block_when_claims_exist(self, stack):
        """当 user_lore_notes 不为空时，prompt 应包含【用户提及·未证实】段。"""
        from services.prompt_builder import build_v2_system_prompt

        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="我认识林一涵",
        )
        # 构造 context 手动调用 build_v2_system_prompt
        notes = get_user_lore_notes(user_id="demo")
        context = {
            "character": {"entity_id": "character:lengxufan", "name": "冷旭帆"},
            "user": {"entity_id": "user:demo", "name": "来访者"},
            "scene": {"location": "307室", "narrative_time": "2026-09-01T08:00:00"},
            "beliefs": [],
            "memories": [],
            "public_attributes": {},
            "user_lore_notes": notes,
        }
        prompt = build_v2_system_prompt(context)
        assert "用户提及·未证实" in prompt
        assert "林一涵" in prompt
        assert "铁律" in prompt or "不可当作客观事实" in prompt

    def test_prompt_does_not_contain_lore_block_when_no_claims(self):
        from services.prompt_builder import build_v2_system_prompt
        context = {
            "character": {"entity_id": "character:lengxufan", "name": "冷旭帆"},
            "user": {"entity_id": "user:demo", "name": "来访者"},
            "scene": {"location": "307室"},
            "beliefs": [],
            "memories": [],
            "public_attributes": {},
            "user_lore_notes": [],
        }
        prompt = build_v2_system_prompt(context)
        # 空 notes 不渲染 user_lore 段
        assert "用户提及·未证实" not in prompt


# ============================================================
# L3 Gate + TTL 增量
# ============================================================

class TestUserLoreTTL:
    """TTL 过期不注入 prompt；expired claim 复活。"""

    def test_ttl_expired_filtered_by_valid_claims(self, lore_store):
        """draft claim 超过 ttl_turns → valid_claims 过滤掉。"""
        lore_store.upsert_claim(
            owner_user_id="user_t",
            claimed_name="张三",
            confidence_bump=0.25,
            mention_bump=1,
            current_seq=10,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        valid = lore_store.valid_claims("user_t", current_seq=35, ttl_turns=20)
        assert valid == [], "过期 claim 应被 valid_claims 过滤"
        all_c = lore_store.claims_for("user_t")
        assert all_c[0]["status"] == "expired", f"期望 expired，实际 {all_c[0]['status']}"

    def test_expired_claim_revived_on_mention(self, lore_store):
        """expired claim 被重新 mention 时自动复活。"""
        lore_store.upsert_claim(
            owner_user_id="user_t2",
            claimed_name="李四",
            confidence_bump=0.25,
            mention_bump=1,
            current_seq=10,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        lore_store.expire_overdue(current_seq=35, ttl_turns=20)
        assert lore_store.claims_for("user_t2")[0]["status"] == "expired"

        lore_store.upsert_claim(
            owner_user_id="user_t2",
            claimed_name="李四",
            confidence_bump=0.15,
            mention_bump=1,
            current_seq=36,
            provisional_confidence_threshold=0.6,
            source_events=["evt_2"],
        )
        claims = lore_store.claims_for("user_t2")
        assert claims[0]["status"] != "expired", "expired claim 被 mention 后应复活"
        assert claims[0]["mention_count"] == 2
        assert claims[0]["last_mention_seq"] == 36

    def test_get_user_lore_notes_omits_expired(self, lore_store):
        """get_user_lore_notes 走 valid_claims → 自动过滤 expired。"""
        lore_store.upsert_claim(
            owner_user_id="user_t3",
            claimed_name="王五",
            confidence_bump=0.25,
            mention_bump=1,
            current_seq=1,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        notes = get_user_lore_notes(user_id="user_t3", store=lore_store)
        assert len(notes) == 1

        notes_expired = get_user_lore_notes(
            user_id="user_t3", store=lore_store, current_seq=30,
        )
        assert notes_expired == [], "过期 claim 不应注入 prompt"

    def test_ttl_default_config_values(self):
        cfg = load_user_lore_config(force_reload=True)
        assert cfg["require_explicit_approval"] is True
        assert cfg["ttl_turns"] == 20
        assert cfg["promotion_threshold"] == cfg["provisional_confidence"]


class TestUserLoreGatePromotion:
    """request_promotion / approve_promotion L3 Gate。"""

    def test_request_promotion_disabled_by_default(self, lore_store):
        """enable_authoritative_promotion=false 时 request_promotion 返回 disabled。"""
        _reset_ul_cache()
        lore_store.upsert_claim(
            owner_user_id="user_g1",
            claimed_name="林一涵",
            confidence_bump=0.25,
            mention_bump=3,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        claims = lore_store.claims_for("user_g1")
        lore_id = claims[0]["lore_id"]
        result = request_promotion(lore_id=lore_id, store=lore_store)
        assert result["status"] == "disabled"
        _reset_ul_cache()

    def test_approve_promotion_writes_entities_events(self, lore_store, stack):
        """approve_promotion 写 entities.json + lore_claim_promoted 事件，verify_integrity 通过。"""
        # confidence_bump=0.7 > 0.6 → 一次 upsert 即 provisional
        lore_store.upsert_claim(
            owner_user_id="user_g3",
            claimed_name="方芷晴",
            confidence_bump=0.7,
            mention_bump=1,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        claims = lore_store.claims_for("user_g3")
        assert claims[0]["status"] == "provisional", f"应 provisional 才触发 approve，实际 {claims[0]['status']}"
        lore_id = claims[0]["lore_id"]

        entities_before = len(stack.entities._repository.all())
        integrity_before = stack.events.verify_integrity()
        assert integrity_before is True

        result = approve_promotion(
            lore_id=lore_id,
            approver="admin_test",
            store=lore_store,
            entities=stack.entities,
            events=stack.events,
            char_entity_id="character:lengxufan",
        )
        assert result["status"] == "approved", f"approve_promotion failed: {result}"
        assert result["entity_created"] is True
        assert result["event_id"], "应追加 lore_claim_promoted 事件"

        entities_after = len(stack.entities._repository.all())
        assert entities_after == entities_before + 1

        integrity_after = stack.events.verify_integrity()
        assert integrity_after is True, "approve_promotion 追加事件后哈希链应保持完整"

        updated = lore_store.get_claim(lore_id)
        assert updated["status"] == "authoritative"

    def test_approve_promotion_writes_relations(self, lore_store, stack):
        """approve_promotion 带 relations 参数时写 relations.jsonl。"""
        from relations import RelationService, JsonlRelationRepository
        import os as _os

        relations_path = _os.path.join(str(stack.base), "relations.jsonl")
        relations = RelationService(
            JsonlRelationRepository(relations_path),
            stack.entities,
        )

        lore_store.upsert_claim(
            owner_user_id="user_g4",
            claimed_name="沈晓雯",
            claimed_relation_to_user="室友",
            confidence_bump=0.7,
            mention_bump=1,
            provisional_confidence_threshold=0.6,
            source_events=["evt_1"],
        )
        claims = lore_store.claims_for("user_g4")
        assert claims[0]["status"] == "provisional"
        lore_id = claims[0]["lore_id"]

        result = approve_promotion(
            lore_id=lore_id,
            approver="admin_test",
            store=lore_store,
            entities=stack.entities,
            relations=relations,
            events=stack.events,
            char_entity_id="character:lengxufan",
        )
        assert result["status"] == "approved"
        assert result["relation_written"] is True

        rels = relations.list_relations(limit=50)
        rel_items = rels.get("items") or []
        assert any(r.get("target_entity_id") == result["promoted_entity_id"] for r in rel_items)
