"""subjective_interpretation 配置加载（paths.CONFIG_DIR / interpretation_profiles.json）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "interpretation_profiles.json")

_DEFAULT_PROFILES: Dict[str, Any] = {
    "default": {
        "label": "中性视角",
        "focus_tags": [],
        "bias": "neutral",
        "templates": {
            "people": ["这是一个普通的熟人"],
            "object": ["这是一件普通的物品"],
            "environment": ["这里看起来和往常一样"],
            "default": ["没什么特别的"],
        },
    }
}

_DEFAULT_SUBJECT_CATEGORIES: Dict[str, list] = {
    "people": ["你", "他", "她", "这位"],
    "object": ["笔", "书", "包", "手机"],
    "environment": ["图书馆", "教室", "天台"],
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_interpretation_config(force_reload: bool = False) -> Dict[str, Any]:
    with _cache_lock:
        if not force_reload and _cache:
            return dict(_cache)
        cfg: Dict[str, Any] = {
            "version": 1,
            "enabled": True,
            "profiles": dict(_DEFAULT_PROFILES),
            "subject_categories": dict(_DEFAULT_SUBJECT_CATEGORIES),
            "confidence": {"per_profile": {"default": 0.55}},
        }
        if os.path.isfile(_CONFIG_PATH):
            try:
                with open(_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    cfg.update(data)
            except (OSError, json.JSONDecodeError):
                pass

        cfg["enabled"] = bool(cfg.get("enabled", True))
        profiles = cfg.get("profiles") or {}
        if not isinstance(profiles, dict) or "default" not in profiles:
            cfg["profiles"] = dict(_DEFAULT_PROFILES)

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def get_profile(profile_key: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    profiles = cfg.get("profiles") or {}
    key = str(profile_key or "default").strip()
    return dict(profiles.get(key) or profiles.get("default") or _DEFAULT_PROFILES["default"])


def detect_subject_category(text: str, cfg: Dict[str, Any]) -> str:
    """根据 subject 文本匹配到 people / object / environment / default。"""
    msg = str(text or "")
    cats = cfg.get("subject_categories") or {}
    for cat, keywords in cats.items():
        if any(kw in msg for kw in keywords):
            return str(cat)
    return "default"


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
