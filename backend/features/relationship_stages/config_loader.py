"""relationship_stages 配置加载（paths.CONFIG_DIR / relationship_stages.json）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "relationship_stages.json")

_DEFAULT_STAGES: List[Dict[str, Any]] = [
    {"key": "stranger", "label": "陌生人", "order": 0, "intimacy_range": [0, 4], "trust_range": [0, 4],
     "allowed_behaviors": ["greet", "small_talk"], "forbidden_behaviors": ["hug", "kiss", "confession"],
     "attitude_hint": "初次认识，保持礼貌距离"},
    {"key": "acquaintance", "label": "认识", "order": 1, "intimacy_range": [5, 14], "trust_range": [5, 14],
     "allowed_behaviors": ["greet", "small_talk", "professional_contact"],
     "forbidden_behaviors": ["kiss", "confession"], "attitude_hint": "有过交集，但仍客气"},
    {"key": "friend", "label": "朋友", "order": 2, "intimacy_range": [15, 29], "trust_range": [15, 29],
     "allowed_behaviors": ["greet", "small_talk", "professional_contact", "gift", "hand_hold"],
     "forbidden_behaviors": ["kiss", "confession"], "attitude_hint": "可以放松相处"},
    {"key": "close_friend", "label": "密友", "order": 3, "intimacy_range": [30, 49], "trust_range": [30, 49],
     "allowed_behaviors": ["greet", "small_talk", "professional_contact", "gift", "hand_hold", "hug"],
     "forbidden_behaviors": ["kiss", "confession"], "attitude_hint": "彼此信任，可以放松"},
    {"key": "ambiguous", "label": "暧昧", "order": 4, "intimacy_range": [50, 64], "trust_range": [50, 64],
     "allowed_behaviors": ["greet", "small_talk", "gift", "hand_hold", "hug", "kiss"],
     "forbidden_behaviors": ["proposal", "marriage"], "attitude_hint": "气氛微妙，彼此试探"},
    {"key": "lover", "label": "恋人", "order": 5, "intimacy_range": [65, 84], "trust_range": [65, 84],
     "allowed_behaviors": ["greet", "small_talk", "gift", "hand_hold", "hug", "kiss", "confession"],
     "forbidden_behaviors": ["proposal", "marriage"], "attitude_hint": "关系明确，亲密自然"},
    {"key": "engaged", "label": "订婚", "order": 6, "intimacy_range": [85, 94], "trust_range": [85, 94],
     "allowed_behaviors": ["greet", "small_talk", "gift", "hand_hold", "hug", "kiss", "confession", "proposal"],
     "forbidden_behaviors": ["marriage"], "attitude_hint": "已订婚"},
    {"key": "married", "label": "已婚", "order": 7, "intimacy_range": [95, 99], "trust_range": [95, 99],
     "allowed_behaviors": ["greet", "small_talk", "gift", "hand_hold", "hug", "kiss", "confession", "proposal", "marriage"],
     "forbidden_behaviors": [], "attitude_hint": "夫妻关系"},
    {"key": "spouse", "label": "夫妻", "order": 8, "intimacy_range": [100, 100], "trust_range": [100, 100],
     "allowed_behaviors": ["greet", "small_talk", "gift", "hand_hold", "hug", "kiss", "confession", "proposal", "marriage", "sleep_together"],
     "forbidden_behaviors": [], "attitude_hint": "长期伴侣"},
]

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "stages": _DEFAULT_STAGES,
    "intimacy_rules": {
        "max_delta_per_turn": 3,
        "hysteresis_buffer": 5,
        "initial_intimacy": 0,
        "initial_trust": 0,
        "activity_bonus": {},
        "negative_events": {},
    },
    "behavior_to_intimacy_delta": {},
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_relationship_config(force_reload: bool = False) -> Dict[str, Any]:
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

        # stages 校验：必须有 key + order + intimacy_range
        stages = cfg.get("stages")
        if not isinstance(stages, list) or not stages:
            cfg["stages"] = list(_DEFAULT_STAGES)
        else:
            cleaned: List[Dict[str, Any]] = []
            order_set = set()
            for i, s in enumerate(stages):
                if not isinstance(s, dict):
                    continue
                key = str(s.get("key") or "").strip()
                if not key:
                    continue
                try:
                    order = int(s.get("order", i))
                except (TypeError, ValueError):
                    order = i
                order_set.add(order)
                ir = s.get("intimacy_range")
                tr = s.get("trust_range")
                if not (isinstance(ir, list) and len(ir) == 2):
                    ir = [0, 100]
                if not (isinstance(tr, list) and len(tr) == 2):
                    tr = [0, 100]
                cleaned.append({
                    "key": key,
                    "label": str(s.get("label") or key),
                    "order": order,
                    "intimacy_range": [int(ir[0]), int(ir[1])],
                    "trust_range": [int(tr[0]), int(tr[1])],
                    "allowed_behaviors": list(s.get("allowed_behaviors") or []),
                    "forbidden_behaviors": list(s.get("forbidden_behaviors") or []),
                    "attitude_hint": str(s.get("attitude_hint") or ""),
                })
            # 按 order 排序
            cleaned.sort(key=lambda s: s["order"])
            cfg["stages"] = cleaned

        rules = cfg.get("intimacy_rules") or {}
        try:
            rules["max_delta_per_turn"] = max(1, min(20, int(rules.get("max_delta_per_turn", 3))))
        except (TypeError, ValueError):
            rules["max_delta_per_turn"] = 3
        try:
            rules["hysteresis_buffer"] = max(0, min(20, int(rules.get("hysteresis_buffer", 5))))
        except (TypeError, ValueError):
            rules["hysteresis_buffer"] = 5
        try:
            rules["initial_intimacy"] = max(0, min(100, int(rules.get("initial_intimacy", 0))))
        except (TypeError, ValueError):
            rules["initial_intimacy"] = 0
        try:
            rules["initial_trust"] = max(0, min(100, int(rules.get("initial_trust", 0))))
        except (TypeError, ValueError):
            rules["initial_trust"] = 0
        cfg["intimacy_rules"] = rules

        b2d = cfg.get("behavior_to_intimacy_delta") or {}
        if isinstance(b2d, dict):
            cfg["behavior_to_intimacy_delta"] = {str(k): int(v) for k, v in b2d.items()}

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def get_stage_by_key(key: str, cfg: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    cfg = cfg or load_relationship_config()
    key = str(key or "").strip()
    for s in cfg.get("stages", []):
        if s["key"] == key:
            return dict(s)
    return None


def find_stage_for_value(value: float, field: str = "intimacy", cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """根据 intimacy 或 trust 值找所属 stage（order 递增方向，取第一个 range 包含的）。"""
    cfg = cfg or load_relationship_config()
    v = int(value)
    for s in cfg.get("stages", []):
        rng = s.get("intimacy_range") if field == "intimacy" else s.get("trust_range", s.get("intimacy_range"))
        lo, hi = int(rng[0]), int(rng[1])
        if lo <= v <= hi:
            return dict(s)
    # 兜底：取最低 stage
    stages = cfg.get("stages", [])
    return dict(stages[0]) if stages else {}


def reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
