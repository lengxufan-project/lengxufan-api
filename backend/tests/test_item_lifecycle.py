"""物品生命周期 MVP 测试集。

覆盖：
  1. EntityRecord metadata.item_lifecycle 默认值（旧数据兼容）
  2. advance_item_age 不跳步、状态转换、multiplier 影响
  3. advance_scene_items 过滤逻辑（location 匹配 + entity_type）
  4. 事件写入 action_type="item_state_change" / initiator_kind="system"
  5. public_view 安全（不暴露内部数字）
  6. orchestrator hook 空场景零副作用
  7. 环境变量 ILC_STEP_MINUTES 覆盖
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from features.item_lifecycle.advance import advance_item_age, advance_scene_items  # noqa: E402
from features.item_lifecycle.config_loader import load_config, reset_cache  # noqa: E402
from features.item_lifecycle.state import (  # noqa: E402
    condition_desc_for,
    default_lifecycle_meta,
    merge_lifecycle_meta,
    state_from_durability,
)
from entities.models import EntityRecord, IdentityCore  # noqa: E402
from entities.repository import JsonEntityRepository  # noqa: E402
from entities.service import EntityService  # noqa: E402
from events.models import SceneState  # noqa: E402
from events.repository import JsonlEventRepository  # noqa: E402
from events.service import EventService  # noqa: E402


# ---------- Fixtures ----------

@pytest.fixture(autouse=True)
def _clear_ilc_cache():
    reset_cache()
    yield
    reset_cache()


def _make_entity(entity_id, entity_type, name, *,
                 location="307室", durability=None,
                 multiplier=None, last_aged_at=None,
                 age_days=0.0, state="intact") -> EntityRecord:
    ilc_meta = default_lifecycle_meta(
        durability=durability, multiplier=multiplier, now_narrative=last_aged_at,
    )
    ilc_meta["age_days"] = age_days
    ilc_meta["state"] = state
    if last_aged_at is not None:
        ilc_meta["last_aged_at"] = last_aged_at
    return EntityRecord(
        entity_id=entity_id,
        entity_type=entity_type,
        name=name,
        gender="未知",
        identity_core=IdentityCore(real_name=name, real_identity=f"entity:{entity_id}"),
        public_attributes={"location": location},
        metadata={"item_lifecycle": ilc_meta},
    )


def _make_entity_service(tmp_path, *records) -> EntityService:
    repo = JsonEntityRepository(str(tmp_path / "entities.json"))
    if records:
        for r in records:
            repo.upsert(r)
    return EntityService(repo)


def _make_events_service(tmp_path) -> EventService:
    ev_repo = JsonlEventRepository(
        str(tmp_path / "events.jsonl"),
        str(tmp_path / "scene.json"),
    )
    return EventService(ev_repo)


# ---------- 1. 默认值 / 旧数据兼容 ----------

class TestDefaultMeta:
    def test_default_lifecycle_meta_has_all_keys(self):
        meta = default_lifecycle_meta()
        for key in ("age_days", "durability", "state", "last_aged_at",
                    "last_usage_minutes", "degradation_log", "multiplier"):
            assert key in meta
        assert meta["state"] == "intact"
        assert meta["durability"] == 100

    def test_merge_lifecycle_meta_on_empty(self):
        """完全没有 item_lifecycle 的旧 metadata → merge 后自动补全默认值。"""
        merged = merge_lifecycle_meta({}, config={})
        assert merged["state"] == "intact"
        assert merged["durability"] == 100

    def test_merge_lifecycle_meta_type_default_weapon(self):
        """entity_type='weapon' → durability=100, multiplier=1.0。"""
        cfg = {
            "per_type_defaults": {
                "weapon": {"durability": 100, "multiplier": 1.0},
                "consumable": {"durability": 240, "multiplier": 2.0},
            },
        }
        merged = merge_lifecycle_meta({}, entity_type="weapon", config=cfg)
        assert merged["durability"] == 100
        assert merged["multiplier"] == 1.0

    def test_merge_lifecycle_meta_preserves_existing(self):
        """已有 meta 的记录 merge 后不覆盖已有字段。"""
        existing = {"age_days": 50.0, "durability": 20, "state": "worn"}
        merged = merge_lifecycle_meta(existing, config={})
        assert merged["age_days"] == 50.0
        assert merged["durability"] == 20
        assert merged["state"] == "worn"


# ---------- 2. state_from_durability ----------

class TestStateFromDurability:
    def test_intact_worn_broken_depleted(self):
        thresholds = {"worn_at": 30, "broken_at": 10, "depleted_at": 0}
        assert state_from_durability(80, thresholds) == "intact"
        assert state_from_durability(25, thresholds) == "worn"
        assert state_from_durability(5, thresholds) == "broken"
        assert state_from_durability(0, thresholds) == "depleted"
        assert state_from_durability(-5, thresholds) == "depleted"

    def test_default_thresholds_when_missing(self):
        assert state_from_durability(5, {}) == "broken"


# ---------- 3. advance_item_age 核心 ----------

class TestAdvanceItemAge:
    def test_no_change_when_delta_below_step(self):
        cfg = {
            "degradation_minutes_step": 1440,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
        }
        record = _make_entity(
            entity_id="it1", entity_type="item", name="短刀",
            durability=80, last_aged_at="2026-09-01T08:00:00",
        )
        # 只过了 1 小时（< 1440 分钟步长）
        result = advance_item_age(record, "2026-09-01T09:00:00", cfg)
        assert result["changed"] is False

    def test_state_transition_worn(self):
        cfg = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
        }
        record = _make_entity(
            entity_id="it2", entity_type="item", name="短刀",
            durability=100, last_aged_at="2026-09-01T08:00:00",
        )
        # 过 30 天：durability -= 30 * 1 / 30 = 1 → 不触发 worn
        # 过 30 * 100 = 3000 天 → durability 约 0.67 → broken
        now = "2026-09-01T08:00:00"
        # 手动调整：把 last_aged_at 设为 30 天前
        # 每 30 天 durability 降 1，要降到 30（worn 阈值）需要 70 * 30 = 2100 天
        old = "2018-12-01T08:00:00"  # 距 2026-09-01 约 2730 天
        record.metadata["item_lifecycle"]["last_aged_at"] = old
        result = advance_item_age(record, now, cfg)
        assert result["changed"] is True
        assert result["durability"] <= 30
        # 状态应该是 worn / broken / depleted 之一
        assert result["new_state"] in ("worn", "broken", "depleted")

    def test_multiplier_accelerates_decay(self):
        cfg_slow = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
        }
        cfg_fast = dict(cfg_slow)
        cfg_fast["global_multiplier"] = 4.0

        old = "2026-08-01T08:00:00"  # 31 天前
        now = "2026-09-01T08:00:00"
        r1 = _make_entity("it_slow", "item", "A", durability=100, last_aged_at=old)
        r2 = _make_entity("it_fast", "item", "B", durability=100, multiplier=4.0, last_aged_at=old)

        slow = advance_item_age(r1, now, cfg_slow)
        fast = advance_item_age(r2, now, cfg_fast)
        assert fast["durability"] < slow["durability"]

    def test_first_advance_defaults_to_24h(self):
        """没有 last_aged_at 的物品首次衰减按 24 小时算。"""
        cfg = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
        }
        record = _make_entity("it_first", "item", "C", durability=100, last_aged_at=None)
        result = advance_item_age(record, "2026-09-01T08:00:00", cfg)
        assert result["changed"] is True
        assert result["age_days"] >= 0.0  # 至少推进了一些


# ---------- 4. advance_scene_items 过滤 + 事件写入 ----------

class TestAdvanceSceneItems:
    def test_location_filter_excludes_items_in_other_scene(self, tmp_path):
        cfg = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
            "condition_desc_map": {"intact": ["完好"], "worn": ["表面已经磨损"],
                                    "broken": ["已经坏掉了"], "depleted": ["耗尽"]},
        }
        old_time = "2025-01-01T08:00:00"
        # 一件在 307 室，一件在 会议室
        e1 = _make_entity("it_307", "item", "短刀", location="307室", durability=50, last_aged_at=old_time)
        e2 = _make_entity("it_mtg", "item", "长剑", location="会议室", durability=50, last_aged_at=old_time)
        es = _make_entity_service(tmp_path, e1, e2)
        ev = _make_events_service(tmp_path)

        now = "2026-09-01T08:00:00"
        events_written = advance_scene_items(
            entity_service=es, events_service=ev,
            scene_location="307室", now_narrative=now,
            config=cfg,
        )
        # 只 307 室那件被处理
        entities_changed = {e["entity_id"] for e in events_written}
        assert "it_307" in entities_changed
        assert "it_mtg" not in entities_changed

    def test_no_item_in_scene_returns_empty(self, tmp_path):
        cfg = {"degradation_minutes_step": 60, "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0}}
        es = _make_entity_service(tmp_path)
        ev = _make_events_service(tmp_path)
        events_written = advance_scene_items(
            entity_service=es, events_service=ev,
            scene_location="307室", now_narrative="2026-09-01T08:00:00",
            config=cfg,
        )
        assert events_written == []

    def test_event_written_with_correct_action_type(self, tmp_path):
        cfg = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
        }
        old_time = "2024-01-01T08:00:00"
        e1 = _make_entity("it_ev", "item", "匕首", location="307室", durability=100, last_aged_at=old_time)
        es = _make_entity_service(tmp_path, e1)
        ev = _make_events_service(tmp_path)

        advance_scene_items(
            entity_service=es, events_service=ev,
            scene_location="307室", now_narrative="2026-09-01T08:00:00",
            config=cfg,
        )
        # 事件库里应该有一条 system / item_state_change
        all_events = ev._repository.all()
        system_events = [e for e in all_events if e.initiator_kind == "system"]
        assert system_events, "至少应有一条 system 事件"
        assert system_events[0].action_type == "item_state_change"

    def test_entity_service_update_reflects_condition_desc(self, tmp_path):
        cfg = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
            "global_multiplier": 1.0,
            "condition_desc_map": {"intact": ["完好"], "worn": ["表面已经磨损"],
                                    "broken": ["已经坏掉了"], "depleted": ["耗尽"]},
        }
        old_time = "2024-01-01T08:00:00"
        e1 = _make_entity("it_patch", "item", "小刀", location="307室", durability=80, last_aged_at=old_time)
        es = _make_entity_service(tmp_path, e1)
        ev = _make_events_service(tmp_path)

        advance_scene_items(
            entity_service=es, events_service=ev,
            scene_location="307室", now_narrative="2026-09-01T08:00:00",
            config=cfg,
        )
        # 再取 public_view，应该能看到 condition_desc（文字描述）
        pub = es.public_view("it_patch")
        assert "condition_desc" in pub["public_attributes"]
        # 公开视图绝不能有内部字段
        for forbidden in ("age_days", "durability", "multiplier", "degradation_log", "last_aged_at"):
            assert forbidden not in pub["public_attributes"]


# ---------- 5. public_view 安全 ----------

class TestPublicViewSafety:
    def test_metadata_item_lifecycle_never_exposed(self, tmp_path):
        """EntityRecord.public_view() 只返回 public_attributes，绝不返回 metadata 中的内部字段。"""
        e1 = _make_entity("it_sec", "item", "剑", location="307室", durability=99)
        es = _make_entity_service(tmp_path, e1)
        pub = es.public_view("it_sec")
        # public_view 顶层就没有 metadata 键
        assert "metadata" not in pub
        # public_attributes 里也没有内部字段
        for forbidden in ("age_days", "durability", "multiplier", "degradation_log",
                          "last_aged_at", "item_lifecycle"):
            assert forbidden not in pub["public_attributes"]


# ---------- 6. condition_desc_for ----------

class TestConditionDesc:
    def test_known_states_map_to_text(self):
        cfg = {
            "condition_desc_map": {
                "intact": ["完好", "崭新"],
                "worn": ["表面已经磨损", "出现划痕"],
            }
        }
        assert condition_desc_for("worn", cfg) in ("表面已经磨损", "出现划痕")

    def test_unknown_state_falls_back_to_safe_default(self):
        assert isinstance(condition_desc_for("mystery", {}), str)


# ---------- 7. 配置加载器 ----------

class TestConfigLoaderForItemLifecycle:
    def test_missing_file_returns_default(self, tmp_path):
        cfg = load_config(str(tmp_path / "not_exist.json"))
        assert "per_type_defaults" in cfg
        assert cfg["degradation_minutes_step"] == 60

    def test_env_override_step_minutes(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ILC_STEP_MINUTES", "30")
        cfg = load_config(str(tmp_path / "not_exist.json"), force_reload=True)
        assert cfg["degradation_minutes_step"] == 30


# ---------- 8. orchestrator hook 空场景零副作用 ----------

class TestOrchestratorHookEmptyScene:
    """构造一个极简 orchestrator，调用 advance_scene_items 空场景路径。"""

    def test_empty_scene_no_events_no_errors(self, tmp_path):
        cfg = {
            "degradation_minutes_step": 60,
            "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
        }
        es = _make_entity_service(tmp_path)
        ev = _make_events_service(tmp_path)
        # 空 entity 库，空场景，应该不报错返回 []
        events = advance_scene_items(
            entity_service=es, events_service=ev,
            scene_location="不存在的房间", now_narrative="2026-09-01T08:00:00",
            config=cfg,
        )
        assert events == []
        # scene.json 不应该被破坏
        assert ev._repository.load_scene().location == "307室"  # 默认场景
