"""reflection 配置加载（paths.CONFIG_DIR / reflection.json）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "reflection.json")

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "every_n_turns": 5,
    "max_reflections": 10,
    "decay_turns": 20,
    "extraction_rules": {"min_mentions_per_entity": 2, "min_events_for_pattern": 2},
    "templates": {
        "entity_recognition": "对方多次提到「{entity}」，似乎对它/它比较在意",
        "preference_induction": "对方反复提到{topic}，可能有这方面的偏好",
        "default": "这几轮下来，我对{entity}有了新的印象",
    },
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_reflection_config(force_reload: bool = False) -> Dict[str, Any]:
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
        try:
            cfg["every_n_turns"] = max(1, min(50, int(cfg.get("every_n_turns", 5))))
        except (TypeError, ValueError):
            cfg["every_n_turns"] = 5
        try:
            cfg["max_reflections"] = max(1, min(100, int(cfg.get("max_reflections", 10))))
        except (TypeError, ValueError):
            cfg["max_reflections"] = 10
        try:
            cfg["decay_turns"] = max(1, min(200, int(cfg.get("decay_turns", 20))))
        except (TypeError, ValueError):
            cfg["decay_turns"] = 20

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
