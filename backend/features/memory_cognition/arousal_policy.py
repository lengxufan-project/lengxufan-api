"""情感调制加权遗忘函数。

用 arousal（唤醒度）+ salience（显著性）+ access（访问次数）+ importance（基础重要性）
四因子加权，结合指数衰减（按 age_hours / half_life 衰减），
计算一条记忆当前的「有效重要性」。值越高越不容易被降级到 archive。

所有权重和半衰时间均从 config 读取，本模块不硬编码阈值。
"""
from __future__ import annotations

import math
from typing import Any, Dict


def _clamp(value: Any, lo: float = 0.0, hi: float = 1.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return lo
    return max(lo, min(hi, number))


def compute_effective_importance(
    *,
    base_importance: float,
    arousal: float,
    salience: float,
    access_count: int,
    age_hours: float,
    weights: Dict[str, Any],
) -> float:
    """返回加权并衰减后的有效重要性（0.0 – 1.0）。

    参数 weights 需包含：
        - decay_half_life_hours (float)：指数衰减半衰时间
        - salience_weight (float)：显著性权重
        - arousal_weight (float)：唤醒度权重
        - access_weight (float)：访问次数权重
        - importance_weight (float)：基础重要性权重
        - min_effective_importance (float)：下限
    """
    decay_half_life = float(weights.get("decay_half_life_hours", 12.0))
    salience_w = float(weights.get("salience_weight", 0.4))
    arousal_w = float(weights.get("arousal_weight", 0.35))
    access_w = float(weights.get("access_weight", 0.15))
    importance_w = float(weights.get("importance_weight", 0.1))
    floor = float(weights.get("min_effective_importance", 0.05))

    base = _clamp(base_importance)
    arousal_v = _clamp(arousal)
    salience_v = _clamp(salience)
    access_v = _clamp(access_count / 10.0)  # 归一：10 次以上视为满

    # 加权合成一个「原始重要性」
    raw = (
        base * importance_w
        + arousal_v * arousal_w
        + salience_v * salience_w
        + access_v * access_w
    )
    # 权重重归一，保证输出合理落在 [0, 1]
    total_w = importance_w + arousal_w + salience_w + access_w
    if total_w > 0:
        raw = raw / total_w
    raw = _clamp(raw)

    # 指数时间衰减
    if decay_half_life > 0 and age_hours >= 0:
        decay = math.exp(-math.log(2.0) * age_hours / decay_half_life)
        raw = raw * decay

    return max(floor, _clamp(raw))
