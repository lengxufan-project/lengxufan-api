"""world_autonomy 配置加载器 —— 读 paths.CONFIG_DIR/world_autonomy.json。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_CFG_PATH = os.path.join(paths.CONFIG_DIR, "world_autonomy.json")
_cache: Dict[str, Any] | None = None

_DEFAULT_CFG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "max_turns_per_session": 5,
    "cooldown_turns": 3,
    "connection_low_threshold": 35,
    "curiosity_high_threshold": 70,
    "topic_templates": {
        "connection": ["{target}，最近怎么样？", "一起说说话？"],
        "curiosity": ["听说{target}最近在忙的事？", "刚想到一件事，{target}"],
    },
}


def load_world_autonomy_config() -> Dict[str, Any]:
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


def reload_world_autonomy_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_world_autonomy_config()
