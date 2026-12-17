"""co_presence.json 配置加载器。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "edge_type": "public_scene_mention",
    "visibility": "public",
    "confidence": 0.35,
    "confidence_bump": 0.1,
    "dedup_by_source_event": True,
    "max_edges_per_propagation": 5,
    "scene_members": {},
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    return os.path.join(CONFIG_DIR, "co_presence.json")


def load_co_presence_config(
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
        data["confidence"] = max(0.05, min(0.99, float(data.get("confidence", 0.35))))
    except (TypeError, ValueError):
        data["confidence"] = 0.35
    try:
        data["max_edges_per_propagation"] = max(1, int(data.get("max_edges_per_propagation", 5)))
    except (TypeError, ValueError):
        data["max_edges_per_propagation"] = 5

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None
