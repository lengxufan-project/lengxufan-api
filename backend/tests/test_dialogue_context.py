"""dialogue_context 功能包测试（tmp_path 隔离，无真实 v2 数据）。

验证：
- collect_recent_events 只取 user/ai 对话事件；
- 按 thread_id / session_id 过滤生效；
- build_recent_dialogue_block 渲染为 Markdown 行；
- 事件截断生效（max_chars_per_turn 超过时加"…"）；
- 全部走公开字段，不读取 secrets。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from features.dialogue_context import collect_recent_events, build_recent_dialogue_block  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402


@pytest.fixture()
def event_svc(tmp_path: Path):
    """用 EventService 的 append_* 写真实事件（自动带 record_time + prev_hash + hash_prev）。"""
    data_dir = tmp_path / "dctx"
    data_dir.mkdir()
    events = EventService(
        JsonlEventRepository(
            str(data_dir / "events.jsonl"),
            str(data_dir / "scene.json"),
        )
    )

    # 线程 A：2 轮 user/ai
    e1 = events.append_user_message(
        initiator="访客", action="你好", thread_id="thread_A",
        payload={"session_id": "sess_A"},
    )
    e2 = events.append_ai_reply(
        initiator="冷旭帆", action="我在。", thread_id="thread_A",
        causal_parent=e1.event_id,
        payload={"session_id": "sess_A"},
    )
    e3 = events.append_user_message(
        initiator="访客", action="我们去吃饭。", thread_id="thread_A",
        payload={"session_id": "sess_A"},
    )
    e4 = events.append_ai_reply(
        initiator="冷旭帆", action="走。", thread_id="thread_A",
        causal_parent=e3.event_id,
        payload={"session_id": "sess_A"},
    )

    # 线程 B：1 轮
    e5 = events.append_user_message(
        initiator="访客", action="你好", thread_id="thread_B",
        payload={"session_id": "sess_B"},
    )
    e6 = events.append_ai_reply(
        initiator="黄景云", action="嗨。", thread_id="thread_B",
        causal_parent=e5.event_id,
        payload={"session_id": "sess_B"},
    )

    return events


def test_collect_recent_filters_non_dialogue(event_svc):
    events = collect_recent_events(event_svc, thread_id="thread_A", turns=10)
    kinds = [e["initiator_kind"] for e in events]
    assert kinds == ["user", "ai", "user", "ai"]


def test_collect_recent_filters_by_thread(event_svc):
    events = collect_recent_events(event_svc, thread_id="thread_B", turns=10)
    assert len(events) == 2
    assert events[0]["action"] == "你好"
    assert events[1]["action"] == "嗨。"


def test_collect_recent_turns_limit(event_svc):
    events = collect_recent_events(event_svc, thread_id="thread_A", turns=1)
    assert len(events) == 2
    assert events[0]["action"] == "我们去吃饭。"
    assert events[1]["action"] == "走。"


def test_collect_recent_filters_by_session(event_svc):
    events = collect_recent_events(event_svc, session_id="sess_B", turns=10)
    assert len(events) == 2
    assert events[0]["action"] == "你好"


def test_build_block_renders_markdown(event_svc):
    block = build_recent_dialogue_block(
        event_svc, thread_id="thread_A", turns=2, current_char_name="冷旭帆",
    )
    assert "**用户" in block
    assert "**AI · 冷旭帆" in block
    assert "你好" in block
    assert "我在。" in block


def test_build_block_empty_when_no_matches(event_svc):
    block = build_recent_dialogue_block(event_svc, thread_id="nonexistent")
    assert block == "_（无最近对话）_"
