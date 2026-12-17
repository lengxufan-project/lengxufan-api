"""social_identity 配置加载器 —— 读 paths.CONFIG_DIR/social_identity.json。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths


_CFG_PATH = os.path.join(paths.CONFIG_DIR, "social_identity.json")
_cache: Dict[str, Any] | None = None


def load_social_identity_config() -> Dict[str, Any]:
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
    "contexts": {},
    "entity_roles": {},
    "conflict_policy": "stricter_wins",
    "default_context": "campus_public",
    "default_behavior_strictness": "medium",
}


def reload_social_identity_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_social_identity_config()
