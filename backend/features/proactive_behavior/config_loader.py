"""proactive_behavior 配置加载器 —— 读 paths.CONFIG_DIR/proactive_behavior.json。

外置配置，不在代码里写长文案；缺失或损坏时回退内置最小默认。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_CFG_PATH = os.path.join(paths.CONFIG_DIR, "proactive_behavior.json")
_cache: Dict[str, Any] | None = None

_DEFAULT_CFG: Dict[str, Any] = {
    "enabled": True,
    "max_actions_per_absence": 5,
    "min_drive_threshold": 30,
    "high_drive_threshold": 70,
    "schedule_aware": True,
    "drive_to_action": {},
    "drive_labels": {},
    "action_templates": {},
    "schedule_conflicts": {},
}


def load_proactive_config() -> Dict[str, Any]:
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


def reload_proactive_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_proactive_config()
