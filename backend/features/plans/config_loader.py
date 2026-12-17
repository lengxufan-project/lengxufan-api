"""plans.json 配置加载器。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "default_status": "proposed",
    "ttl_turns": 15,
    "max_active_plans": 10,
    "patterns": {
        "create": ["约好一起去{goal}", "一起去{goal}", "明天去{goal}"],
        "confirm": ["好", "好的", "行", "走吧", "定了"],
        "complete": ["办完了", "结束了", "吃完了"],
        "cancel": ["不去了", "算了", "取消"],
    },
    "time_words": ["明天", "今天", "待会"],
    "goal_hints": ["吃饭", "吃", "碰面", "见面"],
    "location_hints": ["食堂", "宿舍", "图书馆"],
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    return os.path.join(CONFIG_DIR, "plans.json")


def load_plans_config(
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
        data["ttl_turns"] = max(1, int(data.get("ttl_turns", 15)))
    except (TypeError, ValueError):
        data["ttl_turns"] = 15
    try:
        data["max_active_plans"] = max(1, int(data.get("max_active_plans", 10)))
    except (TypeError, ValueError):
        data["max_active_plans"] = 10
    if str(data.get("default_status", "proposed")) not in {"proposed", "confirmed"}:
        data["default_status"] = "proposed"

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None
