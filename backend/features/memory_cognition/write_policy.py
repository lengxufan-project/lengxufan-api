"""写入端 arousal / salience 信号注入（阶段 1.5）。

纯函数，不调外部、不扫关键词列表。hostility 信号的唯一真相来自 orchestrator
提前调用的 hostility_delta(message, scene) 结果；本模块只负责按权重合成 arousal，
并结合 beliefs / mainline / location 计算 salience。

所有权重全部从 backend/config/memory_cognition.json 的 write_policy section 读取。
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping, Optional


def _clamp(value: Any, lo: float = 0.0, hi: float = 1.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return lo
    return max(lo, min(hi, number))


def _safe_section(cfg: Optional[Mapping[str, Any]], *keys: str) -> Dict[str, Any]:
    """沿 key 链安全下钻，任一层缺失返回空 dict。"""
    node: Any = cfg or {}
    for key in keys:
        if not isinstance(node, Mapping):
            return {}
        node = node.get(key)
    return dict(node or {}) if isinstance(node, Mapping) else {}


def _count_punctuation_density(text: str) -> float:
    """'! ！ ? ？' 等强情绪标点占字符密度，clamp 到 [0, 1]。"""
    if not text:
        return 0.0
    total = len(text)
    excited = len(re.findall(r"[!？?！]", text))
    return _clamp(excited / max(1, total / 10.0))  # 以每 10 字标点数归一


def _saturate_linear(raw: float, saturation: float) -> float:
    """线性饱和：raw / (saturation + raw)，映射到 [0, 1)。"""
    saturation = max(0.1, float(saturation))
    raw = max(0.0, float(raw))
    return raw / (saturation + raw)


def compute_memory_signal(
    *,
    message: str,
    reply: str = "",
    active_beliefs: Optional[Iterable[Mapping[str, Any]]] = None,
    mainline_status: str = "idle",
    location: str = "",
    hostility_delta: int = 0,
    hostility_signals: Optional[Iterable[str]] = None,
    config: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """确定性算出一条记忆写入对应的 arousal 与 salience。

    不做任何关键词扫描；hostility 信号由调用方（orchestrator）从其既有关键词表
    计算好后透传进来，本模块只负责加权合成。

    返回:
        {
            "arousal": float,          # 0–1
            "salience": float,         # 0–1
            "signals": {               # 写入 trace 的摘要
                "hostility_sat": ...,
                "belief_ratio": ...,
                "punct_density": ...,
                "mainline_active": ...,
                "identity_touched": ...,
                "location_touched": ...,
            },
        }
    """
    cfg = dict(config or {})
    wp = _safe_section(cfg, "write_policy")
    a_weights = wp.get("arousal_weights", {})
    s_weights = wp.get("salience_weights", {})

    # ---- arousal ----
    hostility_weight = float(a_weights.get("hostility_weight", 0.5))
    belief_weight = float(a_weights.get("belief_intensity_weight", 0.25))
    punct_weight = float(a_weights.get("length_punctuation_weight", 0.15))
    floor_weight = float(a_weights.get("generic_floor_weight", 0.1))

    h_delta_sat = float(wp.get("hostility_delta_saturation", 6))
    h_signals_sat = float(wp.get("hostility_signals_saturation", 3))
    belief_conf_threshold = float(wp.get("belief_confidence_threshold", 0.8))

    # hostility：delta 取绝对值 + signals 个数，两者各自饱和后平均
    delta_sat = _saturate_linear(abs(int(hostility_delta or 0)), h_delta_sat)
    signals_count = len(list(hostility_signals or []))
    signals_sat = _saturate_linear(signals_count, h_signals_sat)
    hostility_signal = (delta_sat + signals_sat) / 2.0

    # belief：高置信 belief 比例
    beliefs_list = list(active_beliefs or [])
    if beliefs_list:
        high_conf_count = sum(
            1 for b in beliefs_list
            if _clamp(b.get("confidence", 0)) >= belief_conf_threshold
        )
        belief_signal = high_conf_count / len(beliefs_list)
    else:
        belief_signal = 0.0

    # punctuation：只看 message + reply 的强情绪标点密度
    punct_signal = _count_punctuation_density(f"{message} {reply}")

    arousal_raw = (
        hostility_signal * hostility_weight
        + belief_signal * belief_weight
        + punct_signal * punct_weight
        + 0.3 * floor_weight
    )
    arousal = _clamp(arousal_raw)

    # ---- salience ----
    mainline_w = float(s_weights.get("mainline_active_weight", 0.4))
    identity_w = float(s_weights.get("identity_touched_weight", 0.3))
    location_w = float(s_weights.get("location_relevance_weight", 0.2))
    s_floor_w = float(s_weights.get("generic_floor_weight", 0.1))

    mainline_signal = 0.6 if str(mainline_status or "") == "active" else 0.1

    # identity：高置信 identity_claim 的 value 出现在 message/reply 中
    identity_touched = False
    for b in beliefs_list:
        if str(b.get("predicate") or "") != "identity_claim":
            continue
        if _clamp(b.get("confidence", 0)) < belief_conf_threshold:
            continue
        claim_value = str(b.get("value") or "").strip()
        if not claim_value:
            continue
        if claim_value in message or claim_value in reply:
            identity_touched = True
            break
    identity_signal = 0.7 if identity_touched else 0.1

    # location：location 关键词出现在 message 中（不硬编码 danger 列表，只做简单出现检测）
    location_touched = bool(location and str(location) in message)
    location_signal = 0.6 if location_touched else 0.2

    salience_raw = (
        mainline_signal * mainline_w
        + identity_signal * identity_w
        + location_signal * location_w
        + 0.3 * s_floor_w
    )
    salience = _clamp(salience_raw)

    signals_summary = {
        "hostility_delta": int(hostility_delta or 0),
        "hostility_signals_count": signals_count,
        "hostility_sat": round(hostility_signal, 3),
        "belief_ratio": round(belief_signal, 3),
        "punct_density": round(punct_signal, 3),
        "mainline_active": bool(str(mainline_status or "") == "active"),
        "identity_touched": identity_touched,
        "location_touched": location_touched,
    }

    return {
        "arousal": arousal,
        "salience": salience,
        "signals": signals_summary,
    }
