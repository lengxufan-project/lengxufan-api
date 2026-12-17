"""hostility（敌意/杀意）近似值 —— 从 orchestrator.py 拆出。

可解释的规则近似，不是情绪模型。
前端 `[ 紧急脱离 ]` 按钮只在 hostility > 80 时出现。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from features import get_constants as _load_hostility_constants  # hostility 词表 loader

DEFAULT_HOSTILITY = 20
HOSTILITY_MIN = 0
HOSTILITY_MAX = 100
HOSTILITY_TURN_UP_CAP = 18

# 攻击性词汇 / 缓和词汇 / 胁迫句式 / 场景危险词 —— 外置到 backend/config/hostility_words.json，
# 通过 features 里的轻量 loader 统一加载；文件缺失或损坏时自动回退内置默认。
# 为保证 hostility_delta 行为与现有测试完全一致，下面四个 tuple 的值必须与 JSON 里的顺序相同。
_HOSTILITY_CFG = _load_hostility_constants()
HOSTILITY_HOSTILE_WORDS = _HOSTILITY_CFG["HOSTILITY_HOSTILE_WORDS"]
HOSTILITY_CALM_WORDS = _HOSTILITY_CFG["HOSTILITY_CALM_WORDS"]
HOSTILITY_COERCIVE_PATTERNS = _HOSTILITY_CFG["HOSTILITY_COERCIVE_PATTERNS"]
HOSTILITY_DANGER_WORDS = _HOSTILITY_CFG["HOSTILITY_DANGER_WORDS"]
HOSTILITY_SCORES = _HOSTILITY_CFG["HOSTILITY_SCORES"]
HOSTILITY_TURN_DOWN_CAP = _HOSTILITY_CFG["HOSTILITY_TURN_DOWN_CAP"]


def _clamp_hostility(value: Any) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return DEFAULT_HOSTILITY
    return max(HOSTILITY_MIN, min(HOSTILITY_MAX, number))


def hostility_view(view: Mapping[str, Any]) -> Dict[str, Any]:
    """公开视图 + hostility；旧实体缺字段时补默认低值（不写库）。"""
    payload = dict(view)
    attrs = dict(payload.get("public_attributes") or {})
    attrs["hostility"] = _clamp_hostility(attrs.get("hostility"))
    payload["public_attributes"] = attrs
    return payload


def hostility_delta(message: str, scene: Optional[Mapping[str, Any]] = None) -> Tuple[int, List[str]]:
    """可解释的敌意变化量。只返回 (delta, signals)，不直接改实体。"""
    text = str(message or "")
    scene = dict(scene or {})
    signals: List[str] = []
    delta = 0

    hostile_hits = sum(text.count(word) for word in HOSTILITY_HOSTILE_WORDS)
    if hostile_hits:
        delta += min(hostile_hits * 4, 12)
        signals.append(f"攻击性词汇×{hostile_hits}")

    coercive_hits = sum(text.count(word) for word in HOSTILITY_COERCIVE_PATTERNS)
    if coercive_hits:
        delta += min(coercive_hits * 3, 6)
        signals.append(f"胁迫句式×{coercive_hits}")

    calm_hits = sum(text.count(word) for word in HOSTILITY_CALM_WORDS)
    if calm_hits:
        delta -= min(calm_hits * 3, 9)
        signals.append(f"缓和词汇×{calm_hits}")

    location = str(scene.get("location") or "")
    if any(word in location for word in HOSTILITY_DANGER_WORDS):
        delta += 2
        signals.append(f"场景危险:{location}")
    if str(scene.get("mainline_status") or "") == "active":
        delta += 1
        signals.append("主线进行中")

    delta = max(-HOSTILITY_TURN_DOWN_CAP, min(HOSTILITY_TURN_UP_CAP, delta))
    return delta, signals
