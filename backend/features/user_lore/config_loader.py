"""user_lore.json 配置加载器。

默认路径 backend/config/user_lore.json；文件缺失/损坏时返回内置最小默认。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "mention_threshold": 3,
    "detail_threshold": 2,
    "initial_confidence": 0.25,
    "mention_step": 0.15,
    "provisional_confidence": 0.6,
    "enable_authoritative_promotion": False,
    # L3 Gate + TTL 增量
    "require_explicit_approval": True,
    "ttl_turns": 20,
    "promotion_threshold": 0.6,
    "patterns": [],
    "keywords": {
        "relation_indicators": ["朋友", "室友", "同学"],
        "entity_type_default": "person",
    },
    "forbidden_pronouns": [],
    "name_max_length": 10,
    "name_min_length": 2,
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    return os.path.join(CONFIG_DIR, "user_lore.json")


def load_user_lore_config(
    config_path: Optional[str] = None,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """加载 user_lore 配置。文件不存在/损坏时返回内置默认 dict。"""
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

    # 补全缺失字段
    for key in _DEFAULT_CONFIG:
        if key not in data:
            data[key] = _DEFAULT_CONFIG[key]

    # 强制关键类型
    try:
        data["mention_threshold"] = max(1, int(data.get("mention_threshold", 3)))
    except (TypeError, ValueError):
        data["mention_threshold"] = 3
    try:
        data["initial_confidence"] = max(0.01, min(0.95, float(data.get("initial_confidence", 0.25))))
    except (TypeError, ValueError):
        data["initial_confidence"] = 0.25
    try:
        data["mention_step"] = max(0.01, min(0.5, float(data.get("mention_step", 0.15))))
    except (TypeError, ValueError):
        data["mention_step"] = 0.15
    try:
        data["provisional_confidence"] = max(0.1, min(0.95, float(data.get("provisional_confidence", 0.6))))
    except (TypeError, ValueError):
        data["provisional_confidence"] = 0.6
    # promotion_threshold 默认可复用 provisional_confidence
    if "promotion_threshold" not in data or data.get("promotion_threshold") is None:
        data["promotion_threshold"] = data["provisional_confidence"]
    else:
        try:
            data["promotion_threshold"] = max(0.1, min(0.95, float(data.get("promotion_threshold", data["provisional_confidence"]))))
        except (TypeError, ValueError):
            data["promotion_threshold"] = data["provisional_confidence"]
    try:
        data["ttl_turns"] = max(1, int(data.get("ttl_turns", 20)))
    except (TypeError, ValueError):
        data["ttl_turns"] = 20
    data["require_explicit_approval"] = bool(data.get("require_explicit_approval", True))
    try:
        data["name_max_length"] = max(1, int(data.get("name_max_length", 10)))
    except (TypeError, ValueError):
        data["name_max_length"] = 10
    try:
        data["name_min_length"] = max(1, int(data.get("name_min_length", 2)))
    except (TypeError, ValueError):
        data["name_min_length"] = 2

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None
