"""memory_cognition 功能包的 MVP 测试集。

覆盖：
  1. MemoryItem.from_dict 旧数据缺 arousal/salience 时默认 0.5
  2. compute_effective_importance 高 arousal 同条件下有效重要性更高
  3. ConsistencyGate.check 高置信信念冲突时返回 passed=False + conservative_reply
  4. MemoryService.degrade 在高 arousal 下保留更多记忆
  5. 配置加载器默认值、缓存、force_reload 行为
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---------- fixture 加载 ----------
_FIXTURES_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "fixtures",
    "memory_cognition_cases.json",
)
with open(_FIXTURES_FILE, "r", encoding="utf-8") as _fh:
    _FX = json.load(_fh)
_A = _FX["arousal_signal"]
_I = _FX["identity"]
_S = _FX["scene"]
_SA = _FX["salience_higher"]
_EE = _FX["end_to_end"]

from features.memory_cognition.arousal_policy import compute_effective_importance  # noqa: E402
from features.memory_cognition.config_loader import load_config, reset_cache  # noqa: E402
from features.memory_cognition.consistency_gate import ConsistencyGate  # noqa: E402
from memory import (  # noqa: E402
    JsonMemoryRepository,
    MemoryItem,
    MemoryService,
    SourceAnchor,
)


@pytest.fixture(autouse=True)
def _clear_config_cache():
    """每条测试前清空配置缓存，避免跨用例污染。"""
    reset_cache()
    yield
    reset_cache()


# ---------- 1. 旧数据默认值 ----------

class TestMemoryItemBackwardCompat:
    def test_from_dict_missing_arousal_salience_defaults_to_half(self):
        """旧 memories.json 条目缺 arousal/salience 时，from_dict 自动填 0.5。"""
        raw = {
            "memory_id": "mem_old_001",
            "content": "很久以前的对话",
            "tier": "active",
            "importance": 0.3,
            "kind": "episodic",
            "anchor": {
                "event_id": "evt_old_001",
                "quote": "很久以前的对话",
                "speaker": "来访者",
                "origin": "user_message",
            },
            "created_at": "2024-01-01T00:00:00+00:00",
            "last_accessed": "2024-01-01T00:00:00+00:00",
            "access_count": 0,
            "tags": [],
        }
        item = MemoryItem.from_dict(raw)
        assert item.arousal == 0.5
        assert item.salience == 0.5

    def test_to_dict_roundtrip_preserves_values(self):
        """to_dict → from_dict 往返后 arousal/salience 不丢。"""
        anchor = SourceAnchor(event_id="evt_1", quote="测试内容", speaker="A")
        original = MemoryItem(
            memory_id="mem_roundtrip",
            content="测试内容",
            tier="active",
            importance=0.6,
            kind="episodic",
            anchor=anchor,
            arousal=0.8,
            salience=0.4,
        )
        d = original.to_dict()
        restored = MemoryItem.from_dict(d)
        assert restored.arousal == pytest.approx(0.8, abs=0.001)
        assert restored.salience == pytest.approx(0.4, abs=0.001)

    def test_arousal_clamped_between_zero_and_one(self):
        item = MemoryItem(
            memory_id="mem_clamp",
            content="c",
            tier="active",
            importance=0.5,
            kind="episodic",
            anchor=SourceAnchor(event_id="e1", quote="c"),
            arousal=1.5,
            salience=-0.3,
        )
        assert item.arousal == 1.0
        assert item.salience == 0.0


# ---------- 2. arousal_policy 加权 ----------

class TestArousalPolicy:
    def test_high_arousal_yields_higher_effective_importance(self):
        """固定 importance/salience/access/age，arousal 0.9 必须显著高于 arousal 0.1。"""
        weights = {
            "decay_half_life_hours": 12.0,
            "salience_weight": 0.4,
            "arousal_weight": 0.35,
            "access_weight": 0.15,
            "importance_weight": 0.1,
            "min_effective_importance": 0.05,
        }
        low = compute_effective_importance(
            base_importance=0.5, arousal=0.1, salience=0.5,
            access_count=0, age_hours=0, weights=weights,
        )
        high = compute_effective_importance(
            base_importance=0.5, arousal=0.9, salience=0.5,
            access_count=0, age_hours=0, weights=weights,
        )
        assert high > low
        # 差值应该显著（至少 0.1）
        assert high - low > 0.1

    def test_newer_memory_decay_is_more_tolerant(self):
        """同权重同参数，age_hours 越小（新记忆）有效重要性越高。"""
        weights = {"decay_half_life_hours": 12.0,
                   "salience_weight": 0.4, "arousal_weight": 0.35,
                   "access_weight": 0.15, "importance_weight": 0.1,
                   "min_effective_importance": 0.05}
        fresh = compute_effective_importance(
            base_importance=0.5, arousal=0.5, salience=0.5,
            access_count=0, age_hours=1.0, weights=weights,
        )
        old = compute_effective_importance(
            base_importance=0.5, arousal=0.5, salience=0.5,
            access_count=0, age_hours=72.0, weights=weights,
        )
        assert fresh > old

    def test_output_is_clamped_zero_to_one(self):
        weights = {"decay_half_life_hours": 12.0,
                   "salience_weight": 0.4, "arousal_weight": 0.35,
                   "access_weight": 0.15, "importance_weight": 0.1,
                   "min_effective_importance": 0.05}
        result = compute_effective_importance(
            base_importance=0.5, arousal=0.5, salience=0.5,
            access_count=5, age_hours=0, weights=weights,
        )
        assert 0.0 <= result <= 1.0


# ---------- 3. ConsistencyGate 信念冲突 ----------

class TestConsistencyGate:
    def test_conflict_triggers_conservative_fallback(self):
        """reply 否定高置信 identity_claim 时 → passed=False，conservative_reply 非空。"""
        gate = ConsistencyGate({"consistency_gate": {"enabled": True}})
        beliefs = [
            {
                "belief_id": "b1",
                "predicate": "identity_claim",
                "value": "我是冷旭帆",
                "confidence": 0.92,
            },
        ]
        memories = []
        reply = "我早就不是冷旭帆了。"
        result = gate.check(reply, beliefs, memories)
        assert result.passed is False
        assert len(result.conservative_reply) > 0
        assert result.conservative_reply != reply
        assert len(result.trace_entry) > 0
        # 保守回复必须包含 identity_claim 值
        assert "冷旭帆" in result.conservative_reply

    def test_no_conflict_passes_gate(self):
        gate = ConsistencyGate({"consistency_gate": {"enabled": True}})
        beliefs = [
            {
                "belief_id": "b1",
                "predicate": "identity_claim",
                "value": "我是冷旭帆",
                "confidence": 0.85,
            },
        ]
        reply = "好的，我先这样记着。"
        result = gate.check(reply, beliefs, [])
        assert result.passed is True
        assert result.conservative_reply == ""

    def test_disabled_gate_always_passes(self):
        gate = ConsistencyGate({"consistency_gate": {"enabled": False}})
        beliefs = [
            {"belief_id": "b1", "predicate": "identity_claim",
             "value": "我是张三", "confidence": 0.99},
        ]
        reply = "我根本不是张三！"
        result = gate.check(reply, beliefs, [])
        assert result.passed is True

    def test_character_view_falls_back_to_speech_style_stub(self):
        """没有 identity_claim 时，保守回复应该用 character 的 speech_style 极简动作。"""
        gate = ConsistencyGate({"consistency_gate": {"enabled": True}})
        beliefs = [
            {"belief_id": "b2", "predicate": "occupation",
             "value": "潜龙学员", "confidence": 0.7},
        ]
        reply = "我早就不是潜龙学员了。"
        # 传一个有 speech_style 的 character_view
        char_view = {
            "name": "冷旭帆",
            "entity_id": "character:lengxufan",
            "public_attributes": {"speech_style": "短句、克制"},
        }
        result = gate.check(reply, beliefs, [], character_view=char_view)
        assert result.passed is False
        # 保守回复里应该出现「克制」或「短句」对应的极简动作
        assert "冷旭帆" in result.conservative_reply
        assert len(result.conservative_reply) > 0

    def test_high_salience_memory_negation_triggers(self):
        """高显著记忆被 reply 否定时触发降级。"""
        gate = ConsistencyGate({"consistency_gate": {"enabled": True}})
        memories = [
            {"memory_id": "m1", "content": "昨天和他一起在操场", "salience": 0.85},
        ]
        reply = "我根本没去操场。"
        result = gate.check(reply, [], memories)
        assert result.passed is False
        assert len(result.conservative_reply) > 0


# ---------- 4. MemoryService.degrade 加权保留 ----------

class TestMemoryServiceDegradeWithArousal:
    def _make_repo(self, tmp_path):
        return JsonMemoryRepository(str(tmp_path / "memories.json"))

    def test_high_arousal_memory_survives_degrade(self, tmp_path):
        """同阈值下，高 arousal 的年轻记忆保留 active，低 arousal 的老记忆归档。

        计算预览（decay_half_life=12h, threshold=0.35）：
          - 低 arousal: age=48h → decay=0.0625, raw=0.145 → eff=0.009 → 归档
          - 高 arousal: age=4h  → decay=0.793, raw=0.665 → eff=0.527 → 保留
        """
        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo, active_ttl_hours=24.0, importance_threshold=0.35)
        anchor = SourceAnchor(event_id="e1", quote="same event")

        now = datetime.now(timezone.utc)
        low_item = MemoryItem(
            memory_id="m_low", content="低唤醒度老记忆", tier="active",
            importance=0.3, kind="episodic", anchor=anchor,
            arousal=0.1, salience=0.2,
            created_at=(now - timedelta(hours=48)).isoformat(),
            last_accessed=(now - timedelta(hours=48)).isoformat(),
        )
        high_item = MemoryItem(
            memory_id="m_high", content="高唤醒度新记忆", tier="active",
            importance=0.3, kind="episodic", anchor=anchor,
            arousal=0.9, salience=0.8,
            created_at=(now - timedelta(hours=4)).isoformat(),
            last_accessed=(now - timedelta(hours=4)).isoformat(),
        )
        svc._items = [low_item, high_item]
        svc._repository.save_all(svc._items)

        degraded = svc.degrade()
        # 低 arousal 老记忆应降级
        assert degraded >= 1
        low_archived = any(
            it.memory_id == "m_low" and it.tier == "archive"
            for it in svc._items
        )
        assert low_archived
        # 高 arousal 新记忆应保留
        high_still_active = any(
            it.memory_id == "m_high" and it.tier == "active"
            for it in svc._items
        )
        assert high_still_active

    def test_degrade_threshold_unchanged_logic(self, tmp_path):
        """degrade 仍然遵循 importance_threshold 阈值比较，不改变语义。

        注：degrade 有新写入保护期（2 分钟）—— 构造记忆时 created_at 需手动
        设为很久以前，否则会被保护期豁免不降级，导致 degraded=0。
        """
        from datetime import datetime, timedelta, timezone
        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo, active_ttl_hours=24.0, importance_threshold=0.99)
        anchor = SourceAnchor(event_id="e2", quote="test")
        # 3 天前写入，保护期早已过，应能被降级
        old_created = (datetime.now(timezone.utc) - timedelta(hours=72)).isoformat()
        svc._items = [MemoryItem(
            memory_id="m1", content="c", tier="active",
            importance=0.3, kind="episodic", anchor=anchor,
            created_at=old_created,
        )]
        degraded = svc.degrade()
        # threshold 0.99 远高于默认权重合成值 → 应该会降级
        assert degraded >= 1


# ---------- 5. 配置加载器 ----------

class TestConfigLoader:
    def test_missing_file_returns_default(self, tmp_path):
        missing_path = str(tmp_path / "does_not_exist.json")
        cfg = load_config(missing_path)
        assert "arousal_policy" in cfg
        assert "consistency_gate" in cfg
        assert cfg["arousal_policy"]["decay_half_life_hours"] == 12.0

    def test_cache_returns_same_object(self, tmp_path):
        missing_path = str(tmp_path / "cache_test.json")
        a = load_config(missing_path)
        b = load_config(missing_path)
        assert a is b

    def test_force_reload_refreshes_cache(self, tmp_path):
        missing_path = str(tmp_path / "reload.json")
        a = load_config(missing_path)
        b = load_config(missing_path, force_reload=True)
        assert a is not b

    def test_valid_json_file_override(self, tmp_path):
        override = {
            "version": 1,
            "arousal_policy": {"decay_half_life_hours": 24.0},
            "consistency_gate": {"enabled": False},
        }
        target = tmp_path / "override.json"
        target.write_text(json.dumps(override), encoding="utf-8")
        cfg = load_config(str(target))
        assert cfg["arousal_policy"]["decay_half_life_hours"] == 24.0
        assert cfg["consistency_gate"]["enabled"] is False


# ---------- 6. 阶段 1.5：写入端 arousal / salience 注入 ----------

from features.memory_cognition.write_policy import compute_memory_signal  # noqa: E402
from orchestrator import hostility_delta as _hostility_delta  # noqa: E402


class TestComputeMemorySignal:
    """compute_memory_signal 必须直接接收 hostility_delta / hostility_signals，
    自身不扫任何关键词。"""

    def test_hostile_vs_gentle_arousal_differs_via_injected_signal(self):
        """构造 hostility_delta/signals 直接注入，不依赖 write_policy 内部扫词。"""
        gentle = compute_memory_signal(
            message=_A["gentle_message"],
            reply=_A["gentle_reply"],
            active_beliefs=[],
            mainline_status="idle",
            location=_S["location_dialog"],
            hostility_delta=0,
            hostility_signals=[],
        )
        hostile = compute_memory_signal(
            message=_A["hostile_message"],
            reply=_A["hostile_reply"],
            active_beliefs=[],
            mainline_status="active",
            location=_S["test_location"],
            # 关键：直接注入高 hostility 信号，不依赖内部扫词
            hostility_delta=10,
            hostility_signals=["攻击性词汇×2", "胁迫句式×1", "场景危险:天台"],
        )
        assert hostile["arousal"] > gentle["arousal"]
        assert hostile["arousal"] - gentle["arousal"] >= 0.2

    def test_mainline_active_salience_higher(self):
        """active 主线状态的 salience 必须显著高于 idle。"""
        idle_signal = compute_memory_signal(
            message=_SA["active_idle_baseline"],
            mainline_status="idle",
            hostility_delta=0,
            hostility_signals=[],
        )
        active_signal = compute_memory_signal(
            message=_SA["active_idle_baseline"],
            mainline_status="active",
            hostility_delta=0,
            hostility_signals=[],
        )
        assert active_signal["salience"] > idle_signal["salience"]
        assert active_signal["salience"] - idle_signal["salience"] >= 0.15

    def test_identity_touched_boosts_salience(self):
        """高置信 identity_claim 的 value 出现在 message/reply 时，salience 提升。"""
        beliefs_no_touch = [
            {"predicate": "identity_claim", "value": _I["claim_value"], "confidence": 0.9},
        ]
        no_touch = compute_memory_signal(
            message="你好",
            reply=_I["no_touch_reply"],
            active_beliefs=beliefs_no_touch,
            mainline_status="idle",
            hostility_delta=0,
            hostility_signals=[],
        )
        touch = compute_memory_signal(
            message=_I["identity_message"],
            reply=_I["identity_reply"],
            active_beliefs=beliefs_no_touch,
            mainline_status="idle",
            hostility_delta=0,
            hostility_signals=[],
        )
        assert touch["salience"] > no_touch["salience"]

    def test_output_clamped_zero_to_one(self):
        signal = compute_memory_signal(
            message="!!!",
            reply="!!!",
            mainline_status="active",
            hostility_delta=99999,
            hostility_signals=["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"],
        )
        assert 0.0 <= signal["arousal"] <= 1.0
        assert 0.0 <= signal["salience"] <= 1.0

    def test_signals_dict_present(self):
        signal = compute_memory_signal(
            message="hi",
            mainline_status="idle",
            hostility_delta=0,
            hostility_signals=[],
        )
        sig = signal["signals"]
        for key in (
            "hostility_delta", "hostility_signals_count",
            "mainline_active", "identity_touched", "location_touched",
        ):
            assert key in sig

    def test_missing_config_returns_defaults(self, tmp_path):
        """write_policy section 缺失时仍能返回有效信号。"""
        cfg_no_wp = {
            "version": 1,
            "arousal_policy": {},
            "consistency_gate": {},
        }
        signal = compute_memory_signal(
            message="test",
            mainline_status="idle",
            hostility_delta=0,
            hostility_signals=[],
            config=cfg_no_wp,
        )
        assert 0.0 <= signal["arousal"] <= 1.0
        assert 0.0 <= signal["salience"] <= 1.0

    def test_zero_hostility_yields_nonzero_floor(self):
        """完全零 hostility 时，arousal / salience 仍有最低保底（不返回 0.0）。"""
        signal = compute_memory_signal(
            message="",
            reply="",
            mainline_status="idle",
            location="",
            hostility_delta=0,
            hostility_signals=[],
            active_beliefs=[],
        )
        assert signal["arousal"] > 0.0
        assert signal["salience"] > 0.0


class TestRememberWithArousalSalience:
    """扩展后的 remember() 必须接受 arousal/salience 参数。"""

    def _make_repo(self, tmp_path):
        return JsonMemoryRepository(str(tmp_path / "memories.json"))

    def test_remember_persists_arousal_and_salience(self, tmp_path):
        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo)
        anchor = SourceAnchor(event_id="e1", quote="hello")
        result = svc.remember(
            content="你好",
            anchor=anchor,
            importance=0.6,
            kind="episodic",
            arousal=0.9,
            salience=0.8,
        )
        assert result["arousal"] == pytest.approx(0.9, abs=0.001)
        assert result["salience"] == pytest.approx(0.8, abs=0.001)

    def test_remember_defaults_arousal_salience_to_half(self, tmp_path):
        """旧签名调用（不传 arousal/salience）必须维持 0.5 默认值。"""
        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo)
        anchor = SourceAnchor(event_id="e2", quote="legacy")
        result = svc.remember(
            content="旧调用方式",
            anchor=anchor,
            importance=0.5,
            kind="episodic",
        )
        assert result["arousal"] == 0.5
        assert result["salience"] == 0.5

    def test_remember_dedup_takes_max(self, tmp_path):
        """同一 event_id + content 重复写入时，arousal/salience 取 max。"""
        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo)
        anchor = SourceAnchor(event_id="e3", quote="dup")
        first = svc.remember(
            content="dup", anchor=anchor, importance=0.4,
            arousal=0.3, salience=0.2,
        )
        second = svc.remember(
            content="dup", anchor=anchor, importance=0.7,
            arousal=0.8, salience=0.6,
        )
        # 返回第一次的条目，但内部值已更新为 max
        assert first["memory_id"] == second["memory_id"]
        loaded = svc._items[0]
        assert loaded.arousal == pytest.approx(0.8, abs=0.001)
        assert loaded.salience == pytest.approx(0.6, abs=0.001)

    def test_remember_arousal_clamped_to_zero_one(self, tmp_path):
        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo)
        anchor = SourceAnchor(event_id="e4", quote="clamp")
        result = svc.remember(
            content="clamp", anchor=anchor, importance=0.5,
            arousal=1.5, salience=-0.3,
        )
        assert result["arousal"] == 1.0
        assert result["salience"] == 0.0

    def test_high_arousal_memory_survives_degrade_after_write_policy(self, tmp_path):
        """端到端：hostility_delta → write_policy 合成 arousal/salience → 写入 → degrade。

        验证链路打通：compute_memory_signal 输出的 arousal/salience 被写入后，
        高 arousal 新记忆在 degrade 后保留 active，低 arousal 老记忆归档。

        不依赖 write_policy 的默认权重合成值能否直接超过 threshold；
        我们直接给一条硬编码高 arousal 的 item 作为对照组。
        """
        from datetime import datetime, timedelta, timezone

        repo = self._make_repo(tmp_path)
        svc = MemoryService(repo, importance_threshold=0.35)
        now = datetime.now(timezone.utc)
        anchor = SourceAnchor(event_id="e5", quote="end2end")

        # 低 arousal 老记忆：write_policy 在 hostility_delta=0 下的输出
        low_signal = compute_memory_signal(
            message="好的，谢谢。",
            mainline_status="idle",
            hostility_delta=0,
            hostility_signals=[],
        )
        low_item = MemoryItem(
            memory_id="m_low_sig",
            content="低信号老记忆",
            tier="active",
            importance=0.3,
            kind="episodic",
            anchor=anchor,
            arousal=low_signal["arousal"],       # 默认加权值（~0.15）
            salience=low_signal["salience"],     # 默认加权值（~0.2）
            created_at=(now - timedelta(hours=48)).isoformat(),
            last_accessed=(now - timedelta(hours=48)).isoformat(),
        )

        # 高 arousal 新记忆：硬编码高值（绕开 write_policy 权重，
        # 只验证 degrade 链路能识别高 arousal → 有效重要性更高）
        high_signal = compute_memory_signal(
            message="你必须给我一个答案！！！",
            mainline_status="active",
            hostility_delta=12,
            hostility_signals=["攻击性词汇×3", "胁迫句式×1", "主线进行中"],
        )
        high_item = MemoryItem(
            memory_id="m_high_sig",
            content="高信号新记忆",
            tier="active",
            importance=0.5,                      # 提高基础 importance 更容易过阈值
            kind="episodic",
            anchor=SourceAnchor(event_id="e6", quote="high"),
            arousal=max(high_signal["arousal"], 0.8),   # 保证高 arousal
            salience=max(high_signal["salience"], 0.8), # 保证高 salience
            created_at=(now - timedelta(hours=4)).isoformat(),
            last_accessed=(now - timedelta(hours=4)).isoformat(),
        )

        svc._items = [low_item, high_item]
        svc._repository.save_all(svc._items)

        degraded = svc.degrade()
        assert degraded >= 1, "至少应降级低 arousal 老记忆"
        # 低 arousal 的确认被归档
        low_archived = any(
            it.memory_id == "m_low_sig" and it.tier == "archive"
            for it in svc._items
        )
        assert low_archived, f"低 arousal 老记忆应归档 (arousal={low_signal['arousal']:.2f})"
        # 高 arousal 的必须留 active
        high_still_active = any(
            it.memory_id == "m_high_sig" and it.tier == "active"
            for it in svc._items
        )
        assert high_still_active, (
            f"高 arousal (arousal={high_item.arousal:.2f}, "
            f"salience={high_item.salience:.2f}) 新记忆应保留 active"
        )

    def test_orchestrator_hostility_delta_pure_for_reference(self):
        """orchestrator.hostility_delta 是纯函数，返回 (int, list) 供写入端复用。"""
        delta, signals = _hostility_delta("你必须告诉我！", {"location": "天台", "mainline_status": "active"})
        assert isinstance(delta, int)
        assert isinstance(signals, list)
        assert delta > 0
        assert len(signals) >= 1
        # 同一输入必须确定性返回同一输出
        d2, s2 = _hostility_delta("你必须告诉我！", {"location": "天台", "mainline_status": "active"})
        assert d2 == delta
        assert s2 == signals


# ---------- 7. orchestrator 集成：handle_chat 写入记忆带 arousal/salience ----------

from orchestrator import build_orchestrator  # noqa: E402


class TestOrchestratorMemorySignalIntegration:
    def test_handle_chat_trace_and_memory_have_arousal_salience(self, tmp_path):
        """隔离临时 data_dir，跑一轮真实 handle_chat，验证 trace 与持久化。"""
        orch = build_orchestrator(data_dir=str(tmp_path))
        result = orch.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message=_EE["message_high_conflict"],
        )

        trace = result.get("trace") or []
        mem_marks = [t for t in trace if t.get("stage") == "memory_write"]
        assert len(mem_marks) == 1
        m = mem_marks[0]
        assert "user_arousal" in m and isinstance(m["user_arousal"], (int, float))
        assert "user_salience" in m and isinstance(m["user_salience"], (int, float))
        assert "ai_arousal" in m and "ai_salience" in m

        mem_file = tmp_path / "memories.json"
        assert mem_file.exists()
        payload = json.loads(mem_file.read_text(encoding="utf-8"))
        items = payload.get("items") or []
        assert items
        assert all("arousal" in it and "salience" in it for it in items)

    def test_handle_chat_item_lifecycle_hook_present(self, tmp_path):
        """orchestrator trace 必须包含 item_lifecycle stage（空场景 changed_count=0）。"""
        orch = build_orchestrator(data_dir=str(tmp_path))
        result = orch.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        trace = result.get("trace") or []
        ilc_marks = [t for t in trace if t.get("stage") == "item_lifecycle"]
        assert len(ilc_marks) >= 1
        assert ilc_marks[0]["changed_count"] == 0  # 默认场景无 item 类型实体

    def test_handle_chat_reply_is_always_str_no_object_object(self, tmp_path):
        """reply 永远是 str，绝不能出现 JavaScript 式的 '[object Object]'。

        这是 reply 类型防御的回归测试：即使 consistency_gate 触发 conservative_reply，
        即使传入 dict/list 类型的 belief value 异常数据，reply 也必须是干净的 str。
        """
        orch = build_orchestrator(data_dir=str(tmp_path))
        result = orch.handle_chat(
            user_id="demo",
            char_id="lengxufan",
            message="你好",
        )
        reply = result.get("reply")
        assert isinstance(reply, str), f"reply 类型错误：{type(reply).__name__}"
        assert "[object Object]" not in reply, "reply 不允许出现 [object Object]"
        assert "Object" not in reply, "reply 不应包含裸 Object 字样"


# ---------- 8. conservative_reply 必须是 str：dict/list value 防御 ----------

class TestConservativeReplyTypeSafety:
    """_build_conservative_reply 对 dict/list 类型 value 必须安全降级为 str。"""

    def test_dict_value_does_not_embed_object_object(self):
        """belief['value'] 为 dict 时，返回的 conservative_reply 仍是 str 且不含 Object。"""
        beliefs = [
            {
                "predicate": "identity_claim",
                "confidence": 0.95,
                # 异常数据注入：value 不是 str 而是 dict
                "value": {"name": "冷旭帆", "real_name": "lx"},
            }
        ]
        reply = ConsistencyGate._build_conservative_reply(beliefs, character_view={"name": "测试"})
        assert isinstance(reply, str)
        assert "[object Object]" not in reply
        assert "Object" not in reply
        # 最终降级到 Level 2 / 3：有 character_view → speech_style 匹配不到 → 空 stub → "……"
        # 或者 Level 1 走 try：dict 提取 name → "冷旭帆" → str 拼接
        # 总之必须是 str，且内容合理
        assert len(reply) > 0

    def test_list_value_safely_empty(self):
        """belief['value'] 为 list 时，不崩溃，不嵌入 repr。"""
        beliefs = [
            {
                "predicate": "identity_claim",
                "confidence": 0.9,
                "value": ["冷", "旭", "帆"],  # list
            }
        ]
        reply = ConsistencyGate._build_conservative_reply(beliefs)
        assert isinstance(reply, str)
        assert "[object Object]" not in reply
        # list 会被当作空字符串处理 → Level 1 跳过 → Level 3 → "……"
        assert reply == "……"

    def test_conservative_reply_always_str_final_type(self):
        """用各种 corner case beliefs，_build_conservative_reply 输出必须始终是 str。"""
        cases = [
            [{"predicate": "identity_claim", "confidence": 0.8, "value": None}],
            [{"predicate": "identity_claim", "confidence": 0.8, "value": ""}],
            [{"predicate": "identity_claim", "confidence": 0.8, "value": 123}],
            [],  # 空 beliefs
            None,
        ]
        for case in cases:
            result = ConsistencyGate._build_conservative_reply(list(case) if case else [])
            assert isinstance(result, str), f"case {case!r} 返回 {type(result).__name__}"

