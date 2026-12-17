"""preferences.json 配置加载器。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "confidence_initial": 0.4,
    "confidence_bump": 0.15,
    "max_items": 30,
    "patterns": {
        "like": ["我喜欢{target}", "我爱吃{target}"],
        "dislike": ["我讨厌{target}", "我不喜欢{target}"],
        "avoid": ["我不吃{target}", "我不能吃{target}"],
    },
    "stop_words": [],
    "category_hints": {
        "food": ["吃", "喝", "菜", "饭", "面", "肉", "水果"],
        "activity": ["玩", "去", "运动", "看", "听"],
    },
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    return os.path.join(CONFIG_DIR, "preferences.json")


def load_preferences_config(
    config_path: Optional[str] = None,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    global _cache
    if _cache is not None and not force_reload:
        return _cache

    resolved_path = config_path or _resolve_default_path()
    try:
        with open(resolved_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        data = json.loads(json.dumps(_DEFAULT_CONFIG, ensure_ascii=False))

    if not isinstance(data, dict):
        data = json.loads(json.dumps(_DEFAULT_CONFIG, ensure_ascii=False))

    for key in _DEFAULT_CONFIG:
        if key not in data:
            data[key] = _DEFAULT_CONFIG[key]

    try:
        data["confidence_initial"] = max(0.1, min(0.95, float(data.get("confidence_initial", 0.4))))
    except (TypeError, ValueError):
        data["confidence_initial"] = 0.4
    try:
        data["confidence_bump"] = max(0.01, min(0.5, float(data.get("confidence_bump", 0.15))))
    except (TypeError, ValueError):
        data["confidence_bump"] = 0.15
    try:
        data["max_items"] = max(5, int(data.get("max_items", 30)))
    except (TypeError, ValueError):
        data["max_items"] = 30

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None
