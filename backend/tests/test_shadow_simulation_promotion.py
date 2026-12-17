"""Phase 5B: shadow promotion gate + simulation + 介绍/推荐强化 测试。"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # ROOT (paths.py)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # backend (orchestrator)

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import VirtualBeingOrchestrator, default_reply_engine  # noqa: E402
from features.shadow_entities.config_loader import load_shadow_entities_config  # noqa: E402
from features.shadow_entities.service import (  # noqa: E402
    approve_promotion,
    get_shadow,
    list_visible_shadows,
    record_detail,
    request_promotion,
    upsert_from_mention,
)
from features.shadow_entities.store import ShadowEntitiesStore  # noqa: E402
from features.shadow_entities.simulation import simulate_shadow_reply  # noqa: E402
from features.social_propagation.config_loader import load_social_propagation_config  # noqa: E402
from features.social_propagation.propagation import (  # noqa: E402
    extract_mentions,
    propagate_forward,
)


@pytest.fixture()
def se_store(tmp_path):
    return ShadowEntitiesStore(data_dir=str(tmp_path))


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "v2_5b"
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
        data_dir=str(base),
    )
    orchestrator.seed_defaults()
    return SimpleNamespace(
        base=base,
        orchestrator=orchestrator,
        events=orchestrator._events,
        entities=orchestrator._entities,
        cognition=orchestrator._cognition,
        memory=orchestrator._memory,
    )


# ============================================================
# Shadow Promotion Gate
# ============================================================

class TestShadowPromotion:
    def test_request_promotion_disabled_by_default(self, se_store):
        """promotion_enabled=false（默认）→ request_promotion 返回 disabled。"""
        cfg = load_shadow_entities_config(force_reload=True)
        assert cfg["promotion_enabled"] is False
        se_store.upsert(name="张三", confidence_bump=0.7, provisional_confidence=0.6)
        shadow = se_store.get_by_name("张三")
        result = request_promotion(shadow_id=shadow["shadow_id"], store=se_store)
        assert result["status"] == "disabled"

    def test_approve_promotion_disabled_by_default(self, se_store):
        cfg = load_shadow_entities_config(force_reload=True)
        assert cfg["promotion_enabled"] is False
        se_store.upsert(name="李四", confidence_bump=0.7, provisional_confidence=0.6)
        shadow = se_store.get_by_name("李四")
        result = approve_promotion(shadow_id=shadow["shadow_id"], approver="admin", store=se_store)
        assert result["status"] == "disabled"

    def test_approve_promotion_with_enabled_config_writes_entities(self, tmp_path):
        """手工构造 enabled promotion config 的 shadow store → 批准后写 entities + 追系统事件。"""
        import json as _json
        import paths
        cfg_path = os.path.join(paths.CONFIG_DIR, "shadow_entities.json")
        with open(cfg_path, "r", encoding="utf-8") as fh:
            original = _json.load(fh)
        try:
            original["promotion_enabled"] = True
            original["require_explicit_approval"] = True
            with open(cfg_path, "w", encoding="utf-8") as fh:
                _json.dump(original, fh, ensure_ascii=False, indent=2)
            load_shadow_entities_config(force_reload=True)

            from cognition import CognitionService, JsonCognitionRepository
            from entities import EntityService, JsonEntityRepository
            from events import EventService, JsonlEventRepository

            base = tmp_path / "promotion_test"
            base.mkdir()
            entities_svc = EntityService(JsonEntityRepository(str(base / "entities.json")))
            events_svc = EventService(JsonlEventRepository(
                str(base / "events.jsonl"), str(base / "scene.json"),
            ))
            se_store = ShadowEntitiesStore(data_dir=str(base))
            before_count = len(entities_svc._repository.all())

            # 单次 upsert mention_count=1 + confidence=0.7 >= threshold_mentions=3 / provisional=0.6
            # store.upsert 初始 confidence 用的是 initial_confidence=0.2，confidence_bump=0.7
            # 所以 new_conf = 0.2 + 0.7 = 0.9 >= provisional_confidence=0.6 → 应该升到 provisional
            se_store.upsert(
                name="周子墨",
                authority="user_message",
                confidence_bump=0.7,
                provisional_confidence=0.6,
                threshold_mentions=3,
                source_entity_id="user:demo",
                source_event_id="evt_test",
            )
            shadow = se_store.get_by_name("周子墨")
            # initial_confidence=0.2 + confidence_bump=0.7 = 0.9 >= 0.6 → provisional
            assert shadow["status"] in ("provisional", "pending_promotion"), \
                f"应 provisional，实际 status={shadow['status']}, conf={shadow['confidence']}"

            # request → pending
            r1 = request_promotion(shadow_id=shadow["shadow_id"], store=se_store, requester="tester")
            assert r1["status"] == "pending"

            # approve
            r2 = approve_promotion(
                shadow_id=shadow["shadow_id"],
                approver="admin_test",
                store=se_store,
                entities=entities_svc,
                events=events_svc,
                char_entity_id="character:lengxufan",
            )
            assert r2["status"] == "approved", f"approve_promotion 失败: {r2}"
            assert r2["entity_created"] is True
            assert r2["event_id"], "应追加 shadow_entity_promoted 系统事件"

            after_count = len(entities_svc._repository.all())
            assert after_count == before_count + 1

            entity_id = r2["entity_id"]
            view = entities_svc.public_view(entity_id)
            assert view["name"] == "周子墨"

            promoted = se_store.get_by_name("周子墨")
            assert promoted["status"] == "promoted"
            assert events_svc.verify_integrity() is True

        finally:
            original["promotion_enabled"] = False
            original["require_explicit_approval"] = True
            with open(cfg_path, "w", encoding="utf-8") as fh:
                _json.dump(original, fh, ensure_ascii=False, indent=2)
            load_shadow_entities_config(force_reload=True)


# ============================================================
# Shadow Simulation
# ============================================================

class TestShadowSimulation:
    def test_simulate_no_shadow(self, tmp_path):
        se_store = ShadowEntitiesStore(data_dir=str(tmp_path))
        result = simulate_shadow_reply(
            name="不存在的人",
            user_message="你好",
            store=se_store,
        )
        assert result["source"] == "fallback"
        assert "没找到影子实体" in result["reply"]

    def test_simulate_fallback_conservative(self, tmp_path):
        se_store = ShadowEntitiesStore(data_dir=str(tmp_path))
        se_store.upsert(
            name="林一涵",
            authority="user_message",
            confidence_bump=0.5,
            details=["住在307室"],
            relation="朋友",
        )
        shadow = se_store.get_by_name("林一涵")
        result = simulate_shadow_reply(
            shadow_id=shadow["shadow_id"],
            user_message="你好，你住哪？",
            store=se_store,
        )
        assert result["source"] == "fallback"
        # fallback 不编造新信息
        assert "拿不准" in result["reply"] or "不敢乱说" in result["reply"]
        # 不含 secrets 字段
        assert "密码" not in result["reply"]
        assert "identity_core" not in result["reply"]

    def test_simulate_does_not_read_secrets(self, tmp_path):
        """硬约束：simulate 的 shadow 实体 store 根本没有 secrets/identity_core 字段。"""
        se_store = ShadowEntitiesStore(data_dir=str(tmp_path))
        se_store.upsert(
            name="张三",
            authority="character_mention",
            confidence_bump=0.6,
        )
        shadow = se_store.get_by_name("张三")
        # shadow 字典里没有 secrets / identity_core
        assert "secrets" not in shadow
        assert "identity_core" not in shadow

    def test_simulate_does_not_write_events_or_entities(self, tmp_path, stack):
        """硬约束：simulate 只返回纯文本，不自动写 events 或 entities。"""
        se_store = ShadowEntitiesStore(data_dir=str(stack.base))
        se_store.upsert(
            name="李四",
            authority="user_message",
            confidence_bump=0.7,
        )
        shadow = se_store.get_by_name("李四")
        entities_before = len(stack.entities._repository.all())
        events_before = len(stack.events.list_events(limit=0))

        simulate_shadow_reply(
            shadow_id=shadow["shadow_id"],
            user_message="你认识我吗？",
            store=se_store,
        )

        entities_after = len(stack.entities._repository.all())
        events_after = len(stack.events.list_events(limit=0))
        assert entities_before == entities_after
        assert events_before == events_after


# ============================================================
# 介绍/推荐强化
# ============================================================

class TestIntroRecommendation:
    def test_intro_patterns_config_loaded(self):
        cfg = load_social_propagation_config(force_reload=True)
        assert "我把{name}介绍给你" in cfg["intro_patterns"]
        assert "推荐你找{name}" in cfg["intro_patterns"]

    def test_propagation_forward_multiple_intro_patterns(self, stack):
        """多种介绍/推荐句式都能产生 introduced_by / recommended_to 边。"""
        messages = [
            ("我把张三介绍给你", "introduced_by"),
            ("让我介绍林一涵给你", "introduced_by"),
            ("推荐你找周子墨帮忙", "recommended_to"),
            ("以后有事找沈晓雯", "recommended_to"),
            ("让你认识一下方芷晴", "introduced_by"),
        ]
        for msg, expected_type in messages:
            before = len(stack.events.list_events(limit=0))
            r = propagate_forward(
                user_message=msg,
                char_entity_id="character:lengxufan",
                user_entity_id="user:demo",
                user_event_id="evt_multi_intro",
                events_service=stack.events,
                data_dir=str(stack.base),
            )
            assert r["mentions_count"] >= 1, f"应提取到人名: {msg}"
            # 查产生的边
            from features.knowledge_network.store import KnowledgeNetworkStore
            kn = KnowledgeNetworkStore(data_dir=str(stack.base))
            all_edges = kn.list_edges(source_entity_id="character:lengxufan", limit=200)
            last_target = list(r["new_edges"])[-1].get("target_name") if r["new_edges"] else None
            matching = [
                e for e in all_edges
                if e.get("target_name") == last_target
                and e.get("edge_type") in ("introduced_by", "recommended_to")
            ]
            assert len(matching) >= 1, f"'{msg}' 应产生 introduced_by/recommended_to 边，实际 edges={all_edges}"

    def test_repeat_intro_does_not_duplicate_system_event(self, stack):
        """重复介绍同一个人 → 不再追加新的 network_mention 系统事件（只更新 edge confidence）。"""
        stack = stack  # pytest fixture
        r1 = propagate_forward(
            user_message="我把张三介绍给你",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_first",
            events_service=stack.events,
            data_dir=str(stack.base),
        )
        events_after_first = [
            e for e in stack.events.list_events(limit=100)
            if e.get("action_type") == "network_mention"
        ]

        # 第二次用完全相同的句式
        r2 = propagate_forward(
            user_message="我把张三介绍给你，真的靠谱",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_second",
            events_service=stack.events,
            data_dir=str(stack.base),
        )
        events_after_second = [
            e for e in stack.events.list_events(limit=100)
            if e.get("action_type") == "network_mention"
        ]
        # 第二次不应再追加 network_mention（edge 存在相同 source/target/type）
        assert len(events_after_second) == len(events_after_first)

    def test_intro_edge_visibility(self, stack):
        """用户告诉角色 → 角色可见（visibility=character）；不注入其他用户/角色私有边。"""
        from features.knowledge_network.service import get_visible_edges_for

        propagate_forward(
            user_message="我把张三介绍给你",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_vis",
            events_service=stack.events,
            data_dir=str(stack.base),
        )
        # 角色可见
        vis = get_visible_edges_for(entity_id="character:lengxufan", data_dir=str(stack.base))
        assert any(e.get("target_name") == "张三" for e in vis)
        # 其他 user entity_id 不可见（character 边）
        vis_other = get_visible_edges_for(entity_id="user:other", data_dir=str(stack.base))
        assert not any(e.get("target_name") == "张三" for e in vis_other)


# ============================================================
# Prompt Network Block
# ============================================================

class TestPromptNetworkBlock:
    def test_prompt_renders_network_block_without_event_id(self, stack):
        """prompt 渲染 network block：有来源短句 + 置信度文字化，不出现原始 event_id/confidence 数字。"""
        # 先跑一轮 handle_chat 触发传播，得到真实 edges
        stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="我认识林一涵，她是我朋友",
        )
        from services.prompt_builder import build_v2_system_prompt
        from features.knowledge_network.service import get_visible_edges_for

        edges = get_visible_edges_for(
            entity_id="character:lengxufan", data_dir=str(stack.base),
        )
        assert len(edges) >= 1, "应至少有一条可见 edge 用于测试"
        context = {
            "character": {"entity_id": "character:lengxufan", "name": "冷旭帆"},
            "user": {"entity_id": "user:demo", "name": "用户"},
            "scene": {"location": "307室"},
            "beliefs": [],
            "memories": [],
            "public_attributes": {},
            "user_lore_notes": [],
            "network_notes": edges,
        }
        prompt = build_v2_system_prompt(context)
        assert "【你目前知道的人/关系网络】" in prompt, f"应渲染 network block，prompt 片段: {prompt[-300:]}"
        # 不出现 event_id / edge_id
        assert "evt_" not in prompt
        assert "kedge_" not in prompt
        # 出现置信度文字标签
        assert any(tag in prompt for tag in ["基本可信", "半信半疑", "略有耳闻"])
        # 出现来源短句
        assert any(k in prompt for k in ["来源", "听人提起过", "被介绍认识", "被推荐联系"])

    def test_network_block_empty_when_no_edges(self, stack):
        """角色没有可见边 → prompt 不渲染 network block。"""
        from services.prompt_builder import build_v2_system_prompt
        context = {
            "character": {"entity_id": "character:lengxufan", "name": "冷旭帆"},
            "user": {"entity_id": "user:demo", "name": "用户"},
            "scene": {"location": "307室"},
            "beliefs": [],
            "memories": [],
            "public_attributes": {},
            "user_lore_notes": [],
            "network_notes": [],
        }
        prompt = build_v2_system_prompt(context)
        assert "【你目前知道的人/关系网络】" not in prompt

    def test_owner_only_edges_not_injected_for_other_user(self, stack):
        """visibility=owner + owner_user_id=alice 的边 → bob 看不到。"""
        from features.knowledge_network.service import record_edge, get_visible_edges_for

        # alice 的 owner 边
        record_edge(
            source_entity_id="user:alice",
            target_name="张三",
            edge_type="heard_of",
            visibility="owner",
            owner_user_id="alice",
            data_dir=str(stack.base),
            store=None,
        )
        # 检查 alice 能看到，bob 不能
        # 注意：store._edges 需要 owner_user_id 元数据
        from features.knowledge_network.store import KnowledgeNetworkStore
        kn = KnowledgeNetworkStore(data_dir=str(stack.base))
        # record_edge service 层会 patch owner_user_id，但我们刚用的是 service.record_edge
        alice_vis = get_visible_edges_for(
            entity_id="user:alice", owner_user_id="alice", data_dir=str(stack.base), store=kn,
        )
        bob_vis = get_visible_edges_for(
            entity_id="user:alice", owner_user_id="bob", data_dir=str(stack.base), store=kn,
        )
        assert len(alice_vis) >= 1, "alice 应看到自己的 owner 边"
        assert len(bob_vis) == 0, "bob 不应看到 alice 的 owner 边"


# ============================================================
# End-to-end
# ============================================================

class TestEndToEndPhase5B:
    def test_handle_chat_round_trip_with_intro(self, stack):
        """两轮 handle_chat + 介绍句式 + integrity 全通。"""
        r1 = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="我把张三介绍给你，以后有事找他帮忙。我还认识林一涵，她是我朋友",
        )
        kn_trace = [t for t in r1["trace"] if t["stage"] == "knowledge_network"][0]
        assert kn_trace["mentions"] >= 1

        r2 = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="对了，林一涵确实靠谱",
        )
        kbwd = [t for t in r2["trace"] if t["stage"] == "knowledge_network_backward"][0]
        # backward 应有 trace 条目；mentions 由 AI 回复内容决定（固定 reply engine 不含名字则为 0）
        assert "mentions" in kbwd
        assert isinstance(kbwd["mentions"], int)

        # integrity 始终 True
        assert stack.orchestrator.verify_integrity() is True

    def test_no_background_threads(self, stack):
        import threading as _t
        before = set(t.name for t in _t.enumerate())
        stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="我认识李四",
        )
        after = set(t.name for t in _t.enumerate())
        for tn in after - before:
            assert tn == "MainThread" or "Thread" not in tn, f"意外新增线程: {tn}"
