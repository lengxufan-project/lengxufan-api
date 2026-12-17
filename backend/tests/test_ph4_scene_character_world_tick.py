"""Phase 4 测试：场景/道具一致性 + character_life + world_tick。"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from features.character_life.service import get_character_life  # noqa: E402
from events.scene_rules import (  # noqa: E402
    detect_location_intent,
    info_channels_for,
    reload_scenes_config,
    scene_danger_level,
    scene_danger_words,
    scene_environment,
    scene_forbidden_items,
    scene_visible_items,
)
from features.world_tick.tick import maybe_emit_world_tick  # noqa: E402
from features.world_tick.config_loader import load_world_tick_config  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import VirtualBeingOrchestrator, default_reply_engine  # noqa: E402
from services.prompt_builder import build_v2_system_prompt  # noqa: E402


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "v2_ph4"
    base.mkdir()
    entity_repo = JsonEntityRepository(str(base / "entities.json"))
    entities = EntityService(entity_repo)
    cognition = CognitionService(JsonCognitionRepository(str(base / "cognition.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"),
        str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=cognition,
        events=events,
        memory=memory,
        reply_engine=default_reply_engine,
    )
    orchestrator.seed_defaults()
    reload_scenes_config()  # 强制从 scenes.json 刷新
    return SimpleNamespace(
        base=base,
        entities=entities,
        cognition=cognition,
        events=events,
        memory=memory,
        orchestrator=orchestrator,
    )


# ============================================================
# Phase 4A: 场景/道具一致性
# ============================================================

class TestSceneConfig:
    """scenes.json 配置加载与工具函数验证。"""

    def test_307室_visible_items(self):
        items = scene_visible_items("307室")
        assert "书桌" in items
        assert "床" in items
        assert "台灯" in items

    def test_307室_forbidden_items(self):
        forbidden = scene_forbidden_items("307室")
        assert "借阅台" in forbidden
        assert "管理员" in forbidden
        assert "方向盘" in forbidden

    def test_307室_environment(self):
        env = scene_environment("307室")
        assert "宿舍" in env

    def test_307室_danger_level(self):
        assert scene_danger_level("307室") == 1

    def test_library_visible_items(self):
        items = scene_visible_items("图书馆")
        assert "借阅台" in items
        assert "管理员" in items
        assert "书架" in items

    def test_library_forbidden_items(self):
        forbidden = scene_forbidden_items("图书馆")
        assert "床" in forbidden
        assert "方向盘" in forbidden

    def test_unknown_location_returns_empty_lists(self):
        assert scene_visible_items("月球基地") == []
        assert scene_forbidden_items("月球基地") == []
        assert scene_environment("月球基地") == ""
        assert scene_danger_level("月球基地") == 1


class TestLocationDetection:
    """场景迁移关键词识别。"""

    def test_library_keyword_triggers_location(self):
        loc = detect_location_intent("图书馆空调坏了")
        assert loc == "图书馆"

    def test_eating_keyword_triggers_location(self):
        loc = detect_location_intent("去吃饭吧")
        assert loc == "食堂"

    def test_no_intent_returns_none(self):
        assert detect_location_intent("今天天气不错") is None

    def test_info_channels_for_library(self):
        channels = info_channels_for("图书馆")
        assert len(channels) > 0

    def test_info_channels_for_unknown(self):
        assert info_channels_for("月球基地") == []


class TestPropConstraintInPrompt:
    """prompt_builder._build_prop_constraint 必须反映场景配置。"""

    def test_307室_prompt_contains_forbidden_warning(self):
        context = {
            "character": {"entity_id": "character:lengxufan", "name": "冷旭帆"},
            "user": {"entity_id": "user:demo", "name": "来访者"},
            "scene": {"location": "307室"},
            "beliefs": [],
            "memories": [],
            "public_attributes": {},
        }
        prompt = build_v2_system_prompt(context)
        # 307室的禁止物品应该在 prompt 中体现
        assert "借阅台" in prompt or "道具约束" in prompt or "禁止虚构" in prompt

    def test_library_prompt_contains_library_items(self):
        context = {
            "character": {"entity_id": "character:lengxufan", "name": "冷旭帆"},
            "user": {"entity_id": "user:demo", "name": "来访者"},
            "scene": {"location": "图书馆"},
            "beliefs": [],
            "memories": [],
            "public_attributes": {},
        }
        prompt = build_v2_system_prompt(context)
        # 图书馆的可见物品应该在 prompt 中体现
        assert "借阅台" in prompt or "管理员" in prompt or "道具约束" in prompt


class TestSceneConsistencyThroughOrchestrator:
    """orchestrator 完整场景迁移 + 道具约束链路。"""

    def test_library_aircon_message_migrates(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="图书馆空调坏了",
        )
        scene = result["scene"]
        assert scene["location"] == "图书馆"

    def test_reply_is_string_after_scene_migration(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="去食堂吃饭吧",
        )
        assert isinstance(result["reply"], str)

    def test_consistency_gate_trace_exists(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        trace_stages = {t["stage"] for t in result["trace"]}
        assert "consistency_gate" in trace_stages


# ============================================================
# Phase 4B: character_life
# ============================================================

class TestCharacterLife:
    """character_life 只读查询。"""

    def test_lengxufan_loads(self):
        life = get_character_life("lengxufan")
        assert life is not None
        assert life.get("personality_type") == "冷静克制型"
        assert "duties" in life
        assert "schedule" in life

    def test_huangjingyun_loads(self):
        life = get_character_life("huangjingyun")
        assert life is not None
        assert life.get("personality_type") == "热情外向型"

    def test_unknown_char_falls_back_to_default(self):
        life = get_character_life("completely_nonexistent_char_xyz123")
        assert life is not None
        # 默认配置中 personality_type 是 "普通型"
        assert life.get("personality_type") == "普通型"

    def test_no_secrets_in_character_life(self):
        life = get_character_life("lengxufan")
        import json
        dumped = json.dumps(life, ensure_ascii=False)
        assert "secrets" not in dumped.lower()
        assert "password" not in dumped.lower()
        assert "real_identity" not in dumped.lower()

    def test_all_required_present(self):
        required = [
            "duties", "schedule", "goals", "resource_constraints",
            "info_boundaries", "relationship_stage_defaults",
            "personality_type", "dependency_level",
            "objective_triggers", "subjective_impulses",
            "restraint_style", "life_cost", "cooldown_baseline",
            "expression_profile",
        ]
        life = get_character_life("lengxufan")
        for field in required:
            assert field in life, f"character_life 缺少字段: {field}"


# ============================================================
# Phase 4B: world_tick
# ============================================================

class TestWorldTickConfig:
    """world_tick 配置加载。"""

    def test_config_loads(self):
        cfg = load_world_tick_config()
        assert cfg.get("enabled") is True
        assert cfg.get("max_per_turn", 0) >= 1

    def test_config_has_templates(self):
        cfg = load_world_tick_config()
        templates = cfg.get("templates") or {}
        assert len(templates) > 0


class TestWorldTickEmission:
    """world_tick 事件生成与追加。"""

    def test_tick_returns_list(self):
        results = maybe_emit_world_tick(
            events_service=None,
            scene_state={"location": "307室"},
        )
        assert isinstance(results, list)

    def test_tick_empty_location_returns_empty(self):
        results = maybe_emit_world_tick(
            events_service=None,
            scene_state={"location": ""},
        )
        assert results == []

    def test_tick_no_scene_returns_empty(self):
        results = maybe_emit_world_tick(
            events_service=None,
            scene_state={},
        )
        assert results == []

    def test_event_service_append_preserves_hash_chain(self, stack):
        """追加 world_tick 事件后 verify_integrity 仍通过。"""
        before = stack.events.verify_integrity()
        assert before is True

        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )

        after = stack.events.verify_integrity()
        assert after is True, "追加 world_tick 后哈希链断裂"

    def test_world_tick_event_has_correct_action_type(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        trace_stages = {t["stage"] for t in result["trace"]}
        assert "world_tick" in trace_stages

        # 检查 trace 中的 world_tick 记录
        tick_trace = [t for t in result["trace"] if t["stage"] == "world_tick"][0]
        assert "emitted" in tick_trace
        assert "summary" in tick_trace
        assert "categories" in tick_trace

    def test_world_tick_frequency_limited_by_config(self, stack):
        """max_per_turn=1 时，单轮最多 1 条 world_tick 事件。"""
        # 触发多轮对话看 world_tick 是否受 max_per_turn 限制
        for _ in range(5):
            result = stack.orchestrator.handle_chat(
                user_id="demo",
                char_id="lengxufan",
                message="你好",
            )
            tick_traces = [t for t in result["trace"] if t["stage"] == "world_tick"]
            for tt in tick_traces:
                cats = tt.get("categories") or []
                assert len(cats) <= 1, "单轮 world_tick category 数量超过 max_per_turn"

    def test_reply_always_string_even_with_world_tick(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        assert isinstance(result["reply"], str)

    def test_consistency_gate_still_works_after_world_tick(self, stack):
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        gate_trace = [t for t in result["trace"] if t["stage"] == "consistency_gate"]
        assert len(gate_trace) == 1

    def test_event_count_increases_by_at_least_2(self, stack):
        """每轮至少追加 user + ai 两条事件，可能有 world_tick / relationship_stage_changed 等系统事件。"""
        before = len(stack.events.list_events(limit=0))
        stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        after = len(stack.events.list_events(limit=0))
        assert after >= before + 2  # user + ai
        # 上限放宽：Phase 8A 新增 body_state/contact_percepts advance（不追加事件），
        # Phase 8B 新增 relationship_stage_changed 系统事件（阶段变化时追加）
        assert after <= before + 5


# ============================================================
# world_tick 绑定 character_life 增量
# ============================================================

class TestWorldTickLifeBinding:
    """tick.py 优先从 character_life.duties/schedule/goals 匹配 location 生成候选事件。"""

    def test_generate_from_life_matches_duty(self):
        """location='307室' 匹配 duty='维护宿舍日常'。"""
        from features.world_tick.tick import _generate_from_life, _match_life_text

        life = {
            "duties": ["上学", "写作业", "维护宿舍日常"],
            "schedule": {
                "morning": "起床洗漱",
                "evening": "回宿舍或食堂",
            },
            "goals": ["完成学业"],
        }
        # 直接测纯匹配函数
        matched = _match_life_text(life, "307室")
        assert matched is not None, "307室 应匹配到 life duties/schedule 里的宿舍相关片段"
        assert "宿舍" in matched or "维护" in matched

        # 测完整生成
        payload = _generate_from_life(life, "307室")
        assert payload is not None
        assert payload["source"] == "life"
        assert payload["category"] == "life_bound"
        assert "307室" in payload["summary"]

    def test_generate_from_life_matches_schedule(self):
        """location='图书馆' 匹配 schedule='图书馆自习'。"""
        from features.world_tick.tick import _generate_from_life

        life = {
            "duties": ["上学"],
            "schedule": {
                "daytime": "在教室上课，偶尔图书馆自习",
            },
            "goals": ["完成学业"],
        }
        payload = _generate_from_life(life, "图书馆")
        assert payload is not None
        assert payload["source"] == "life"
        assert "图书馆" in payload["summary"]

    def test_generate_from_life_empty_life_returns_none(self):
        """空生活卡（无 duties/schedule/goals）→ 无匹配。"""
        from features.world_tick.tick import _generate_from_life

        empty_life = {"duties": [], "schedule": {}, "goals": []}
        payload = _generate_from_life(empty_life, "307室")
        assert payload is None

    def test_generate_from_life_no_overlap_returns_none(self):
        """location='月球基地' 与 life 关键词无重叠 → 无匹配。"""
        from features.world_tick.tick import _generate_from_life

        life = {
            "duties": ["上学", "维护宿舍日常"],
            "schedule": {"evening": "回宿舍或食堂"},
            "goals": ["完成学业"],
        }
        payload = _generate_from_life(life, "月球基地")
        assert payload is None

    def test_world_tick_trace_source_field(self, stack):
        """orchestrator handle_chat trace 里 world_tick 条目含 source 字段（life/fallback/none）。"""
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        tick_trace = [t for t in result["trace"] if t["stage"] == "world_tick"][0]
        assert "source" in tick_trace, "world_tick trace 必须含 source 字段"
        assert tick_trace["source"] in ("life", "fallback", "none")

    def test_world_tick_payload_has_source_field(self, stack):
        """maybe_emit_world_tick 返回的 payload 含 source 字段。"""
        result = stack.orchestrator.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="去图书馆看看书吧",
        )
        # 取最近的 world_tick 事件 payload
        events = stack.events.list_events(limit=10)
        tick_events = [e for e in events if e.get("action_type") == "world_tick"]
        for ev in tick_events:
            payload = ev.get("payload") or {}
            if payload:
                assert "source" in payload, "world_tick 事件 payload 应含 source"
                assert payload["source"] in ("life", "fallback")
