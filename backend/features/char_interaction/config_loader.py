"""char_interaction 配置加载 —— 读 paths.CONFIG_DIR / char_interaction.json。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "char_interaction.json")
_cache: Dict[str, Any] | None = None

_DEFAULT_CFG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "min_signal_score": 0.5,
    "bidirectional_satisfaction": True,
    "interaction_signals": {
        "friendly": {
            "keywords": ["你好", "最近怎么样", "在吗", "聊聊"],
            "intimacy_delta": 1, "trust_delta": 0.5, "connection_satisfaction": 3,
            "requires_stage_min": None, "conflict": False,
        },
        "sharing": {
            "keywords": ["听说", "我发现", "告诉你"],
            "intimacy_delta": 2, "trust_delta": 1, "connection_satisfaction": 4,
            "requires_stage_min": None, "conflict": False,
        },
        "helping": {
            "keywords": ["一起去", "我帮你", "吃饭吧"],
            "intimacy_delta": 2, "trust_delta": 1.5, "connection_satisfaction": 5,
            "requires_stage_min": "acquaintance", "conflict": False,
        },
        "intimate": {
            "keywords": ["想你", "抱抱", "靠近"],
            "intimacy_delta": 3, "trust_delta": 2, "connection_satisfaction": 6,
            "requires_stage_min": "close_friend", "conflict": False,
        },
        "conflict": {
            "keywords": ["别烦我", "闭嘴", "讨厌你"],
            "intimacy_delta": -2, "trust_delta": -1, "connection_satisfaction": -2,
            "requires_stage_min": None, "conflict": True,
        },
    },
}


def _coerce_signal(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    kws = raw.get("keywords")
    if not isinstance(kws, list):
        kws = []
    return {
        "keywords": [str(k) for k in kws if str(k).strip()],
        "intimacy_delta": int(raw.get("intimacy_delta", 0)),
        "trust_delta": float(raw.get("trust_delta", 0)),
        "connection_satisfaction": float(raw.get("connection_satisfaction", 0)),
        "requires_stage_min": (str(raw["requires_stage_min"]).strip() or None)
        if raw.get("requires_stage_min") else None,
        "conflict": bool(raw.get("conflict", False)),
    }


def load_char_interaction_config(force_reload: bool = False) -> Dict[str, Any]:
    global _cache
    if not force_reload and _cache is not None:
        return dict(_cache)

    cfg: Dict[str, Any] = {
        "version": 1,
        "enabled": True,
        "min_signal_score": 0.5,
        "bidirectional_satisfaction": True,
        "interaction_signals": {},
    }
    if os.path.isfile(_CONFIG_PATH):
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                cfg["version"] = data.get("version", 1)
                cfg["enabled"] = bool(data.get("enabled", True))
                cfg["min_signal_score"] = float(data.get("min_signal_score", 0.5))
                cfg["bidirectional_satisfaction"] = bool(data.get("bidirectional_satisfaction", True))
                sigs = data.get("interaction_signals") or {}
                if isinstance(sigs, dict):
                    cfg["interaction_signals"] = {
                        str(k): _coerce_signal(v) for k, v in sigs.items()
                    }
        except (OSError, json.JSONDecodeError):
            pass

    if not cfg["interaction_signals"]:
        # 兜底：用内置默认，保证功能可用
        cfg["interaction_signals"] = {
            k: _coerce_signal(v) for k, v in _DEFAULT_CFG["interaction_signals"].items()
        }

    _cache = cfg
    return dict(cfg)


def reload_char_interaction_config() -> Dict[str, Any]:
    global _cache
    _cache = None
    return load_char_interaction_config()
