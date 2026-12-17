"""pending_concern 配置加载器 —— 读 paths.CONFIG_DIR/pending_concern.json。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths


_CFG_PATH = os.path.join(paths.CONFIG_DIR, "pending_concern.json")
_cache: Dict[str, Any] | None = None


def load_pending_concern_config() -> Dict[str, Any]:
    """加载 pending_concern.json；损坏/缺失返回内置默认配置。"""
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

    # 缺失字段回退默认
    merged = dict(_DEFAULT_CFG)
    merged.update(data or {})
    _cache = merged
    return dict(merged)


_DEFAULT_CFG: Dict[str, Any] = {
    "enabled": True,
    "ttl_turns": 20,
    "max_open": 10,
    "min_intimacy_for_resolve_bonus": 0,
    "resolve_bonus": 1,
    "trigger_patterns": {},
    "resolve_signals": {},
}


def reload_pending_concern_config() -> Dict[str, Any]:
    """强制重新加载配置（测试用）。"""
    global _cache
    _cache = None
    return load_pending_concern_config()
