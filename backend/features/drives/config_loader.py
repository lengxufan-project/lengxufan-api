"""drives 配置加载器 —— 读 paths.CONFIG_DIR/drives.json。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths


_CFG_PATH = os.path.join(paths.CONFIG_DIR, "drives.json")
_cache: Dict[str, Any] | None = None


def load_drives_config() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return _cache

    if not os.path.isfile(_CFG_PATH):
        _cache = _DEFAULT_CFG
        return dict(_DEFAULT_CFG)

    try:
        with open(_CFG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        _cache = _DEFAULT_CFG
        return dict(_DEFAULT_CFG)

    merged = dict(_DEFAULT_CFG)
    merged.update(data or {})
    _cache = merged
    return dict(merged)


_DEFAULT_CFG: Dict[str, Any] = {
    "enabled": True,
    "low_threshold": 30,
    "high_threshold": 70,
    "drives": {
        "safety": {
            "initial": 50, "min": 0, "max": 100, "decay_per_turn": 0.5,
            "hint": "有点没安全感",
            "satisfaction_events": {}, "depletion_events": {},
        },
        "connection": {
            "initial": 50, "min": 0, "max": 100, "decay_per_turn": 0.5,
            "hint": "想找人说话",
            "satisfaction_events": {}, "depletion_events": {},
        },
        "esteem": {
            "initial": 50, "min": 0, "max": 100, "decay_per_turn": 0.5,
            "hint": "想被认可",
            "satisfaction_events": {}, "depletion_events": {},
        },
        "curiosity": {
            "initial": 50, "min": 0, "max": 100, "decay_per_turn": 0.8,
            "hint": "想探索新事物",
            "satisfaction_events": {}, "depletion_events": {},
        },
    },
    "emotion_label_mapping": {},
}


def reload_drives_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_drives_config()
