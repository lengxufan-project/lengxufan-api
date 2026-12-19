"""environment_sense 配置加载器 —— 读 paths.CONFIG_DIR/environment_sense.json。

外置配置，不在代码里写长文案；缺失或损坏时回退内置最小默认（可识别的缺失状态）。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_CFG_PATH = os.path.join(paths.CONFIG_DIR, "environment_sense.json")
_cache: Dict[str, Any] | None = None

_DEFAULT_CFG: Dict[str, Any] = {
    "enabled": True,
    "update_every_n_turns": 3,
    "emit_event_on_change": False,
    "allow_external_override": False,
    "defaults": {
        "season": "spring",
        "weather": "sunny",
        "temperature_band": "mild",
        "time_period": "morning",
    },
    "weather_cycle": {},
    "time_period_cycle": [],
    "season_temperature": {},
    "weather_temperature_shift": {},
    "location_modifiers": {},
    "location_modifier_keywords": {},
    "render_templates": {},
    "weather_labels": {},
    "temperature_labels": {},
    "season_labels": {},
    "time_period_labels": {},
}


def load_environment_config() -> Dict[str, Any]:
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


def reload_environment_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_environment_config()
