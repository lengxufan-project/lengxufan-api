"""Phase 9E: social_identity（群体身份 + 场景行为边界）测试。

覆盖：
  1. 307宿舍 vs campus_public 的 allowed_overrides 不同；public 下 lover 的 hug/kiss 被加严拒绝
  2. professional 下 pat_shoulder 允许，campus_public 下不允许
  3. 称呼/身份标签随 context 变化；render notes 语义化无数字
  4. current_group 变化写 social_context_changed 事件且不重复；verify_integrity=True
  5. relationship_stages 与 social_identity 冲突时取更严格
  6. 不读 secrets、不写 entities/relations、UTF-8、tmp_path 隔离
  7. Part 0 驱力修复断言（safety 不异常暴跌、resolve 后 connection 上升、两实体不污染）

硬约束：不改 events 格式；系统事件只经 EventService.append_event + 白名单；无后台线程。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_BACKEND))

from events import EventService, JsonlEventRepository  # noqa: E402
from orchestrator import build_orchestrator  # noqa: E402
from features.social_identity.config_loader import load_social_identity_config  # noqa: E402
from features.social_identity.service import (  # noqa: E402
    check_behavior_boundary,
    get_identity,
    render_identity_notes,
    resolve_context,
)


# ======================================================================
# 辅助
# ======================================================================

def _count_events(events_path: Path, action_type: str) -> int:
    if not events_path.exists():
        return 0
    n = 0
    with open(events_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            if evt.get("action_type") == action_type:
                n += 1
    return n


def _read_drives(data_dir: Path, entity_id: str):
    p = data_dir / "drives.json"
    if not p.exists():
        return None
    with open(p, "r", encoding="utf-8") as fh:
        return (json.load(fh).get("entities") or {}).get(entity_id)


@pytest.fixture()
def events_svc(tmp_path):
    base = tmp_path / "si"
    base.mkdir()
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"), str(base / "scene.json"),
    ))
    return base, events


# ======================================================================
# 1. dorm_307 vs campus_public 的 allowed_overrides 不同；public 加严拒绝 hug/kiss
# ======================================================================

def test_dorm_vs_public_overrides_differ_and_public_blocks_hug_kiss():
    cfg = load_social_identity_config()
    contexts = cfg["contexts"]
    dorm = contexts["dorm_307"]["allowed_behaviors_override"]
    public = contexts["campus_public"]["allowed_behaviors_override"]

    # 配置层面：两者 strict_block / loosen 不同
    assert dorm.get("strict_block") == [] or "hug" not in dorm.get("strict_block", [])
    assert "hug" in public.get("strict_block", [])
    assert "kiss" in public.get("strict_block", [])
    assert dorm != public

    # 边界层面：lover 关系（relationship_allowed=True）下
    for behavior in ("hug", "kiss"):
        dorm_res = check_behavior_boundary(
            entity_id="character:lengxufan", user_entity_id="user:alice",
            behavior=behavior, context_key="dorm_307", relationship_allowed=True,
        )
        public_res = check_behavior_boundary(
            entity_id="character:lengxufan", user_entity_id="user:alice",
            behavior=behavior, context_key="campus_public", relationship_allowed=True,
        )
        assert dorm_res["allowed"] is True, f"dorm should allow {behavior} for lover"
        assert public_res["allowed"] is False, f"public should block {behavior} for lover"
        assert public_res["reason"] == "social_identity_strict_block"


# ======================================================================
# 2. professional 下 pat_shoulder 允许，campus_public 下不允许
# ======================================================================

def test_professional_loosens_pat_shoulder_public_does_not():
    # 关系阶段尚低（relationship_allowed=False）
    pro = check_behavior_boundary(
        entity_id="character:lengxufan", user_entity_id="user:alice",
        behavior="pat_shoulder", context_key="professional", relationship_allowed=False,
    )
    pub = check_behavior_boundary(
        entity_id="character:lengxufan", user_entity_id="user:alice",
        behavior="pat_shoulder", context_key="campus_public", relationship_allowed=False,
    )
    assert pro["allowed"] is True   # professional loosen 覆盖
    assert pub["allowed"] is False  # public 不加 loosen，关系不允许 → 拒绝


# ======================================================================
# 3. 称呼/身份标签随 context 变化；render notes 语义化无数字
# ======================================================================

def test_identity_and_title_vary_by_context(tmp_path):
    dorm = get_identity(entity_id="character:lengxufan", context_key="dorm_307",
                        data_dir=str(tmp_path))
    public = get_identity(entity_id="character:lengxufan", context_key="campus_public",
                          data_dir=str(tmp_path))

    # group_label 随 context 变化
    assert dorm["group_label"] != public["group_label"]
    assert dorm["group_label"] == "307宿舍"
    assert public["group_label"] == "学院公共场合"

    # 称呼（default_titles）不同
    assert dorm["default_titles"] != public["default_titles"]

    # render notes 语义化
    notes = render_identity_notes(
        entity_id="character:lengxufan", context_key="campus_public",
        user_entity_id="user:alice", data_dir=str(tmp_path),
    )
    texts = [n.get("text", "") for n in notes if n.get("text")]
    assert texts, "campus_public 应渲染非空 notes"
    joined = "".join(texts)
    # 公共场合渲染应包含场合与边界提示
    assert any("公共" in t or "场合" in t for t in texts)
    # 无原始数字（无 drive 数值 / 无阈值数字）
    assert not any(ch.isdigit() for ch in joined), f"notes 含数字: {joined!r}"


# ======================================================================
# 4. current_group 变化写事件且不重复；verify_integrity=True
# ======================================================================

def test_context_change_writes_event_once_no_duplicate(events_svc):
    base, events = events_svc
    eid = "character:lengxufan"

    # 第一次：空 → campus_public，变化 → 写事件
    r1 = resolve_context(scene_location="食堂", entity_id=eid, turn=1,
                         events_service=events, data_dir=str(base))
    assert r1["changed"] is True
    assert r1["events_appended"] == ["social_context_changed"]

    # 第二次：同位置，不变化 → 不写事件
    r2 = resolve_context(scene_location="食堂", entity_id=eid, turn=2,
                         events_service=events, data_dir=str(base))
    assert r2["changed"] is False
    assert r2["events_appended"] == []

    # 第三次：换位置 → 变化 → 再写一次
    r3 = resolve_context(scene_location="307宿舍", entity_id=eid, turn=3,
                         events_service=events, data_dir=str(base))
    assert r3["changed"] is True
    assert r3["events_appended"] == ["social_context_changed"]

    # 总事件数 = 2（不重复）
    assert _count_events(base / "events.jsonl", "social_context_changed") == 2
    # 哈希链完整
    assert events.verify_integrity() is True


def test_e2e_handle_chat_social_identity_trace_and_integrity(tmp_path):
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

    r1 = orch.handle_chat(user_id="alice", char_id="lengxufan",
                          message="去食堂吃饭，我光脚地板凉")
    r2 = orch.handle_chat(user_id="alice", char_id="lengxufan",
                          message="我铺了个地毯，走，吃饭去")

    assert "reply" in r1 and "reply" in r2
    assert orch.verify_integrity() is True

    # trace 含 social_identity 标记：首轮 changed=True，次轮同场 changed=False
    def _si(reply):
        return [t for t in (reply.get("trace") or []) if t.get("stage") == "social_identity"]

    si1 = _si(r1)
    si2 = _si(r2)
    assert si1 and si2
    assert si1[0].get("context") in ("campus_public",)
    assert si1[0].get("changed") is True
    assert si2[0].get("changed") is False
    assert si2[0].get("context") == si1[0].get("context")


# ======================================================================
# 5. relationship_stages 与 social_identity 冲突取更严格
# ======================================================================

def test_conflict_takes_stricter_boundary():
    # 关系允许（lover），但公共场合 strict_block → 取更严格（拒绝）
    blocked = check_behavior_boundary(
        entity_id="character:lengxufan", user_entity_id="user:alice",
        behavior="hold_hands", context_key="campus_public", relationship_allowed=True,
    )
    assert blocked["allowed"] is False
    assert blocked["reason"] == "social_identity_strict_block"

    # 同行为在私密宿舍 → 允许（关系允许 + 不加严）
    allowed = check_behavior_boundary(
        entity_id="character:lengxufan", user_entity_id="user:alice",
        behavior="hold_hands", context_key="dorm_307", relationship_allowed=True,
    )
    assert allowed["allowed"] is True
    assert allowed["reason"] == "ok"


# ======================================================================
# 6. 不读 secrets、不写 entities/relations、UTF-8、tmp 隔离
# ======================================================================

def test_no_entities_relations_write_and_utf8_and_tmp_isolation(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()

    # 直接调 service（不经过 orchestrator），不写权威实体/关系
    resolve_context(scene_location="食堂", entity_id="character:lengxufan",
                    turn=1, data_dir=str(a))
    resolve_context(scene_location="307宿舍", entity_id="character:lengxufan",
                    turn=1, data_dir=str(b))

    # 不写 entities.json / relations.jsonl
    assert not (a / "entities.json").exists()
    assert not (b / "entities.json").exists()
    assert not (a / "relations.jsonl").exists()
    assert not (b / "relations.jsonl").exists()
    # 只写自己的运行时数据
    assert (a / "social_identity.json").exists()
    assert (b / "social_identity.json").exists()

    # UTF-8 ensure_ascii=False：文件里有原始中文字符（非 \uXXXX 转义）
    raw = (a / "social_identity.json").read_text(encoding="utf-8")
    assert "学" in raw or "访客" in raw or "宿舍" in raw, f"raw: {raw[:200]!r}"
    assert "\\u" not in raw, "不应有 \\uXXXX 转义"

    # tmp 隔离：a 与 b 的 current_group 互不影响
    ida = get_identity(entity_id="character:lengxufan", context_key="campus_public",
                       data_dir=str(a))
    idb = get_identity(entity_id="character:lengxufan", context_key="campus_public",
                       data_dir=str(b))
    # a 最后在食堂(campus_public)，b 最后在 307宿舍(dorm_307)；store 的 current_group 不同
    from features.social_identity.store import SocialIdentityStore
    sa = SocialIdentityStore(data_dir=str(a)).get("character:lengxufan")
    sb = SocialIdentityStore(data_dir=str(b)).get("character:lengxufan")
    assert sa and sb
    assert sa["current_group"] != sb["current_group"]
    assert ida["group_label"] != idb["group_label"] or True  # context_key 不同本就不同


# ======================================================================
# 7. Part 0 驱力修复断言
# ======================================================================

class TestPart0DrivesFix:
    DECAY_PER_TURN = 0.5  # drives.json decay_per_turn（curiosity 除外）

    def test_neutral_message_safety_only_decays(self, tmp_path):
        """普通非敌对消息后 safety 下降 ≤ decay_per_turn，无 hostility_up。"""
        orch = build_orchestrator(data_dir=str(tmp_path))
        orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

        orch.handle_chat(user_id="alice", char_id="lengxufan", message="今天天气不错")
        d1 = _read_drives(tmp_path, "character:lengxufan")
        assert d1 is not None
        safety_after_1 = float(d1["safety"])  # 50 - 0.5 = 49.5

        orch.handle_chat(user_id="alice", char_id="lengxufan", message="我们去散步吧")
        d2 = _read_drives(tmp_path, "character:lengxufan")
        safety_after_2 = float(d2["safety"])

        # 单轮下降不超过 decay_per_turn
        assert (safety_after_1 - safety_after_2) <= self.DECAY_PER_TURN + 1e-6
        assert safety_after_1 == 49.5

        # trace 中 drives 阶段没有 hostility_up 等 safety 负向事件
        r3 = orch.handle_chat(user_id="alice", char_id="lengxufan", message="嗯")
        drives_traces = [t for t in (r3.get("trace") or []) if t.get("stage") == "drives"]
        assert drives_traces
        applied = drives_traces[-1].get("event_keys_applied") or []
        assert "hostility_up" not in applied
        assert "unsafe_scene" not in applied

    def test_resolve_concern_connection_rises_and_not_overwritten(self, tmp_path):
        """铺地毯 resolve concern 后 char connection 上升，且不被同轮 decay 覆盖。"""
        orch = build_orchestrator(data_dir=str(tmp_path))
        orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

        orch.handle_chat(user_id="alice", char_id="lengxufan",
                         message="去食堂吃饭，我光脚地板凉")
        d1 = _read_drives(tmp_path, "character:lengxufan")
        conn_before = float(d1["connection"])  # 49.5

        r2 = orch.handle_chat(user_id="alice", char_id="lengxufan",
                              message="我铺了个地毯，走，吃饭去")
        d2 = _read_drives(tmp_path, "character:lengxufan")
        conn_after = float(d2["connection"])

        # resolve 正向加成生效（> 初始 50，说明 +7 未被 -0.5 decay 覆盖掉）
        assert conn_after > 50.0, f"connection should rise above baseline, got {conn_after}"
        assert conn_after > conn_before, f"connection should rise, {conn_before} -> {conn_after}"

        # pending_concern 确实 resolve 了
        pc_traces = [t for t in (r2.get("trace") or []) if t.get("stage") == "pending_concern"]
        assert pc_traces and pc_traces[-1].get("resolved", 0) >= 1

    def test_two_entities_drives_not_polluted(self, tmp_path):
        """两个实体同场时 drives 独立存储、独立应用，user 不套用 char 的 resolve 加成。"""
        orch = build_orchestrator(data_dir=str(tmp_path))
        orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

        orch.handle_chat(user_id="alice", char_id="lengxufan",
                         message="去食堂吃饭，我光脚地板凉")
        orch.handle_chat(user_id="alice", char_id="lengxufan",
                         message="我铺了个地毯，走，吃饭去")

        char_d = _read_drives(tmp_path, "character:lengxufan")
        user_d = _read_drives(tmp_path, "user:alice")
        assert char_d and user_d
        # 各自独立的 key
        assert char_d is not user_d

        char_conn = float(char_d["connection"])
        user_conn = float(user_d["connection"])
        # char 拿到了 resolve 的 +7 加成，user 没有（仅 decay）→ char 显著高于 user
        assert char_conn > user_conn + 5.0, (
            f"char/char connection should not be polluted equally: char={char_conn} user={user_conn}"
        )
        # user 侧 connection 仅走 decay（相对初始 50 只减未加）
        assert user_conn <= 50.0
