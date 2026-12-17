"""shadow_entities 配置加载（paths.CONFIG_DIR，缺失回退默认）。

所有 promotion / authority / approval 开关在此单点归一化（ExperienceRecall #100007129 约束：
配置入口唯一，禁止各模块散读 cfg 原始键）。
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List, Optional

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "shadow_entities.json")
_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 2,
    "enabled": True,
    "threshold_mentions": 3,
    "threshold_details": 2,
    "max_attrs": 8,
    "promotion_enabled": False,
    "require_explicit_approval": True,
    "ttl_turns": 30,
    "confidence_per_mention": 0.15,
    "initial_confidence": 0.2,
    "provisional_confidence": 0.6,
    # 标准枚举（每个值只作为标准出现一次，normalized_authority_map 里不再自映射）
    "allowed_authorities": [
        "user_message",
        "character_mention",
        "user_lore",
        "system",
        "promoted",
    ],
    # 变体/旧值 → 标准枚举
    # 注意：标准值本身不再作为 key 出现（避免"同一个值既是标准又是变体"）
    "normalized_authority_map": {
        "user_msg": "user_message",
        "user_mention": "user_message",
        "user_chat": "user_message",
        "user_lore_claim": "user_lore",
        "ai_reply": "character_mention",
        "assistant": "character_mention",
        "character_reply": "character_mention",
        "character_claim": "character_mention",
        "default": "character_mention",
        "promoted_shadow": "promoted",
    },
    "promotion_authority": "promoted",
    "allowed_entity_types": ["character", "person"],
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def normalize_authority(raw: str, cfg: Optional[Dict[str, Any]] = None) -> str:
    """把任意 authority 值归一化到标准枚举（旧值兼容）。"""
    cfg = cfg or load_shadow_entities_config()
    mapping = cfg.get("normalized_authority_map") or {}
    raw = str(raw or "character_mention").strip().lower()
    return str(mapping.get(raw, mapping.get("default", "character_mention")))


def load_shadow_entities_config(force_reload: bool = False) -> Dict[str, Any]:
    with _cache_lock:
        if not force_reload and _cache:
            return dict(_cache)
        cfg = dict(_DEFAULT_CONFIG)
        if os.path.isfile(_CONFIG_PATH):
            try:
                with open(_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    cfg.update(data)
            except (OSError, json.JSONDecodeError):
                pass

        # 类型校验（收敛为单一入口，所有下游只读 cfg 里已经校验好的值）
        cfg["enabled"] = bool(cfg.get("enabled", True))
        cfg["promotion_enabled"] = bool(cfg.get("promotion_enabled", False))
        cfg["require_explicit_approval"] = bool(cfg.get("require_explicit_approval", True))
        try:
            cfg["threshold_mentions"] = max(1, min(20, int(cfg.get("threshold_mentions", 3))))
        except (TypeError, ValueError):
            cfg["threshold_mentions"] = 3
        try:
            cfg["threshold_details"] = max(0, min(10, int(cfg.get("threshold_details", 2))))
        except (TypeError, ValueError):
            cfg["threshold_details"] = 2
        try:
            cfg["max_attrs"] = max(1, min(20, int(cfg.get("max_attrs", 8))))
        except (TypeError, ValueError):
            cfg["max_attrs"] = 8
        try:
            cfg["ttl_turns"] = max(1, int(cfg.get("ttl_turns", 30)))
        except (TypeError, ValueError):
            cfg["ttl_turns"] = 30
        try:
            cfg["confidence_per_mention"] = max(0.01, min(0.5, float(cfg.get("confidence_per_mention", 0.15))))
        except (TypeError, ValueError):
            cfg["confidence_per_mention"] = 0.15
        try:
            cfg["initial_confidence"] = max(0.05, min(0.5, float(cfg.get("initial_confidence", 0.2))))
        except (TypeError, ValueError):
            cfg["initial_confidence"] = 0.2
        try:
            cfg["provisional_confidence"] = max(0.3, min(0.95, float(cfg.get("provisional_confidence", 0.6))))
        except (TypeError, ValueError):
            cfg["provisional_confidence"] = 0.6
        # allowed_authorities
        aa = cfg.get("allowed_authorities")
        if isinstance(aa, list) and aa:
            cfg["allowed_authorities"] = [str(a).strip() for a in aa if str(a).strip()]
        else:
            cfg["allowed_authorities"] = list(_DEFAULT_CONFIG["allowed_authorities"])
        # normalized_authority_map 归一化
        nam = cfg.get("normalized_authority_map")
        if not isinstance(nam, dict) or not nam:
            cfg["normalized_authority_map"] = dict(_DEFAULT_CONFIG["normalized_authority_map"])
        # promotion_authority 字符串化
        cfg["promotion_authority"] = str(cfg.get("promotion_authority") or "promoted_shadow").strip()

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def _reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
