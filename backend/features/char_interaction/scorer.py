"""char_interaction 评分器 —— 对 speaker_msg + target_reply 扫描交互信号。

规则（Phase 10D）：
- 对 speaker_msg 与 target_reply 分别扫描 signals，合并去重（按信号类型）；
- 只在当前 stage 满足 requires_stage_min 时计入（conflict 无 stage 门槛）；
- conflict 信号命中即直接返回 conflict=True，其它信号不叠加；
- score 为命中信号类型数之和，低于 min_signal_score 视为无显著交互；
- max_delta_per_turn / hysteresis 不在此处理，由 relationship_stages.adjust_intimacy 负责。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

from features.char_interaction.config_loader import load_char_interaction_config
from features.relationship_stages.config_loader import (
    get_stage_by_key,
    load_relationship_config,
)


def _hits(sig: Mapping[str, Any], text: str) -> bool:
    for kw in sig.get("keywords") or []:
        kw_s = str(kw).strip()
        if kw_s and kw_s in text:
            return True
    return False


def _stage_order(stage_key: str, rel_cfg: Mapping[str, Any]) -> int:
    s = get_stage_by_key(str(stage_key or "").strip(), rel_cfg)
    return int((s or {}).get("order", 0)) if s else 0


def score_interaction(
    speaker_msg: str,
    target_reply: str,
    current_stage: str,
    *,
    cfg: Mapping[str, Any] | None = None,
    rel_cfg: Mapping[str, Any] | None = None,
) -> Dict[str, Any]:
    """返回 {signals_hit, intimacy_delta, trust_delta, connection_satisfaction, conflict, score, dominant}."""
    cfg = cfg or load_char_interaction_config()
    rel_cfg = rel_cfg or load_relationship_config()
    signals = cfg.get("interaction_signals") or {}
    text = f"{speaker_msg or ''}\n{target_reply or ''}"

    conflict_sig = signals.get("conflict")
    if conflict_sig and _hits(conflict_sig, text):
        return {
            "signals_hit": ["conflict"],
            "intimacy_delta": int(conflict_sig.get("intimacy_delta", 0)),
            "trust_delta": float(conflict_sig.get("trust_delta", 0)),
            "connection_satisfaction": float(conflict_sig.get("connection_satisfaction", 0)),
            "conflict": True,
            "score": 1.0,
            "dominant": "conflict",
        }

    cur_order = _stage_order(current_stage, rel_cfg)
    hits: List[tuple] = []
    for sig_key, sig in signals.items():
        if sig_key == "conflict":
            continue
        if not isinstance(sig, Mapping) or not _hits(sig, text):
            continue
        req = str(sig.get("requires_stage_min") or "").strip()
        if req and cur_order < _stage_order(req, rel_cfg):
            continue
        hits.append((str(sig_key), sig))

    if not hits:
        return {
            "signals_hit": [],
            "intimacy_delta": 0,
            "trust_delta": 0.0,
            "connection_satisfaction": 0.0,
            "conflict": False,
            "score": 0.0,
            "dominant": "",
        }

    dominant = max(hits, key=lambda kv: int(kv[1].get("intimacy_delta", 0)))[0]
    return {
        "signals_hit": [k for k, _ in hits],
        "intimacy_delta": int(sum(int(s.get("intimacy_delta", 0)) for _, s in hits)),
        "trust_delta": float(sum(float(s.get("trust_delta", 0)) for _, s in hits)),
        "connection_satisfaction": float(sum(float(s.get("connection_satisfaction", 0)) for _, s in hits)),
        "conflict": False,
        "score": float(len(hits)),
        "dominant": dominant,
    }
