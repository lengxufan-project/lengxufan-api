"""world_clock 配置加载器 —— 读 paths.CONFIG_DIR/world_clock.json。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_CFG_PATH = os.path.join(paths.CONFIG_DIR, "world_clock.json")
_cache: Dict[str, Any] | None = None

_DEFAULT_CFG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "idle_minutes": 5,
    "sleep_speed_multiplier": 12,
    "default_wake_time": "06:30",
    "default_sleep_time": "22:30",
}


def load_world_clock_config() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return _cache
    if not os.path.isfile(_CFG_PATH):
        _cache = dict(_DEFAULT_CFG)
        return dict(_cache)
    try:
        with open(_CFG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        _cache = dict(_DEFAULT_CFG)
        return dict(_cache)
    merged = dict(_DEFAULT_CFG)
    if isinstance(data, dict):
        merged.update(data)
    _cache = merged
    return dict(merged)


def reload_world_clock_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_world_clock_config()
