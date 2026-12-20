"""world_clock 世界时钟：叙事时间推进 + 角色睡眠/觉醒边界事件。"""
from features.world_clock.service import (
    start_world,
    stop_world,
    tick,
    is_awake,
    get_awake_chars,
    get_sleeping_chars,
)

__all__ = [
    "start_world",
    "stop_world",
    "tick",
    "is_awake",
    "get_awake_chars",
    "get_sleeping_chars",
]
