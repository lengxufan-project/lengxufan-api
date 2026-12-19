# -*- coding: utf-8 -*-
"""Phase 10D — char_interaction：char-char 对话的关系演化 + drives 满足。

覆盖：
1. friendly 信号命中 → intimacy/trust 微调 + connection 满足
2. sharing 信号 → 微调
3. helping stage 门槛（stranger 不计；acquaintance 计）
4. conflict 信号 → intimacy 下降，其它信号不叠加
5. 单轮 delta 受 max_delta_per_turn clamp；hysteresis 不一轮跳级
6. 多轮累计推进（3 轮仍 stranger 但 intimacy 累积；继续多轮进 acquaintance）
7. 无显著信号（“嗯/哦”）→ 不推进
8. char-char pair 与 char-user pair 独立
9. user-char 分支不触发 char_interaction
10. 硬约束：不读 secrets/identity_core、不写权威 entities/relations、UTF-8、tmp_path 隔离
11. verify_integrity=True；现有 624 全绿
"""
import json
import os
import re
import sys
from pathlib import Path

import pytest

# 引导：仓库根（paths.py）+ backend 加入 sys.path，确保可独立运行（与既有测试一致）。
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "backend"))

from events import EventService, JsonlEventRepository  # noqa: E402
from features.char_interaction.scorer import score_interaction  # noqa: E402
from features.char_interaction.service import apply_interaction  # noqa: E402
from features.drives.service import get_drives  # noqa: E402
from features.relationship_stages.service import get_stage  # noqa: E402
from features.relationship_stages.store import RelationshipStageStore  # noqa: E402
from orchestrator import build_orchestrator  # noqa: E402


def _build_orch(tmp_path):
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")
    orch.seed_defaults()
    return orch


def _stack(tmp_path):
    """轻量栈：data_dir + events_service，用于直接调 apply_interaction。"""
    base = tmp_path / "ci"
    base.mkdir()
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"), str(base / "scene.json"),
    ))
    return str(base), events


# 1. friendly ---------------------------------------------------------------
def test_friendly_signal_and_advance(tmp_path):
    data_dir, events = _stack(tmp_path)
    sc = score_interaction("景云，最近怎么样", "挺好的，你呢", "stranger")
    assert "friendly" in sc["signals_hit"]
    assert sc["conflict"] is False
    assert sc["intimacy_delta"] == 1
    assert abs(sc["trust_delta"] - 0.5) < 1e-9
    assert sc["score"] >= 0.5

    res = apply_interaction(
        "character:lengxufan", "character:huangjingyun",
        "景云，最近怎么样", "挺好的，你呢",
        data_dir=data_dir, events_service=events, turn=1,
    )
    assert res["applied"] is True
    snap = get_stage("character:huangjingyun", "character:lengxufan", data_dir=data_dir)
    assert snap["stage"] == "stranger"
    assert snap["intimacy"] == 1
    # drives connection 双向满足
    assert get_drives("character:lengxufan", data_dir=data_dir)["connection"] > 50
    assert get_drives("character:huangjingyun", data_dir=data_dir)["connection"] > 50


# 2. sharing ----------------------------------------------------------------
def test_sharing_signal(tmp_path):
    sc = score_interaction("听说叶清辞最近在学日语", "哦是吗", "stranger")
    assert "sharing" in sc["signals_hit"]
    assert sc["intimacy_delta"] == 2
    assert abs(sc["trust_delta"] - 1.0) < 1e-9
    assert abs(sc["connection_satisfaction"] - 4.0) < 1e-9


# 3. helping stage 门槛 -----------------------------------------------------
def test_helping_stage_gate(tmp_path):
    # stranger：helping 要求 acquaintance，不计 → 无命中 → score 0
    sc_low = score_interaction("一起去吃饭吧", "好啊", "stranger")
    assert "helping" not in sc_low["signals_hit"]
    assert sc_low["score"] == 0.0

    # acquaintance：helping 计入
    sc_ok = score_interaction("一起去吃饭吧", "好啊", "acquaintance")
    assert "helping" in sc_ok["signals_hit"]
    assert sc_ok["intimacy_delta"] == 2

    data_dir, events = _stack(tmp_path)
    # stranger 实际调用 → 不推进
    res = apply_interaction(
        "character:lengxufan", "character:huangjingyun",
        "一起去吃饭吧", "好啊",
        data_dir=data_dir, events_service=events, turn=1,
    )
    assert res["applied"] is False  # below_threshold


# 4. conflict ---------------------------------------------------------------
def test_conflict_signal_no_stack(tmp_path):
    # 即使同时含 friendly 词，conflict 命中即短路，其它不叠加
    sc = score_interaction("你好，别烦我", "嗯", "stranger")
    assert sc["signals_hit"] == ["conflict"]
    assert sc["conflict"] is True
    assert sc["intimacy_delta"] == -2
    assert abs(sc["trust_delta"] + 1.0) < 1e-9
    assert abs(sc["connection_satisfaction"] + 2.0) < 1e-9

    data_dir, events = _stack(tmp_path)
    res = apply_interaction(
        "character:lengxufan", "character:huangjingyun",
        "别烦我", "嗯",
        data_dir=data_dir, events_service=events, turn=1,
    )
    assert res["applied"] is True
    snap = get_stage("character:huangjingyun", "character:lengxufan", data_dir=data_dir)
    assert snap["intimacy"] == 0  # clamp 到 0，不为负
    assert get_drives("character:huangjingyun", data_dir=data_dir)["connection"] < 50


# 5. clamp + hysteresis -----------------------------------------------------
def test_clamp_and_hysteresis_no_single_turn_jump(tmp_path):
    data_dir, events = _stack(tmp_path)
    store = RelationshipStageStore(data_dir=data_dir)
    pid = store._pair_id("character:huangjingyun", "character:lengxufan")
    store.upsert_pair({
        "pair_id": pid,
        "char_entity_id": "character:huangjingyun",
        "user_entity_id": "character:lengxufan",
        "stage": "close_friend", "intimacy": 30, "trust": 30, "history": [],
    })
    # 命中 friendly(+1) + sharing(+2) + helping(+2) = 5 → clamp 到 max_delta_per_turn=3
    msg = "听说你最近在学日语，一起去吃饭吧，最近怎么样"
    res = apply_interaction(
        "character:lengxufan", "character:huangjingyun",
        msg, "好啊",
        data_dir=data_dir, events_service=events, turn=1,
    )
    assert res["applied"] is True
    assert res["intimacy_delta_applied"] == 3  # clamp
    snap = get_stage("character:huangjingyun", "character:lengxufan", data_dir=data_dir)
    assert snap["intimacy"] == 33  # 30 + 3，不是 30 + 5
    assert snap["stage"] == "close_friend"  # hysteresis：不一轮跳级


# 6. 多轮累计推进 -----------------------------------------------------------
def test_multi_round_accumulation_to_acquaintance(tmp_path):
    data_dir, events = _stack(tmp_path)
    for i in range(3):
        apply_interaction(
            "character:lengxufan", "character:huangjingyun",
            "景云，最近怎么样", "挺好的",
            data_dir=data_dir, events_service=events, turn=i + 1,
        )
    snap = get_stage("character:huangjingyun", "character:lengxufan", data_dir=data_dir)
    assert snap["stage"] == "stranger"
    assert snap["intimacy"] == 3  # 累积但未跨级（hysteresis 需 >= 9）

    for i in range(6):  # 累计到 9 轮
        apply_interaction(
            "character:lengxufan", "character:huangjingyun",
            "最近怎么样", "挺好的",
            data_dir=data_dir, events_service=events, turn=4 + i,
        )
    snap = get_stage("character:huangjingyun", "character:lengxufan", data_dir=data_dir)
    assert snap["stage"] == "acquaintance"
    assert snap["intimacy"] == 9


# 7. 无显著信号不推进 -------------------------------------------------------
def test_no_signal_no_advance(tmp_path):
    data_dir, events = _stack(tmp_path)
    sc = score_interaction("嗯", "哦", "stranger")
    assert sc["signals_hit"] == []
    assert sc["score"] == 0.0

    res = apply_interaction(
        "character:lengxufan", "character:huangjingyun",
        "嗯", "哦",
        data_dir=data_dir, events_service=events, turn=1,
    )
    assert res["applied"] is False
    assert res.get("reason") == "below_threshold"
    # pair 不应被创建（无交互 → 无副作用）
    assert not os.path.isfile(os.path.join(data_dir, "relationship_stages.json"))


# 8. char-char pair 与 char-user pair 独立 ----------------------------------
def test_char_char_pair_independent_of_user_pair(tmp_path):
    data_dir, events = _stack(tmp_path)
    store = RelationshipStageStore(data_dir=data_dir)
    # 先种一条 char-user pair（lengxufan ↔ user:alice），intimacy=50
    pid_u = store._pair_id("character:lengxufan", "user:alice")
    store.upsert_pair({
        "pair_id": pid_u,
        "char_entity_id": "character:lengxufan",
        "user_entity_id": "user:alice",
        "stage": "close_friend", "intimacy": 50, "trust": 40, "history": [],
    })
    # char-char 对话推进 lengxufan ↔ huangjingyun
    apply_interaction(
        "character:lengxufan", "character:huangjingyun",
        "听说叶清辞最近在学日语", "哦是吗",
        data_dir=data_dir, events_service=events, turn=1,
    )
    # char-user pair 不应受影响
    user_snap = get_stage("character:lengxufan", "user:alice", data_dir=data_dir)
    assert user_snap["intimacy"] == 50
    assert user_snap["stage"] == "close_friend"
    # char-char pair 独立推进
    cc_snap = get_stage("character:huangjingyun", "character:lengxufan", data_dir=data_dir)
    assert cc_snap["intimacy"] == 2
    assert cc_snap["pair_id"] != user_snap["pair_id"]


# 9. user-char 分支不触发 char_interaction ---------------------------------
def test_user_chat_does_not_trigger_char_interaction(tmp_path):
    orch = _build_orch(tmp_path)
    r = orch.handle_chat(
        user_id="alice", char_id="huangjingyun",
        message="你好，最近怎么样", location="图书馆",
        reply_engine=lambda pc: "你好。",
    )
    stages = [t.get("stage") for t in r.get("trace", [])]
    assert "char_interaction" not in stages, "user-char 分支不应执行 char_interaction"


# 10. 硬约束 ----------------------------------------------------------------
def test_hard_constraints(tmp_path):
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    scanned = [
        os.path.join(backend_dir, "features", "char_interaction", "__init__.py"),
        os.path.join(backend_dir, "features", "char_interaction", "config_loader.py"),
        os.path.join(backend_dir, "features", "char_interaction", "scorer.py"),
        os.path.join(backend_dir, "features", "char_interaction", "service.py"),
        os.path.join(backend_dir, "runtime", "chat_pipeline.py"),
    ]
    forbidden_re = re.compile(r"^(?:from|import)\s+(?:secrets|.*identity_core)\b", flags=re.MULTILINE)
    for path in scanned:
        with open(path, encoding="utf-8") as fh:
            assert not forbidden_re.search(fh.read()), f"{path} 不应 import secrets / identity_core"

    orch = _build_orch(tmp_path)
    d = str(tmp_path)
    ent_path = os.path.join(d, "entities.json")
    rel_path = os.path.join(d, "relations.jsonl")

    def _entity_ids():
        data = json.load(open(ent_path, encoding="utf-8"))
        ents = data.get("entities", data) if isinstance(data, dict) else data
        return {e.get("entity_id") for e in ents}

    ids_before = _entity_ids()
    rel_before = open(rel_path, "rb").read() if os.path.isfile(rel_path) else None

    orch.handle_char_chat(
        speaker_char_id="lengxufan", target_char_id="huangjingyun",
        message="听说叶清辞最近在学日语，挺厉害的。", location="图书馆",
        reply_engine=lambda pc: "是吗？那她挺努力的。",
    )
    assert _entity_ids() == ids_before, "char_interaction 不应新增/删除权威实体"
    rel_after = open(rel_path, "rb").read() if os.path.isfile(rel_path) else None
    assert rel_before == rel_after, "char_interaction 不应写权威 relations.jsonl"

    # relationship_stages.json 是 UTF-8 ensure_ascii=False
    rs_path = os.path.join(d, "relationship_stages.json")
    if os.path.isfile(rs_path):
        raw = open(rs_path, encoding="utf-8").read()
        assert "\\u" not in raw, "relationship_stages.json 应为 ensure_ascii=False"
    assert orch.verify_integrity() is True


# 11. integrity 兜底 --------------------------------------------------------
def test_integrity_after_multi_round_char_chat(tmp_path):
    orch = _build_orch(tmp_path)
    for msg in ["最近怎么样", "听说叶清辞在学日语", "一起去吃饭吧", "别烦我"]:
        orch.handle_char_chat(
            speaker_char_id="lengxufan", target_char_id="huangjingyun",
            message=msg, location="图书馆",
            reply_engine=lambda pc: "知道了。",
        )
    assert orch.verify_integrity() is True
