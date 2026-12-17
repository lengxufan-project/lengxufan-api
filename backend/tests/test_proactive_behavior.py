"""Phase 10A: proactive_behavior（角色自主行为最小 MVP）测试。

覆盖：
  1. simulate_absence(turns=3) 低 connection 生成主动行为，数量 ≤ max_actions_per_absence
  2. 同一 drive/action_type 同轮不重复；重复调用追加新行不覆盖
  3. 高 drives（无触发）时不生成无意义 action
  4. get_recent_proactive_actions 只返回指定 entity 摘要，语义化无 action_id/数字
  5. 不传 simulate_absence_turns 时 handle_chat 不触发 proactive actions
  6. 不写 events.jsonl / 不读 secrets / 不写 entities/relations / UTF-8 / tmp 隔离 / verify_integrity
  7. e2e：带 simulate_absence_turns=3 的 handle_chat trace + prompt {{PROACTIVE_ACTIONS_LINE}} 渲染

硬约束：不改 events 格式；新系统事件只经 EventService.append_event + 白名单；
proactive actions 走独立 JSONL，不写 events.jsonl；无后台线程。
"""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_BACKEND))

from features.drives.store import DrivesStore  # noqa: E402
from features.proactive_behavior.config_loader import (  # noqa: E402
    load_proactive_config,
    reload_proactive_config,
)
from features.proactive_behavior.service import (  # noqa: E402
    get_recent_proactive_actions,
    simulate_absence,
)
from features.proactive_behavior import service as _pb_service  # noqa: E402
from features.proactive_behavior import store as _pb_store  # noqa: E402
from orchestrator import build_orchestrator  # noqa: E402

EID = "character:lengxufan"


# ======================================================================
# 辅助
# ======================================================================

def _set_drives(tmp, eid, values):
    DrivesStore(data_dir=str(tmp)).set(eid, dict(values), last_updated=0)


def _read_proactive_lines(tmp):
    p = Path(tmp) / "proactive_actions.jsonl"
    if not p.exists():
        return []
    out = []
    with open(p, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


# ======================================================================
# 1. simulate_absence(turns=3) 低 connection 生成 actions，数量 ≤ max
# ======================================================================

def test_simulate_absence_low_connection_generates_actions(tmp_path):
    reload_proactive_config()
    cfg = load_proactive_config()
    _set_drives(tmp_path, EID, {"connection": 10.0})

    res = simulate_absence(
        entity_id=EID, turns=3, data_dir=str(tmp_path),
        char_name="冷旭帆", location="307室", base_turn=0,
    )
    created = int(res["actions_created"])

    # connection 每轮都 < min_drive_threshold(30) → 3 轮各一条
    assert created == 3
    assert 1 <= created <= cfg["max_actions_per_absence"]

    lines = _read_proactive_lines(tmp_path)
    assert len(lines) == created
    for line in lines:
        assert line["source"] == "proactive"
        assert line["entity_id"] == EID
        assert line["drive_triggered"] == "connection"
        assert line["action_type"] == "seek_company"
        assert line["summary"]
        assert "action_id" in line  # 存储里有，但不会进 prompt


# ======================================================================
# 2. 同轮去重 + 重复调用追加不覆盖
# ======================================================================

def test_same_turn_dedup_and_repeated_calls_append(tmp_path):
    reload_proactive_config()
    _set_drives(tmp_path, EID, {"connection": 10.0})

    r1 = simulate_absence(EID, turns=3, data_dir=str(tmp_path), base_turn=0)
    assert r1["actions_created"] == 3
    assert len(_read_proactive_lines(tmp_path)) == 3

    # 同 base_turn 再调 → 同 (entity, action_type, turn) 已存在 → 不重复、不覆盖
    r2 = simulate_absence(EID, turns=3, data_dir=str(tmp_path), base_turn=0)
    assert r2["actions_created"] == 0
    assert len(_read_proactive_lines(tmp_path)) == 3

    # 换 base_turn → 新 turn → 追加新行
    r3 = simulate_absence(EID, turns=2, data_dir=str(tmp_path), base_turn=10)
    assert r3["actions_created"] == 2
    assert len(_read_proactive_lines(tmp_path)) == 5


# ======================================================================
# 3. 高 drives（无触发）→ 不生成无意义 action
# ======================================================================

def test_high_drives_no_action(tmp_path):
    reload_proactive_config()
    # 全部落在 (low_threshold, high_threshold) 之间 → 无任何 drive 触发
    _set_drives(tmp_path, EID, {
        "safety": 60.0, "connection": 60.0, "esteem": 60.0, "curiosity": 60.0,
    })
    res = simulate_absence(EID, turns=3, data_dir=str(tmp_path), base_turn=0)
    assert res["actions_created"] == 0
    p = Path(tmp_path) / "proactive_actions.jsonl"
    assert (not p.exists()) or _read_proactive_lines(tmp_path) == []


# ======================================================================
# 4. get_recent 只返回指定 entity，语义化无 action_id / 数字
# ======================================================================

def test_get_recent_only_entity_and_semantic(tmp_path):
    reload_proactive_config()
    _set_drives(tmp_path, EID, {"connection": 10.0})
    _set_drives(tmp_path, "user:alice", {"connection": 10.0})

    # location 用无数字的“训练场”，避免摘要里出现 307 这类场景数字误判
    simulate_absence(EID, turns=2, data_dir=str(tmp_path), base_turn=0,
                     char_name="冷旭帆", location="训练场")
    simulate_absence("user:alice", turns=2, data_dir=str(tmp_path), base_turn=0,
                     char_name="Alice", location="训练场")

    char_notes = get_recent_proactive_actions(EID, since_turn=0, data_dir=str(tmp_path), limit=5)
    user_notes = get_recent_proactive_actions("user:alice", since_turn=0, data_dir=str(tmp_path))

    assert len(char_notes) == 2
    assert len(user_notes) == 2
    for n in char_notes:
        assert "text" in n
        assert "action_id" not in n  # 不暴露主键
        assert not any(ch.isdigit() for ch in n["text"]), n["text"]  # 无原始数字
    # 只返回指定 entity：char 摘要里不应出现 Alice
    joined = " ".join(n["text"] for n in char_notes)
    assert "Alice" not in joined


# ======================================================================
# 5. 不传 simulate_absence_turns → handle_chat 不触发
# ======================================================================

def test_handle_chat_without_simulate_absence_turns_does_not_trigger(tmp_path):
    reload_proactive_config()
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

    r = orch.handle_chat(user_id="alice", char_id="lengxufan", message="你好")
    marks = [t for t in (r.get("trace") or []) if t.get("stage") == "proactive_behavior"]
    assert marks, "trace 必须有 proactive_behavior mark（即使未触发）"
    m = marks[-1]
    assert m.get("simulated_turns") == 0
    assert m.get("actions_created") == 0
    assert m.get("recent_actions_seen") == 0

    # 未触发时不写 proactive_actions.jsonl
    assert not (Path(tmp_path) / "proactive_actions.jsonl").exists()


# ======================================================================
# 6. 硬约束：不写 events / 不读 secrets / 不写 entities/relations / UTF-8 / tmp 隔离
# ======================================================================

def _imported_modules(src: str) -> set:
    import ast
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                mods.add(n.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module.split(".")[0])
    return mods


def test_hard_constraints(tmp_path):
    # 静态检查：service / store 不 import secrets / identity_core（只看实际 import，不误伤注释）
    for mod in (_pb_service, _pb_store):
        mods = _imported_modules(inspect.getsource(mod))
        assert "secrets" not in mods, mods
        assert "identity_core" not in mods, mods

    reload_proactive_config()
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    _set_drives(a, EID, {"connection": 10.0})
    _set_drives(b, EID, {"connection": 10.0})

    simulate_absence(EID, turns=2, data_dir=str(a), base_turn=0)
    simulate_absence(EID, turns=1, data_dir=str(b), base_turn=0)

    for d in (a, b):
        assert not (d / "events.jsonl").exists(), "proactive 不得写 events.jsonl"
        assert not (d / "entities.json").exists()
        assert not (d / "relations.jsonl").exists()
        assert (d / "proactive_actions.jsonl").exists()

    # tmp 隔离
    assert len(_read_proactive_lines(a)) == 2
    assert len(_read_proactive_lines(b)) == 1

    # UTF-8 ensure_ascii=False：原始中文、无 \u 转义
    raw = (a / "proactive_actions.jsonl").read_text(encoding="utf-8")
    assert ("冷" in raw) or ("陪伴" in raw) or ("训练场" in raw)
    assert "\\u" not in raw

    # e2e：带 simulate 的 handle_chat 不污染事件哈希链
    c = tmp_path / "c"
    orch = build_orchestrator(data_dir=str(c))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")
    _set_drives(c, EID, {"connection": 10.0})
    orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="你好", simulate_absence_turns=3,
    )
    assert orch.verify_integrity() is True


# ======================================================================
# prompt block 单元：空不渲染 / 有则语义化 + 铁律
# ======================================================================

def test_build_proactive_block_empty_and_render():
    from services.prompt_builder import _build_proactive_block

    assert _build_proactive_block([]) == ""
    out = _build_proactive_block([{"text": "冷旭帆在训练场翻看手机，想找人说说话"}])
    assert "对方不在的时候" in out
    assert "冷旭帆在训练场翻看手机" in out
    assert "铁律：这些是你自己的经历" in out
    assert "action_id" not in out


# ======================================================================
# 7. e2e：simulate_absence_turns=3 的 handle_chat trace + prompt 渲染
# ======================================================================

def test_e2e_simulate_absence_trace_and_prompt_render(tmp_path):
    reload_proactive_config()
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")
    _set_drives(tmp_path, EID, {"connection": 10.0})

    import services.prompt_builder as pb
    captured = {}
    orig = pb.build_v2_system_prompt

    def _capture(prompt_context):
        prompt = orig(prompt_context)
        captured["prompt"] = prompt
        return "嗯。"

    pb.build_v2_system_prompt = _capture
    orch._reply_engine = lambda prompt_context: _capture(prompt_context)
    try:
        r = orch.handle_chat(
            user_id="alice", char_id="lengxufan", message="你好", simulate_absence_turns=3,
        )
    finally:
        pb.build_v2_system_prompt = orig

    marks = [t for t in (r.get("trace") or []) if t.get("stage") == "proactive_behavior"]
    assert marks
    m = marks[-1]
    assert m.get("simulated_turns") == 3
    assert isinstance(m.get("actions_created"), int) and m.get("actions_created") >= 1
    assert isinstance(m.get("recent_actions_seen"), int) and m.get("recent_actions_seen") >= 1

    prompt = captured.get("prompt", "")
    assert "对方不在的时候" in prompt
    assert "{{PROACTIVE_ACTIONS_LINE}}" not in prompt  # 占位符已被渲染/清除
    assert orch.verify_integrity() is True
