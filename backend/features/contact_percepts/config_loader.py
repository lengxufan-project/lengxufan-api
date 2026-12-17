"""contact_percepts 配置加载（paths.CONFIG_DIR / contact_percepts.json）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "contact_percepts.json")
_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "contact_types": {
        "hand_hold": {"label": "握手", "intimacy": 1, "default_duration_minutes": 2},
        "hand_shake": {"label": "握手", "intimacy": 1, "default_duration_minutes": 1},
        "pat_shoulder": {"label": "拍肩", "intimacy": 2, "default_duration_minutes": 1},
        "pat_back": {"label": "拍背", "intimacy": 2, "default_duration_minutes": 1},
        "arm_grab": {"label": "抓手臂", "intimacy": 2, "default_duration_minutes": 2},
        "hug": {"label": "拥抱", "intimacy": 4, "default_duration_minutes": 3},
        "kiss_cheek": {"label": "脸颊吻", "intimacy": 4, "default_duration_minutes": 1},
        "kiss_lip": {"label": "唇吻", "intimacy": 5, "default_duration_minutes": 2},
        "lean_on": {"label": "倚靠", "intimacy": 3, "default_duration_minutes": 5},
        "massage": {"label": "按摩", "intimacy": 3, "default_duration_minutes": 15},
    },
    "body_parts": {
        "hand": "手", "shoulder": "肩", "back": "背", "arm": "手臂",
        "cheek": "脸颊", "lips": "唇", "chest": "胸",
    },
    "consent_rules": {
        "default": "deny",
        "intimacy_thresholds": {
            "stranger": 1, "acquaintance": 2, "friend": 3,
            "close_friend": 4, "intimate": 5,
        },
        "professional_exceptions": {
            "doctor": ["hand", "chest", "arm"],
            "physiotherapist": ["back", "shoulder", "arm"],
            "security": ["arm", "hand"],
        },
        "context_overrides": {
            "emergency": {"allow_any": True},
            "comforting": {"allow_intimacy_up_to": 4},
        },
    },
    "duration_limits": {"min_minutes": 0.1, "max_minutes": 120, "expire_quiet_minutes": 30},
    "sensory_labels": {
        "pressure": {"light": "轻", "medium": "适中", "firm": "紧"},
        "warmth": {"cool": "凉", "normal": "正常", "warm": "温热", "hot": "烫"},
        "pleasant": {
            "hug": "温暖踏实", "hand_hold": "手心微热",
            "pat_shoulder": "力道适度", "kiss_lip": "柔软湿润",
        },
        "unpleasant": {"arm_grab": "生硬", "massage": "轻微酸痛"},
    },
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_contact_config(force_reload: bool = False) -> Dict[str, Any]:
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

        cl = cfg.get("contact_types") or {}
        if isinstance(cl, dict):
            for ckey, cinfo in list(cl.items()):
                if not isinstance(cinfo, dict):
                    cl[ckey] = {"label": str(cinfo), "intimacy": 1, "default_duration_minutes": 1}
                    continue
                try:
                    cinfo["intimacy"] = max(0, min(5, int(cinfo.get("intimacy", 1))))
                except (TypeError, ValueError):
                    cinfo["intimacy"] = 1
                try:
                    cinfo["default_duration_minutes"] = max(0.1, float(cinfo.get("default_duration_minutes", 1)))
                except (TypeError, ValueError):
                    cinfo["default_duration_minutes"] = 1.0
            cfg["contact_types"] = cl

        dl = cfg.get("duration_limits") or {}
        try:
            dl["min_minutes"] = max(0.01, float(dl.get("min_minutes", 0.1)))
        except (TypeError, ValueError):
            dl["min_minutes"] = 0.1
        try:
            dl["max_minutes"] = max(dl["min_minutes"], float(dl.get("max_minutes", 120)))
        except (TypeError, ValueError):
            dl["max_minutes"] = 120.0
        cfg["duration_limits"] = dl

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
