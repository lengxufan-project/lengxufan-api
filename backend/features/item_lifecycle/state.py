"""物品生命周期的状态/默认值/公开描述纯函数。"""
from __future__ import annotations

import random
from typing import Any, Dict, Iterable, Mapping, Optional


LIFECYCLE_STATES = frozenset({"intact", "worn", "broken", "depleted"})


def default_lifecycle_meta(
    *,
    durability: Optional[int] = None,
    multiplier: Optional[float] = None,
    now_narrative: Optional[str] = None,
) -> Dict[str, Any]:
    """新建物品的默认 lifecycle metadata；调用方可传初始 durability。"""
    return {
        "age_days": 0.0,
        "durability": int(durability) if durability is not None else 100,
        "state": "intact",
        "last_aged_at": now_narrative,       # None = 首次衰减时才会真正推进
        "last_usage_minutes": 0,
        "degradation_log": [],
        "multiplier": float(multiplier) if multiplier is not None else 1.0,
    }


def merge_lifecycle_meta(
    existing: Optional[Mapping[str, Any]],
    *,
    entity_type: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    now_narrative: Optional[str] = None,
) -> Dict[str, Any]:
    """补齐缺失字段，不覆盖已有值；per_type_defaults 只在首次创建时生效。

    目的：旧 entities.json 里完全没有 item_lifecycle 的实体也能被安全加载。
    """
    existing_meta: Dict[str, Any] = dict(existing or {})
    if existing_meta:
        # 已有 meta：只补缺失键，不破坏现有值
        defaults = default_lifecycle_meta(now_narrative=existing_meta.get("last_aged_at"))
        for key, value in defaults.items():
            existing_meta.setdefault(key, value)
        return existing_meta

    # 首次创建：按类型取 durability / multiplier
    per_type = {}
    if config is not None:
        per_type = dict(config.get("per_type_defaults") or {})
    default_for_type = {}
    if entity_type and entity_type in per_type:
        default_for_type = dict(per_type[entity_type])
    return default_lifecycle_meta(
        durability=default_for_type.get("durability"),
        multiplier=default_for_type.get("multiplier"),
        now_narrative=now_narrative,
    )


def state_from_durability(
    durability: float,
    thresholds: Mapping[str, float],
) -> str:
    """给定 durability 数值和阈值 dict（worn_at / broken_at / depleted_at），返回状态字符串。"""
    thresholds = dict(thresholds or {})
    worn_at = float(thresholds.get("worn_at", 30))
    broken_at = float(thresholds.get("broken_at", 10))
    depleted_at = float(thresholds.get("depleted_at", 0))

    if durability <= depleted_at:
        return "depleted"
    if durability <= broken_at:
        return "broken"
    if durability <= worn_at:
        return "worn"
    return "intact"


def condition_desc_for(state: str, config: Optional[Mapping[str, Any]] = None) -> str:
    """把状态字符串映射为一条公开可观测的描述文案。"""
    state = str(state or "intact")
    cmap = {}
    if config is not None:
        cmap = dict(config.get("condition_desc_map") or {})
    candidates = list(cmap.get(state, []))
    if candidates:
        # 确定性随机（按 state hash 取一个），避免同一状态每次文案完全一样
        idx = hash(state) % len(candidates)
        return candidates[idx]
    return "完好"
