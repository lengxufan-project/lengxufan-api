"""body_state 配置加载（paths.CONFIG_DIR / body_presets.json）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "body_presets.json")
_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "body_parts": [
        "头", "颈", "左肩", "右肩", "胸", "腹",
        "左臂", "右臂", "左腿", "右腿", "全身",
    ],
    "hr_range": {"resting": [60, 75], "normal": [75, 95], "elevated": [95, 120], "stress": [120, 160]},
    "temp_range": {"normal": [36.0, 37.3], "warm": [37.3, 38.0], "fever": [38.0, 40.0]},
    "breathing_range": {"calm": [12, 16], "normal": [16, 22], "shallow": [22, 30], "rapid": [30, 50]},
    "pain_levels": {"minimal": [0, 1], "mild": [2, 3], "moderate": [4, 5], "severe": [6, 8], "unbearable": [9, 10]},
    "recovery": {"fatigue_per_hour": 8, "pain_decay_per_hour": 12, "injury_decay_per_turn": 2},
    "event_effects": {
        "injury": {"pain_delta": 5, "injury_severity": 4},
        "severe_injury": {"pain_delta": 8, "injury_severity": 7},
        "running": {"hr_delta": 35, "breathing_delta": 12, "fatigue_delta": 25},
        "startled": {"hr_delta": 25, "breathing_delta": 8, "awareness": "alert"},
        "cold_weather": {"hr_delta": 8, "temp_delta": -0.8, "awareness": "cold"},
        "hot_weather": {"hr_delta": 6, "temp_delta": 1.0, "sweat": "yes", "fatigue_delta": 8},
        "resting": {"hr_delta": -20, "breathing_delta": -4, "fatigue_delta": -12},
    },
    "weather_awareness_hints": {"阴天": "旧伤发紧", "雨天": "关节酸痛", "高温": "容易出汗、体力消耗快", "寒冷": "体温偏低、动作迟缓"},
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_body_config(force_reload: bool = False) -> Dict[str, Any]:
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
        parts = cfg.get("body_parts")
        if isinstance(parts, list) and parts:
            cfg["body_parts"] = [str(p).strip() for p in parts if str(p).strip()] or list(_DEFAULT_CONFIG["body_parts"])
        else:
            cfg["body_parts"] = list(_DEFAULT_CONFIG["body_parts"])

        rec = cfg.get("recovery") or {}
        try:
            rec["fatigue_per_hour"] = max(0, min(30, float(rec.get("fatigue_per_hour", 8))))
        except (TypeError, ValueError):
            rec["fatigue_per_hour"] = 8
        try:
            rec["pain_decay_per_hour"] = max(0, min(30, float(rec.get("pain_decay_per_hour", 12))))
        except (TypeError, ValueError):
            rec["pain_decay_per_hour"] = 12
        try:
            rec["injury_decay_per_turn"] = max(0, min(10, float(rec.get("injury_decay_per_turn", 2))))
        except (TypeError, ValueError):
            rec["injury_decay_per_turn"] = 2
        cfg["recovery"] = rec

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
