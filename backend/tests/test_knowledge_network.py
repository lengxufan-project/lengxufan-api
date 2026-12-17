"""Phase 5A: knowledge_network + shadow_entities + 双向传播 测试。"""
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
from features.knowledge_network.config_loader import load_knowledge_network_config  # noqa: E402
from features.knowledge_network.service import (  # noqa: E402
    get_visible_edges_for,
    is_known,
    list_edges,
    record_edge,
)
from features.knowledge_network.store import KnowledgeNetworkStore  # noqa: E402
from features.shadow_entities.config_loader import load_shadow_entities_config  # noqa: E402
from features.shadow_entities.service import (  # noqa: E402
    get_shadow,
    list_visible_shadows,
    upsert_from_mention,
)
from features.shadow_entities.store import ShadowEntitiesStore  # noqa: E402
from features.social_propagation.propagation import (  # noqa: E402
    propagate_backward,
    propagate_forward,
)


@pytest.fixture()
def kn_store(tmp_path):
    return KnowledgeNetworkStore(data_dir=str(tmp_path / "kn"))


@pytest.fixture()
def se_store(tmp_path):
    return ShadowEntitiesStore(data_dir=str(tmp_path / "se"))


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "v2_kn"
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
# store 层
# ============================================================

class TestKnowledgeNetworkStore:
    def test_record_edge_appends_jsonl(self, kn_store, tmp_path):
        kn_store.record_edge(
            source_entity_id="character:lengxufan",
            target_name="林一涵",
            edge_type="heard_of",
            speaker_entity_id="user:demo",
            visibility="character",
        )
        jsonl_path = tmp_path / "kn" / "knowledge_edges.jsonl"
        assert jsonl_path.exists()
        content = jsonl_path.read_text(encoding="utf-8")
        assert "林一涵" in content
        assert "heard_of" in content
        # UTF-8 ensure_ascii=False 验证
        assert "\\u" not in content

    def test_get_visible_edges_for_character_scope(self, kn_store):
        """visibility=character 边：只有 entity_id=source_entity_id 且 entity_id 是 character:* 可见。"""
        kn_store.record_edge(
            source_entity_id="character:lengxufan",
            target_name="张三",
            edge_type="heard_of",
            visibility="character",
        )
        # source=character:lengxufan，entity_id=character:lengxufan → 匹配
        vis = kn_store.get_visible_edges_for("character:lengxufan")
        assert len(vis) == 1
        # 换一个 source_entity_id → 查不到（get_visible_edges_for 严格按 source_entity_id 过滤）
        vis_other = kn_store.get_visible_edges_for("character:huangjingyun")
        assert vis_other == []

    def test_get_visible_edges_for_public_scope(self, kn_store):
        """visibility=public 边：source 匹配即可，不限制 entity_id 类型。"""
        kn_store.record_edge(
            source_entity_id="character:lengxufan",
            target_name="李四",
            edge_type="heard_of",
            visibility="public",
        )
        # source=character:lengxufan，entity_id=character:lengxufan → source 匹配 → 可见
        assert len(kn_store.get_visible_edges_for("character:lengxufan")) == 1

    def test_get_visible_edges_for_owner_scope(self, kn_store):
        """visibility=owner + owner_user_id 元数据 → 只有 source=user:X 且 owner_user_id 匹配可见。"""
        kn_store.record_edge(
            source_entity_id="user:alice",
            target_name="王五",
            edge_type="heard_of",
            visibility="owner",
        )
        # 手工 patch owner_user_id（service 层会做）
        kn_store._edges[-1]["owner_user_id"] = "alice"
        # 正确 owner → 可见
        vis_alice = kn_store.get_visible_edges_for("user:alice", owner_user_id="alice")
        assert len(vis_alice) == 1
        # 错误 owner → 不可见
        vis_bob = kn_store.get_visible_edges_for("user:alice", owner_user_id="bob")
        assert vis_bob == []
        # 没传 owner_user_id → 不可见（保守原则）
        vis_none = kn_store.get_visible_edges_for("user:alice")
        assert vis_none == []

    def test_is_known_true_after_edge(self, kn_store):
        kn_store.record_edge(
            source_entity_id="character:lengxufan",
            target_name="周子墨",
            edge_type="heard_of",
            visibility="character",
        )
        assert kn_store.is_known("character:lengxufan", "周子墨") is True
        assert kn_store.is_known("character:lengxufan", "不存在的人") is False

    def test_record_edge_repeat_confidence_bump(self, tmp_path):
        cfg = load_knowledge_network_config(force_reload=True)
        kn_store = KnowledgeNetworkStore(data_dir=str(tmp_path / "kn2"))
        e1 = record_edge(
            source_entity_id="character:lengxufan",
            target_name="沈晓雯",
            edge_type="heard_of",
            speaker_entity_id="user:demo",
            data_dir=str(tmp_path / "kn2"),
            store=kn_store,
        )
        e2 = record_edge(
            source_entity_id="character:lengxufan",
            target_name="沈晓雯",
            edge_type="heard_of",
            speaker_entity_id="user:demo",
            data_dir=str(tmp_path / "kn2"),
            store=kn_store,
        )
        assert e2["confidence"] > e1["confidence"], "repeat 同一 source/target/type → confidence 应 bump"


# ============================================================
# shadow_entities store + service
# ============================================================

class TestShadowEntities:
    def test_upsert_new_shadow(self, se_store):
        result = se_store.upsert(
            name="方芷晴",
            authority="user_message",
            source_entity_id="user:demo",
            source_event_id="evt_test",
        )
        assert result["name"] == "方芷晴"
        assert result["status"] == "shadow"
        assert result["mention_count"] == 1
        assert result["shadow_id"].startswith("shadow_")

    def test_upsert_repeat_accumulates(self, se_store):
        se_store.upsert(name="方芷晴", authority="user_message")
        updated = se_store.upsert(name="方芷晴", authority="user_message")
        assert updated["mention_count"] == 2
        assert updated["status"] == "shadow"  # threshold_mentions=3，还没到

    def test_provisional_after_threshold(self, se_store):
        for _ in range(3):
            se_store.upsert(name="方芷晴", authority="user_message")
        final = se_store.upsert(name="方芷晴", authority="user_message")
        assert final["mention_count"] >= 4
        assert final["status"] == "provisional"

    def test_upsert_does_not_touch_entities_json(self, se_store, stack):
        """硬约束：shadow store 绝不写 authority entities.json。"""
        entities_before = stack.entities._repository.all()
        se_store.upsert(name="张三", authority="user_message")
        entities_after = stack.entities._repository.all()
        # 传给不同目录，不会污染
        assert len(entities_before) == len(entities_after)

    def test_upsert_from_mention_matches_authority_entity(self, se_store, stack):
        """同名 authority entity 存在 → 不新建 shadow，只记 linked_entity_id。"""
        # stack.entities 里 seed_defaults 有 character:lengxufan
        result = upsert_from_mention(
            name="冷旭帆",  # authority entity 已存在
            authority="user_message",
            source_entity_id="user:demo",
            entities=stack.entities,
            data_dir=str(stack.base),
            store=se_store,
        )
        assert result.get("matched_authority") is True
        assert result.get("linked_entity_id") is not None
        assert result.get("created") is False
        # 没有新建 shadow
        shadows = se_store.all()
        assert len(shadows) == 0


# ============================================================
# 传播层
# ============================================================

class TestPropagation:
    def test_propagate_forward_writes_shadow_and_edge(self, stack):
        """用户提到角色不知道的人 → 写 shadow + knowledge edge。"""
        before_edges = len(list_edges(data_dir=str(stack.base)))
        before_shadows = len(ShadowEntitiesStore(data_dir=str(stack.base)).all())

        result = propagate_forward(
            user_message="我认识林一涵，她是我朋友，也住在307室",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_propagate_test",
            events_service=stack.events,
            data_dir=str(stack.base),
            entities=stack.entities,
        )
        assert result["mentions_count"] >= 1, "应至少提取到 '林一涵'"
        assert len(result["new_edges"]) >= 1
        assert len(result["new_shadows"]) >= 1
        assert len(result["shadow_events"]) >= 1
        assert len(result["edge_events"]) >= 1

        # 角色侧 visible edges 应查到
        vis = get_visible_edges_for(
            entity_id="character:lengxufan",
            data_dir=str(stack.base),
        )
        assert any(e.get("target_name") == "林一涵" for e in vis), "角色应 heard_of 林一涵"

        # 新 shadow 记录在 shadow_entities.json
        new_shadows = ShadowEntitiesStore(data_dir=str(stack.base)).all()
        assert len(new_shadows) > before_shadows

        # verify_integrity 通过（系统事件追加后哈希链仍完整）
        assert stack.orchestrator.verify_integrity() is True

    def test_propagate_forward_introduce_sentence(self, stack):
        """'我把张三介绍给你' → introduced_by edge_type。"""
        result = propagate_forward(
            user_message="我把张三介绍给你，以后可以找他帮忙",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_intro_test",
            events_service=stack.events,
            data_dir=str(stack.base),
            entities=stack.entities,
        )
        vis = get_visible_edges_for(
            entity_id="character:lengxufan",
            data_dir=str(stack.base),
        )
        intro_edges = [e for e in vis if e.get("target_name") == "张三" and e.get("edge_type") == "introduced_by"]
        assert len(intro_edges) >= 1, f"应生成 introduced_by edge，实际 edges={vis}"

    def test_propagate_backward_writes_user_side_edge(self, stack):
        """角色回复里提到的人 → 用户侧 heard_of。"""
        result = propagate_backward(
            ai_reply="……我也认识王五，他以前是我室友。",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            ai_event_id="evt_bwd_test",
            events_service=stack.events,
            data_dir=str(stack.base),
            entities=stack.entities,
        )
        assert result["mentions_count"] >= 1
        # 用户侧 owner edge（需要 owner_user_id 元数据）
        all_edges = list_edges(data_dir=str(stack.base))
        user_edges = [e for e in all_edges if e.get("source_entity_id") == "user:demo" and e.get("target_name") == "王五"]
        assert len(user_edges) >= 1, f"用户侧应有王五 edge，实际 {all_edges}"

    def test_repeat_mention_no_new_system_event(self, stack):
        """repeat 同一 source/target/edge_type 不再追加 network_mention 系统事件。"""
        # 第一次
        r1 = propagate_forward(
            user_message="我认识林一涵",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_first",
            events_service=stack.events,
            data_dir=str(stack.base),
        )
        events_after_first = len(stack.events.list_events(limit=0))

        # 第二次（相同 source/target/type）
        r2 = propagate_forward(
            user_message="对了，我还认识林一涵",
            char_entity_id="character:lengxufan",
            user_entity_id="user:demo",
            user_event_id="evt_second",
            events_service=stack.events,
            data_dir=str(stack.base),
        )
        events_after_second = len(stack.events.list_events(limit=0))

        # 第二次不追加新的 network_mention（shadow 不重复创建）
        # 允许 shadow_entity_recorded 不追加（因为 shadow 已存在）
        # 但也不追加 edge_events（因为 edge 类型完全相同）
        assert len(r2["edge_events"]) == 0, "repeat 不应追加新的 network_mention 系统事件"


# ============================================================
# handle_chat 端到端
# ============================================================

class TestEndToEnd:
    def test_handle_chat_propagates_forward_and_backward(self, stack):
        """两轮 handle_chat：第一轮用户提及 → 角色侧 edges；第二轮 AI 回复 → 用户侧 edges。"""
        # Round 1: 用户提及新人物
        r1 = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="我认识林一涵，她是我朋友，也住在307室",
            location="307室",
        )
        kn_trace = [t for t in r1["trace"] if t["stage"] == "knowledge_network"][0]
        assert kn_trace["mentions"] >= 1
        assert kn_trace["visible_edges_for_char"] >= 1
        assert kn_trace["shadows_seen"] >= 1

        # Round 1 后 verify_integrity
        assert stack.orchestrator.verify_integrity() is True

        # Round 2: AI 回复里可能反向传播（default_reply_engine 固定回复，不包含人名；
        # 所以 backward 提及数应为 0，但 trace 条目应存在）
        r2 = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="去图书馆看看书吧",
        )
        kb_trace = [t for t in r2["trace"] if t["stage"] == "knowledge_network_backward"][0]
        assert kb_trace is not None  # backward 始终有 trace 条目

        # 角色侧可见 edges 已持久化（shadow/edge 不随本轮丢失）
        vis = get_visible_edges_for(
            entity_id="character:lengxufan",
            data_dir=str(stack.base),
        )
        assert any(e.get("target_name") == "林一涵" for e in vis)

    def test_handle_chat_integrity_preserved_after_propagation(self, stack):
        """多轮 handle_chat 后 verify_integrity 仍为 True。"""
        for _ in range(3):
            stack.orchestrator.handle_chat(
                user_id="demo",
                char_id="lengxufan",
                message="你好，我认识张三，他是我朋友",
            )
        assert stack.orchestrator.verify_integrity() is True

    def test_no_background_threads(self, stack):
        """硬约束：handle_chat 不启动后台线程。"""
        import threading as _t
        before = set(t.name for t in _t.enumerate())
        stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好，我认识李四",
        )
        after = set(t.name for t in _t.enumerate())
        new_threads = after - before
        # 只允许主线程；没有 Timer/后台守护线程
        for tn in new_threads:
            assert tn == "MainThread" or "Thread" not in tn, f"意外新增线程: {tn}"


# ============================================================
# 配置 + 路径注入 + UTF-8
# ============================================================

class TestConfigAndPaths:
    def test_config_defaults(self):
        cfg = load_knowledge_network_config(force_reload=True)
        assert cfg["enabled"] is True
        assert "heard_of" in cfg["edge_types"]
        assert "introduced_by" in cfg["edge_types"]
        assert cfg["default_visibility"] in ("owner", "public", "character")
        assert cfg["max_inject_edges"] >= 1

        sec_cfg = load_shadow_entities_config(force_reload=True)
        assert sec_cfg["enabled"] is True
        assert sec_cfg["promotion_enabled"] is False  # 默认关闭

    def test_store_data_in_v2_data_dir(self, tmp_path):
        kn_store = KnowledgeNetworkStore(data_dir=str(tmp_path))
        kn_store.record_edge(
            source_entity_id="character:x",
            target_name="甲",
            edge_type="heard_of",
        )
        se_store = ShadowEntitiesStore(data_dir=str(tmp_path))
        se_store.upsert(name="甲")
        kn_path = tmp_path / "knowledge_edges.jsonl"
        se_path = tmp_path / "shadow_entities.json"
        assert kn_path.exists()
        assert se_path.exists()
        # UTF-8 ensure_ascii=False
        with open(str(kn_path), "r", encoding="utf-8") as fh:
            content = fh.read()
        assert "甲" in content
        assert "\\u" not in content

    def test_shadow_never_writes_entities_json(self, tmp_path, stack):
        """硬约束：shadow_entities 默认不写 authority entities.json。"""
        shadow_store = ShadowEntitiesStore(data_dir=str(tmp_path))
        entities_before = len(stack.entities._repository.all())
        shadow_store.upsert(name="测试名", authority="character_mention")
        entities_after = len(stack.entities._repository.all())
        assert entities_before == entities_after
