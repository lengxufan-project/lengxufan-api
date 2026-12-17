"""conversation_export 功能包测试。

- 用 tmp_path 构造伪 V2 数据目录（events.jsonl + memories.json + entities.json + scene.json + cognition.json）。
- 验证导出：
  - 事件流按原始顺序渲染；
  - 按 thread_id / session_id 过滤；
  - include_memories / include_cognition 开关；
  - 不写回原 v2_data_dir（原文件 mtime 不变）；
  - out_dir 注入生效；
  - 缺失文件容错（场景/记忆/认知/实体任一缺失都不抛异常）。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

# 将项目根加入 sys.path，保证 `import paths` 在 pytest 直跑时可用
_ROOT = Path(__file__).resolve().parents[2]
import sys as _sys
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

from features.conversation_export import export_conversation_markdown  # noqa: E402


def _write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_event(path: Path, obj) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


@pytest.fixture()
def v2_dir(tmp_path: Path):
    """构造一个最小 v2_data_dir（含 events / scene / memories / entities / cognition）。"""
    data_dir = tmp_path / "v2"
    data_dir.mkdir()

    events_path = data_dir / "events.jsonl"
    # 事件按时间序，thread_id 与 session_id 交替
    _write_event(events_path, {
        "event_id": "evt_user_01",
        "thread_id": "main",
        "sequence": 1,
        "event_time": "2026-12-16T09:00:00",
        "initiator": "访客",
        "initiator_kind": "user",
        "action": "你好",
        "payload": {"session_id": "sess_A"},
    })
    _write_event(events_path, {
        "event_id": "evt_ai_01",
        "thread_id": "main",
        "sequence": 2,
        "event_time": "2026-12-16T09:00:30",
        "initiator": "冷旭帆",
        "initiator_kind": "ai",
        "action": "我在。",
        "payload": {"session_id": "sess_A"},
    })
    _write_event(events_path, {
        "event_id": "evt_user_02",
        "thread_id": "thread_b",
        "sequence": 3,
        "event_time": "2026-12-16T09:05:00",
        "initiator": "访客",
        "initiator_kind": "user",
        "action": "线程B的第一条",
        "payload": {"session_id": "sess_B"},
    })
    _write_event(events_path, {
        "event_id": "evt_ai_02",
        "thread_id": "thread_b",
        "sequence": 4,
        "event_time": "2026-12-16T09:05:30",
        "initiator": "黄景云",
        "initiator_kind": "ai",
        "action": "晓得咯，线程B收到。",
        "payload": {"session_id": "sess_B"},
    })

    _write_json(data_dir / "memories.json", [
        {
            "memory_id": "mem_1",
            "kind": "episodic",
            "content": "访客第一次打招呼",
            "source_anchor": {"event_id": "evt_user_01", "quote": "你好", "speaker": "访客", "origin": "user_message"},
        },
    ])
    _write_json(data_dir / "entities.json", {
        "character:lengxufan": {"entity_id": "character:lengxufan", "name": "冷旭帆", "gender": "男", "public_attributes": {}},
        "character:huangjingyun": {"entity_id": "character:huangjingyun", "name": "黄景云", "gender": "女", "public_attributes": {}},
    })
    _write_json(data_dir / "scene.json", {
        "scene_id": "scene_default",
        "location": "307宿舍",
        "narrative_time": "2026-12-16 09:00",
        "tick": 1,
        "mainline_thread": "main",
        "mainline_status": "idle",
        "mainline_goal": "",
        "mainline_turns": 0,
        "present_entities": [
            {"name": "冷旭帆", "entity_id": "character:lengxufan"},
        ],
    })
    _write_json(data_dir / "cognition.json", {
        "active_beliefs": [
            {"value": "访客是新认识的人", "confidence": 0.6, "evidence": [{"event_id": "evt_user_01"}]},
        ],
        "misconceptions": [],
    })
    return data_dir


def _snapshot_mtimes(v2_dir: Path):
    return {p.name: p.stat().st_mtime for p in v2_dir.iterdir() if p.is_file()}


def _sleep_tiny():
    time.sleep(0.02)


# ---- 基础事件流渲染 ----
def test_export_contains_user_ai_messages(v2_dir: Path, tmp_path: Path):
    _sleep_tiny()
    before = _snapshot_mtimes(v2_dir)

    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        thread_id="main",
    )

    md = result["markdown"]
    assert result["written"] is True
    assert result["event_count"] == 2
    assert "你好" in md
    assert "我在。" in md
    assert "访客" in md
    assert "冷旭帆" in md

    # 原文件未被写入
    after = _snapshot_mtimes(v2_dir)
    assert before == after

    # 文件已写出
    written = Path(result["file_path"])
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == md


# ---- 按 thread_id 过滤 ----
def test_filter_by_thread_id(v2_dir: Path, tmp_path: Path):
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        thread_id="thread_b",
    )
    md = result["markdown"]
    assert result["event_count"] == 2
    assert "线程B的第一条" in md
    assert "晓得咯" in md
    assert "我在。" not in md


# ---- 按 session_id 过滤 ----
def test_filter_by_session_id(v2_dir: Path, tmp_path: Path):
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        session_id="sess_A",
    )
    md = result["markdown"]
    # sess_A 对应 evt_user_01 和 evt_ai_01（thread=main）
    assert result["event_count"] == 2
    assert "你好" in md
    assert "我在。" in md
    assert "线程B" not in md


# ---- include_memories 开关 ----
def test_include_memories_true(v2_dir: Path, tmp_path: Path):
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        include_memories=True,
    )
    md = result["markdown"]
    assert "记忆摘要" in md
    assert "访客第一次打招呼" in md


def test_include_memories_false(v2_dir: Path, tmp_path: Path):
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        include_memories=False,
    )
    md = result["markdown"]
    assert "记忆摘要" not in md


# ---- include_cognition 开关 ----
def test_include_cognition_true(v2_dir: Path, tmp_path: Path):
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        include_cognition=True,
    )
    md = result["markdown"]
    assert "认知快照" in md
    assert "访客是新认识的人" in md


def test_include_cognition_false(v2_dir: Path, tmp_path: Path):
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(tmp_path),
        include_cognition=False,
    )
    md = result["markdown"]
    assert "认知快照" not in md


# ---- 缺失文件容错 ----
def test_missing_files_do_not_crash(tmp_path: Path):
    # 只写 events.jsonl，其它全缺失
    v2 = tmp_path / "v2_empty"
    v2.mkdir()
    _write_event(v2 / "events.jsonl", {
        "event_id": "evt_only",
        "thread_id": "main",
        "sequence": 1,
        "event_time": "2026-12-16T10:00:00",
        "initiator": "访客",
        "initiator_kind": "user",
        "action": "唯一事件",
        "payload": {},
    })

    result = export_conversation_markdown(
        v2_data_dir=str(v2),
        out_dir=str(tmp_path / "out"),
    )
    md = result["markdown"]
    assert result["written"] is True
    assert result["event_count"] == 1
    assert "唯一事件" in md


# ---- out_dir 注入生效 ----
def test_out_dir_override(v2_dir: Path, tmp_path: Path):
    custom = tmp_path / "custom_export"
    custom.mkdir()
    result = export_conversation_markdown(
        v2_data_dir=str(v2_dir),
        out_dir=str(custom),
    )
    written = Path(result["file_path"])
    assert written.parent == custom
    assert written.is_file()


# ---- JSON 配置文件存在时被读取 ----
def test_config_file_loaded(tmp_path: Path):
    """写一份 conversation_export.json，用一个假的 v2 目录导出：
    覆盖 include_memories，确保返回 included_memories 与写入的 json 一致。"""
    cfg_dir = tmp_path / "fake_config"
    cfg_dir.mkdir()
    cfg_path = cfg_dir / "conversation_export.json"
    _write_json(cfg_path, {"include_memories": False, "include_cognition": False})

    v2 = tmp_path / "v2_cfg"
    v2.mkdir()
    _write_event(v2 / "events.jsonl", {
        "event_id": "evt_cfg",
        "thread_id": "main",
        "sequence": 1,
        "event_time": "2026-12-16T10:00:00",
        "initiator": "访客",
        "initiator_kind": "user",
        "action": "cfg 测试",
        "payload": {},
    })

    # 替换 paths.CONFIG_DIR 以命中我们写的假配置
    import paths
    original = paths.CONFIG_DIR
    paths.CONFIG_DIR = str(cfg_dir)
    try:
        result = export_conversation_markdown(
            v2_data_dir=str(v2),
            out_dir=str(tmp_path),
        )
    finally:
        paths.CONFIG_DIR = original

    assert result["included_memories"] is False
    assert result["included_cognition"] is False
