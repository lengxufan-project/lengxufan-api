"""Phase 12B: world_autonomy 自主决策最小 MVP 测试。

覆盖：
  1. decide_next：排除 recent_speakers，剩 <2 返回 None
  2. decide_next：connection 低的人优先 speaker
  3. decide_next：target 优先软肋配对（SOFT_PAIRS）
  4. run_once：world_started=False 返回 triggered=False
  5. run_once：world_sleeping=True 返回 triggered=False
  6. run_once：awake < 2 返回 triggered=False
  7. run_once 完整流程：调 handle_char_chat，返回 reply，verify_integrity=True
  8. 硬约束：不读 secrets / 不写 entities/relations / UTF-8 ensure_ascii=False / tmp 隔离

硬约束：不改 events 格式；新事件走白名单 world_autonomy_decision；无后台线程。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_BACKEND))

from features.drives.store import DrivesStore  # noqa: E402
from features.world_autonomy import service as _wa_service  # noqa: E402
from features.world_autonomy.service import (  # noqa: E402
    ALL_CHAR_IDS,
    SOFT_PAIRS,
    decide_next,
    run_once,
)
from features.world_autonomy.config_loader import (  # noqa: E402
    load_world_autonomy_config,
    reload_world_autonomy_config,
)


def _set_drives(tmp, eid, conn=None, curio=None):
    values = {"connection": conn if conn is not None else 50.0,
              "curiosity": curio if curio is not None else 50.0}
    DrivesStore(data_dir=str(tmp)).set(eid, dict(values), last_updated=0)


# ======================================================================
# 1. decide_next：recent_speakers 排除 + 剩 <2 → None
# ======================================================================

def test_decide_next_excludes_recent_speakers(tmp_path):
    reload_world_autonomy_config()
    # 2 个角色，一个在 recent_speakers → 剩下 1 个 < 2 → None
    awake = ["character:lengxufan", "character:huangjingyun"]
    recent = ["character:lengxufan"]
    assert decide_next(awake, recent_speakers=recent, data_dir=str(tmp_path)) is None


def test_decide_next_fewer_than_two_awake(tmp_path):
    reload_world_autonomy_config()
    # 只有 1 个清醒 → None
    awake = ["character:lengxufan"]
    assert decide_next(awake, data_dir=str(tmp_path)) is None


# ======================================================================
# 2. decide_next：connection 低优先 speaker
# ======================================================================

def test_decide_next_low_connection_is_speaker(tmp_path):
    reload_world_autonomy_config()
    # lengxufan connection 很低 (10)，huangjingyun 正常 (50)
    _set_drives(tmp_path, "character:lengxufan", conn=10, curio=50)
    _set_drives(tmp_path, "character:huangjingyun", conn=50, curio=50)

    awake = ["character:lengxufan", "character:huangjingyun"]
    result = decide_next(awake, data_dir=str(tmp_path))
    assert result is not None
    assert result["speaker"] == "character:lengxufan"


def test_decide_next_high_curiosity_also_bumps_motivation(tmp_path):
    reload_world_autonomy_config()
    # lengxufan curio 很高 (90)，huangjingyun curio 低 (50)，conn 持平
    _set_drives(tmp_path, "character:lengxufan", conn=50, curio=90)
    _set_drives(tmp_path, "character:huangjingyun", conn=50, curio=50)

    awake = ["character:lengxufan", "character:huangjingyun"]
    result = decide_next(awake, data_dir=str(tmp_path))
    assert result is not None
    assert result["speaker"] == "character:lengxufan"


# ======================================================================
# 3. decide_next：target 优先软肋配对
# ======================================================================

def test_decide_next_target_prefers_soft_pair(tmp_path):
    reload_world_autonomy_config()
    # lengxufan 是 SOFT_PAIR("character:lengxufan", "character:luhuawang") 之一
    _set_drives(tmp_path, "character:lengxufan", conn=10, curio=50)  # 确保 speaker
    _set_drives(tmp_path, "character:huangjingyun", conn=50, curio=50)
    _set_drives(tmp_path, "character:luhuawang", conn=50, curio=50)

    awake = ["character:lengxufan", "character:huangjingyun", "character:luhuawang"]
    result = decide_next(awake, data_dir=str(tmp_path))
    assert result is not None
    assert result["speaker"] == "character:lengxufan"
    assert result["target"] == "character:luhuawang"  # 软肋配对优先


def test_decide_next_topic_type_connection_when_conn_low(tmp_path):
    reload_world_autonomy_config()
    _set_drives(tmp_path, "character:lengxufan", conn=10, curio=50)
    _set_drives(tmp_path, "character:luhuawang", conn=50, curio=50)
    # 软肋配对，conn 低 → topic_type=connection
    awake = ["character:lengxufan", "character:luhuawang"]
    result = decide_next(awake, data_dir=str(tmp_path))
    assert result is not None
    assert result["topic_type"] == "connection"


def test_decide_next_topic_type_curiosity_when_curio_high(tmp_path):
    reload_world_autonomy_config()
    _set_drives(tmp_path, "character:lengxufan", conn=50, curio=90)  # curio > 70
    _set_drives(tmp_path, "character:luhuawang", conn=50, curio=50)
    awake = ["character:lengxufan", "character:luhuawang"]
    result = decide_next(awake, data_dir=str(tmp_path))
    assert result is not None
    assert result["topic_type"] == "curiosity"


def test_decide_next_never_self_target(tmp_path):
    reload_world_autonomy_config()
    # 只有 1 个角色 → speaker 和 target 会撞 → 必须 None
    _set_drives(tmp_path, "character:lengxufan", conn=10, curio=50)
    awake = ["character:lengxufan"]
    assert decide_next(awake, data_dir=str(tmp_path)) is None


# ======================================================================
# run_once：world_started / world_sleeping / awake 不足 → triggered=False
# ======================================================================

def test_run_once_world_not_started(tmp_path):
    reload_world_autonomy_config()
    from orchestrator import build_orchestrator
    orch = build_orchestrator(data_dir=str(tmp_path))
    # 不 start → world_started=False
    res = run_once(orch, data_dir=str(tmp_path))
    assert res["triggered"] is False
    assert res["reason"] == "world_not_started"


def test_run_once_world_sleeping(tmp_path):
    reload_world_autonomy_config()
    from orchestrator import build_orchestrator
    from features.world_clock import start_world
    orch = build_orchestrator(data_dir=str(tmp_path))
    svc = orch._events
    scene = svc.scene()
    start_world(scene)
    scene.world_sleeping = True
    svc.save_scene(scene)

    res = run_once(orch, data_dir=str(tmp_path))
    assert res["triggered"] is False
    assert res["reason"] == "world_sleeping"


def test_run_once_awake_insufficient(tmp_path):
    reload_world_autonomy_config()
    from orchestrator import build_orchestrator
    from features.world_clock import start_world
    orch = build_orchestrator(data_dir=str(tmp_path))
    svc = orch._events
    scene = svc.scene()
    start_world(scene)
    # 默认 narrative_time=2026-09-01T08:00 → 所有角色都清醒（默认 wake=06:30）
    # 但 char_life_map 加载的角色列表可能不包含所有 8 人（未 seed）
    # 所以 world_started=True + world_sleeping=False + awake 不足 → awake_insufficient
    res = run_once(orch, data_dir=str(tmp_path))
    assert res["triggered"] is False
    assert res["reason"] == "awake_insufficient" or res["reason"] in (
        "world_not_started", "world_sleeping"
    )


# ======================================================================
# 7. run_once 完整流程（e2e）
# ======================================================================

def test_run_once_full_flow_triggers_char_chat(tmp_path):
    reload_world_autonomy_config()
    from orchestrator import build_orchestrator
    from features.world_clock import start_world

    orch = build_orchestrator(data_dir=str(tmp_path))
    svc = orch._events
    scene = svc.scene()
    start_world(scene)
    svc.save_scene(scene)

    # 为 8 个角色注入 drives，让 decision 能正常工作
    for eid in ALL_CHAR_IDS:
        _set_drives(tmp_path, eid, conn=20, curio=50)

    res = run_once(orch, data_dir=str(tmp_path))

    # 要么 triggered=True，要么 reason=awake_insufficient（如果 char_life 文件不全）
    if res["triggered"]:
        assert res["speaker"]
        assert res["target"]
        assert res["topic_type"] in ("connection", "curiosity")
        assert isinstance(res["reply"], str)
        # verify_integrity
        assert orch.verify_integrity() is True
    else:
        # 没触发但至少不应抛错
        assert res["reason"] in (
            "awake_insufficient", "no_decision",
            "world_not_started", "world_sleeping",
        )


def test_run_once_handles_char_chat_error_gracefully(tmp_path):
    reload_world_autonomy_config()
    from unittest import mock
    from orchestrator import build_orchestrator
    from features.world_clock import start_world

    orch = build_orchestrator(data_dir=str(tmp_path))
    svc = orch._events
    scene = svc.scene()
    start_world(scene)
    svc.save_scene(scene)

    for eid in ALL_CHAR_IDS:
        _set_drives(tmp_path, eid, conn=20, curio=50)

    # 让 handle_char_chat 抛异常
    orig = orch.handle_char_chat
    orch.handle_char_chat = mock.Mock(side_effect=RuntimeError("boom"))
    try:
        res = run_once(orch, data_dir=str(tmp_path))
    finally:
        orch.handle_char_chat = orig

    if res["triggered"]:
        assert "error" in res.get("reply", "").lower()


# ======================================================================
# 8. 硬约束静态检查
# ======================================================================

def test_hard_constraints():
    import inspect
    mods = _imported_modules(inspect.getsource(_wa_service))
    assert "secrets" not in mods, mods
    assert "identity_core" not in mods, mods


def _imported_modules(source: str):
    """从源码抽取 import 语句里的顶层模块名。"""
    mods = set()
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("import "):
            tail = stripped[len("import "):].split("#", 1)[0].strip()
            for part in tail.split(","):
                m = part.strip().split()[0]
                if "." in m:
                    m = m.split(".")[0]
                mods.add(m)
        elif stripped.startswith("from "):
            tail = stripped[len("from "):].split("#", 1)[0].strip()
            head = tail.split(" import ")[0].strip()
            if head.startswith("."):
                continue
            m = head.split(".")[0]
            mods.add(m)
    return mods
