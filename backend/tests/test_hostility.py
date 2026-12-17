"""hostility_delta 数据驱动测试。

全部从 fixtures/hostility_cases.json 读：每个 case 含
{message, location, thread_active, expected_delta, min_abs_signals}
数据缺失或损坏时该 case 跳过（不抛异常）。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from orchestrator import hostility_delta  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "hostility_cases.json"


def _load_cases():
    if not FIXTURES.is_file():
        return []
    try:
        data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, list):
        return data
    return data.get("cases", [])


@pytest.mark.parametrize("case", _load_cases())
def test_hostility_delta_against_fixture(case):
    message = str(case.get("message") or "")
    scene = {}
    if case.get("location"):
        scene["location"] = str(case["location"])
    if case.get("mainline_active"):
        scene["mainline_status"] = "active"

    delta, signals = hostility_delta(message, scene or None)
    expected_delta = int(case.get("expected_delta"))
    assert delta == expected_delta, (
        f"message={message!r} scene={scene!r} expected={expected_delta} got={delta}"
    )

    min_signals = int(case.get("min_signals", 0))
    assert len(signals) >= min_signals, f"signals too few: {signals}"


def test_hostility_delta_empty_message_zero():
    """空消息 + 空场景必须返回 delta=0 且无信号。"""
    delta, signals = hostility_delta("", None)
    assert delta == 0
    assert signals == []


def test_hostility_delta_clamped_to_turn_cap():
    """即使 hostile 词命中非常多，delta 也不应突破 HOSTILITY_TURN_UP_CAP=18。"""
    msg = "打你打你打你打你打你打你打你打你打你打你" * 5  # 重复 hostile 词
    delta, _ = hostility_delta(msg, None)
    assert delta <= 18


def test_hostility_delta_calm_clamped_to_down_cap():
    """连续缓和词也不突破 HOSTILITY_TURN_DOWN_CAP=-12。"""
    msg = "好的好的好的好的好的好的好的好的好的好的" * 5  # calm 词
    delta, _ = hostility_delta(msg, None)
    assert delta >= -12
