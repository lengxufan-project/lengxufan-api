"""behavior_intent 配置加载（paths.CONFIG_DIR / behavior_intent.json）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "behavior_intent.json")

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "extractor": {"min_match_chars": 2, "case_sensitive": False, "require_word_boundary": True},
    "intents": {},
    "refusal_templates": {
        "stage_forbidden": "{partner} 当前阶段不适合{verb}，礼貌地回避了",
        "intimacy_denied": "你们还没熟到可以{verb}的程度，{partner}保持距离",
    },
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_behavior_config(force_reload: bool = False) -> Dict[str, Any]:
    with _cache_lock:
        if not force_reload and _cache:
            return dict(_cache)
        cfg = json.loads(json.dumps(_DEFAULT_CONFIG))
        if os.path.isfile(_CONFIG_PATH):
            try:
                with open(_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    cfg.update(data)
            except (OSError, json.JSONDecodeError):
                pass

        cfg["enabled"] = bool(cfg.get("enabled", True))

        ext = cfg.get("extractor") or {}
        try:
            ext["min_match_chars"] = max(1, min(10, int(ext.get("min_match_chars", 2))))
        except (TypeError, ValueError):
            ext["min_match_chars"] = 2
        ext.setdefault("case_sensitive", False)
        ext.setdefault("require_word_boundary", True)
        cfg["extractor"] = ext

        intents = cfg.get("intents") or {}
        if isinstance(intents, dict):
            cleaned: Dict[str, Any] = {}
            for k, v in intents.items():
                if not isinstance(v, dict):
                    continue
                if not v.get("behavior"):
                    continue
                patterns = v.get("patterns") or []
                if isinstance(patterns, list):
                    patterns = [str(p) for p in patterns if str(p).strip()]
                cleaned[str(k)] = {
                    "behavior": str(v.get("behavior")),
                    "contact_type": str(v.get("contact_type") or ""),
                    "is_contact": bool(v.get("is_contact", False)),
                    "patterns": patterns,
                }
            cfg["intents"] = cleaned

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
