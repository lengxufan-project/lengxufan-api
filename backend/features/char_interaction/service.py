"""char_interaction 服务 —— 评分后分发到 relationship_stages 与 drives。

apply_interaction 只做读取→计算→分发：
- 调 scorer.score_interaction 得分；
- 有效交互 → relationship_stages.advance_intimacy_from_behavior（带 delta/trust_delta 覆盖）；
- drives.apply_satisfaction 对 char_a（speaker）与 char_b（target，若双向）应用 connection_satisfaction；
- 不新增事件类型；阶段变化复用 relationship_stage_changed，驱动阈值跨越复用 drive_state_changed。
"""
from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

from features.char_interaction.config_loader import load_char_interaction_config
from features.char_interaction.scorer import score_interaction


def _summary(sc: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "signals_hit": list(sc.get("signals_hit", []) or []),
        "dominant": str(sc.get("dominant", "")),
        "intimacy_delta": int(sc.get("intimacy_delta", 0)),
        "trust_delta": float(sc.get("trust_delta", 0)),
        "connection_satisfaction": float(sc.get("connection_satisfaction", 0)),
        "conflict": bool(sc.get("conflict", False)),
        "score": float(sc.get("score", 0)),
    }


def apply_interaction(
    char_a: str,
    char_b: str,
    speaker_msg: str,
    target_reply: str,
    *,
    data_dir: Optional[str],
    events_service: Optional[Any] = None,
    turn: int = 0,
    memory_service: Optional[Any] = None,
    cfg: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """char_a=speaker, char_b=target。返回 trace 用 summary。"""
    from features.drives.service import apply_satisfaction
    from features.relationship_stages.service import (
        advance_intimacy_from_behavior,
        get_stage,
    )

    cfg = cfg or load_char_interaction_config()
    if not bool(cfg.get("enabled", True)):
        return {"applied": False, "reason": "disabled", **_summary({})}

    a = str(char_a or "").strip()
    b = str(char_b or "").strip()
    if not a or not b or a == b:
        return {"applied": False, "reason": "invalid_pair", **_summary({})}

    # pair 对称（store._pair_id 排序），(char_b, char_a) 与 (char_a, char_b) 同 pair
    stage_snap = get_stage(b, a, data_dir=data_dir)
    current_stage = str(stage_snap.get("stage") or "stranger")

    sc = score_interaction(speaker_msg, target_reply, current_stage, cfg=cfg)
    min_score = float(cfg.get("min_signal_score", 0.5))
    if float(sc.get("score", 0)) < min_score:
        return {"applied": False, "reason": "below_threshold", **_summary(sc)}

    dominant = str(sc.get("dominant") or "")
    reason = f"char_interaction:{dominant}"

    rel_result = advance_intimacy_from_behavior(
        b, a,
        behavior=f"char_interaction_{dominant}",
        delta=int(sc.get("intimacy_delta", 0)),
        trust_delta=float(sc.get("trust_delta", 0)),
        reason=reason,
        event_id="",
        data_dir=data_dir,
        events_service=events_service,
        memory_service=memory_service,
    )
    stage_changed = bool(rel_result.get("changed"))
    # to_stage 取实际持久化的阶段（hysteresis 生效后），而非 adjust_intimacy 返回的
    # 预滞后 target —— 后者在持平时会指向新阶段但 changed=False，会让 trace 自相矛盾。
    pair = rel_result.get("pair") if isinstance(rel_result.get("pair"), dict) else {}
    actual_stage = pair.get("stage")

    conn = float(sc.get("connection_satisfaction", 0))
    bidir = bool(cfg.get("bidirectional_satisfaction", True))
    event_key = f"char_interaction_{dominant}"

    sat_a = apply_satisfaction(
        entity_id=a, event_key=event_key, direct_deltas={"connection": conn},
        turn=int(turn), events_service=events_service, data_dir=data_dir,
    )
    sat_b: Dict[str, Any] = {}
    if bidir:
        sat_b = apply_satisfaction(
            entity_id=b, event_key=event_key, direct_deltas={"connection": conn},
            turn=int(turn), events_service=events_service, data_dir=data_dir,
        )

    summary = _summary(sc)
    summary.update({
        "applied": True,
        "stage_changed": stage_changed,
        "from_stage": rel_result.get("from_stage"),
        "to_stage": actual_stage,
        "intimacy_delta_applied": rel_result.get("intimacy_delta_applied"),
        "drives_applied": {
            "char_a": (sat_a or {}).get("applied", {}),
            "char_b": (sat_b or {}).get("applied", {}),
        },
    })
    return summary
