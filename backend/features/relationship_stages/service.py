"""relationship_stages 薄服务层 —— get_stage / adjust_intimacy / is_behavior_allowed。"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Mapping, Optional

from features.relationship_stages.config_loader import (
    find_stage_for_value,
    get_stage_by_key,
    load_relationship_config,
)
from features.relationship_stages.store import RelationshipStageStore


def _get_store(data_dir: Optional[str] = None) -> RelationshipStageStore:
    return RelationshipStageStore(data_dir=data_dir)


def get_stage(
    char_entity_id: str,
    user_entity_id: str,
    *,
    data_dir: Optional[str] = None,
    store: Optional[RelationshipStageStore] = None,
    cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """返回 pair 的完整关系快照，语义化，不含原始数字暴露给外部 prompt。"""
    cfg = cfg or load_relationship_config()
    store = store or _get_store(data_dir)
    rules = cfg.get("intimacy_rules") or {}

    pair = store.get_pair(char_entity_id, user_entity_id)
    if pair is None:
        # 缺省返回 stranger，不自动写盘
        default_stage = get_stage_by_key("stranger", cfg) or {}
        return {
            "pair_id": store._pair_id(char_entity_id, user_entity_id),
            "stage": default_stage.get("key", "stranger"),
            "label": default_stage.get("label", "陌生人"),
            "intimacy": rules.get("initial_intimacy", 0),
            "trust": rules.get("initial_trust", 0),
            "allowed_behaviors": list(default_stage.get("allowed_behaviors") or []),
            "forbidden_behaviors": list(default_stage.get("forbidden_behaviors") or []),
            "attitude_hint": default_stage.get("attitude_hint", ""),
            "persisted": False,
        }

    current_stage = get_stage_by_key(str(pair.get("stage") or "stranger"), cfg) or {}
    return {
        "pair_id": pair["pair_id"],
        "stage": current_stage.get("key", "stranger"),
        "label": current_stage.get("label", pair.get("stage")),
        "intimacy": int(pair.get("intimacy", 0)),
        "trust": int(pair.get("trust", 0)),
        "allowed_behaviors": list(current_stage.get("allowed_behaviors") or []),
        "forbidden_behaviors": list(current_stage.get("forbidden_behaviors") or []),
        "attitude_hint": current_stage.get("attitude_hint", ""),
        "persisted": True,
    }


def adjust_intimacy(
    char_entity_id: str,
    user_entity_id: str,
    *,
    delta: int,
    trust_delta: Optional[float] = None,
    reason: str = "",
    event_id: str = "",
    data_dir: Optional[str] = None,
    store: Optional[RelationshipStageStore] = None,
    cfg: Optional[Dict[str, Any]] = None,
    events_service: Optional[Any] = None,
    memory_service: Optional[Any] = None,
) -> Dict[str, Any]:
    """调整 intimacy 并处理跨阶段切换（hysteresis_buffer）。

    返回 {pair, changed: bool, from_stage, to_stage, event_appended, memory_written}。
    """
    cfg = cfg or load_relationship_config()
    store = store or _get_store(data_dir)
    rules = cfg.get("intimacy_rules") or {}
    max_delta = int(rules.get("max_delta_per_turn", 3))
    hysteresis = int(rules.get("hysteresis_buffer", 5))

    # 1) 创建/获取 pair
    pair = store.get_pair(char_entity_id, user_entity_id)
    if pair is None:
        pair = store.create_default_pair(
            char_entity_id, user_entity_id,
            initial_stage="stranger",
            initial_intimacy=int(rules.get("initial_intimacy", 0)),
            initial_trust=int(rules.get("initial_trust", 0)),
            cfg=cfg,
        )

    # 2) clamp delta
    d = int(delta)
    if d > max_delta:
        d = max_delta
    elif d < -max_delta:
        d = -max_delta

    old_intimacy = int(pair.get("intimacy", 0))
    new_intimacy = max(0, min(100, old_intimacy + d))
    pair["intimacy"] = new_intimacy

    # trust：显式传入 trust_delta 时用之（支持 0.5 等小数累积，保持旧值精度），
    # 否则随 delta 同向减半（每轮 clamp 独立）。get_stage 读取时 int() 截断用于展示，
    # 原始累积值仍保留在存储中。
    try:
        old_trust = float(pair.get("trust", 0))
    except (TypeError, ValueError):
        old_trust = 0.0
    if trust_delta is not None:
        td = float(trust_delta)
    else:
        td = float(int(d / 2))
    td = max(-max_delta, min(max_delta, td))
    new_trust = max(0.0, min(100.0, old_trust + td))
    pair["trust"] = new_trust

    # 3) hysteresis 阶段切换判定
    old_stage_key = str(pair.get("stage") or "stranger")
    old_stage = get_stage_by_key(old_stage_key, cfg) or {}
    old_order = int(old_stage.get("order", 0))

    target_stage = find_stage_for_value(new_intimacy, "intimacy", cfg)
    target_order = int(target_stage.get("order", 0))
    target_key = str(target_stage.get("key", "stranger"))

    changed = False
    if target_key != old_stage_key:
        # 上升：需超过原 stage 上限 + hysteresis
        # 下降：需低于原 stage 下限 - hysteresis
        old_range = old_stage.get("intimacy_range") or [0, 4]
        if target_order > old_order:
            threshold = int(old_range[1]) + hysteresis
            if new_intimacy >= threshold:
                changed = True
        else:
            threshold = int(old_range[0]) - hysteresis
            if new_intimacy <= threshold:
                changed = True

    event_appended = None
    memory_written = None

    if changed:
        pair["stage"] = target_key
        pair.setdefault("history", []).append({
            "stage_change_id": f"rschg_{uuid.uuid4().hex[:10]}",
            "from_stage": old_stage_key,
            "to_stage": target_key,
            "reason": str(reason or "intimacy_changed"),
            "event_id": str(event_id or ""),
            "at": utcnow_for_history(),
        })

        # 4) 追加系统事件 relationship_stage_changed
        stage_event_id = str(event_id or "")
        if events_service is not None:
            try:
                event_appended = events_service.append_event(
                    initiator=char_entity_id.split(":")[-1] if ":" in char_entity_id else char_entity_id,
                    initiator_kind="system",
                    action=f"关系阶段变化: {old_stage_key} → {target_key}",
                    action_type="relationship_stage_changed",
                    thread_id="main",
                    payload={
                        "pair_id": pair["pair_id"],
                        "from_stage": old_stage_key,
                        "to_stage": target_key,
                        "reason": str(reason or ""),
                        "source_event_id": str(event_id or ""),
                    },
                )
                if isinstance(event_appended, dict) and event_appended.get("event_id"):
                    stage_event_id = str(event_appended["event_id"])
            except Exception:
                event_appended = None

        # 5) 写一条 episodic memory（带锚点，tags=relationship_stage_change）
        if memory_service is not None:
            # MemoryService.remember 要求 anchor 包含 event_id + quote
            if not stage_event_id:
                stage_event_id = f"sys_anchor_{uuid.uuid4().hex[:10]}"
            stage_quote = f"关系阶段变化: {old_stage.get('label', old_stage_key)} → {target_stage.get('label', target_key)}"
            try:
                memory_written = memory_service.remember(
                    content=f"与 {target_stage.get('label', target_key)} 的关系阶段变化: {old_stage.get('label', old_stage_key)} → {target_stage.get('label', target_key)}",
                    anchor={
                        "event_id": stage_event_id,
                        "quote": stage_quote,
                        "origin": "relationship_stage_change",
                        "pair_id": pair["pair_id"],
                    },
                    importance=0.6,
                    kind="episodic",
                    tags=("relationship_stage_change",),
                )
            except Exception:
                memory_written = None

    pair["updated_at"] = utcnow_for_history()
    store.upsert_pair(pair)

    return {
        "pair": pair,
        "changed": changed,
        "from_stage": old_stage_key,
        "to_stage": target_key,
        "event_appended": event_appended,
        "memory_written": memory_written,
        "intimacy_delta_applied": d,
    }


def utcnow_for_history() -> str:
    from events.models import utcnow_iso
    return utcnow_iso()


def is_behavior_allowed(
    char_entity_id: str,
    user_entity_id: str,
    behavior: str,
    *,
    professional_context: bool = False,
    data_dir: Optional[str] = None,
    store: Optional[RelationshipStageStore] = None,
    cfg: Optional[Dict[str, Any]] = None,
) -> bool:
    """判定某行为在当前 pair 阶段下是否允许。

    - professional_contact 且 professional_context=True 时一律允许（即使 stranger）
    - 其它行为：先查 forbidden（禁用即 False），再查 allowed（有即 True），都没有按默认拒绝
    """
    cfg = cfg or load_relationship_config()
    store = store or _get_store(data_dir)

    b = str(behavior or "").strip()
    if not b:
        return False

    # professional 豁免
    if b == "professional_contact" and professional_context:
        return True

    snap = get_stage(char_entity_id, user_entity_id, store=store, cfg=cfg, data_dir=data_dir)
    forbidden = snap.get("forbidden_behaviors") or []
    allowed = snap.get("allowed_behaviors") or []

    if b in forbidden:
        return False
    if b in allowed:
        return True

    # 默认：greet / small_talk 在任何阶段都宽松允许
    if b in ("greet", "small_talk"):
        return True
    return False


def get_stage_semantic(
    char_entity_id: str,
    user_entity_id: str,
    *,
    data_dir: Optional[str] = None,
    store: Optional[RelationshipStageStore] = None,
    cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """给 prompt 用的语义化快照（无原始 intimacy/trust 数字）。"""
    snap = get_stage(char_entity_id, user_entity_id, data_dir=data_dir, store=store, cfg=cfg)
    return {
        "stage": snap["stage"],
        "label": snap["label"],
        "attitude_hint": snap.get("attitude_hint", ""),
        "allowed_behaviors": snap.get("allowed_behaviors", []),
        "forbidden_behaviors": snap.get("forbidden_behaviors", []),
        "persisted": snap.get("persisted", False),
    }


def advance_intimacy_from_behavior(
    char_entity_id: str,
    user_entity_id: str,
    behavior: str,
    *,
    reason: str = "",
    event_id: str = "",
    data_dir: Optional[str] = None,
    store: Optional[RelationshipStageStore] = None,
    cfg: Optional[Dict[str, Any]] = None,
    events_service: Optional[Any] = None,
    memory_service: Optional[Any] = None,
    delta: Optional[int] = None,
    trust_delta: Optional[float] = None,
) -> Dict[str, Any]:
    """根据 behavior 查 behavior_to_intimacy_delta 表，然后调 adjust_intimacy。

    可选 delta / trust_delta 覆盖（Phase 10D char_interaction 用）：传入则跳过配置表
    查表，直接用给定值推进；不传时保持原行为（向后兼容）。
    """
    cfg = cfg or load_relationship_config()
    if delta is None:
        b2d = cfg.get("behavior_to_intimacy_delta") or {}
        delta = int(b2d.get(str(behavior or ""), 0))
    delta = int(delta)
    if delta == 0 and trust_delta is None:
        return {"pair": None, "changed": False, "delta_applied": 0}
    return adjust_intimacy(
        char_entity_id, user_entity_id,
        delta=delta,
        trust_delta=trust_delta,
        reason=reason or f"behavior:{behavior}",
        event_id=event_id,
        data_dir=data_dir,
        store=store,
        cfg=cfg,
        events_service=events_service,
        memory_service=memory_service,
    )
