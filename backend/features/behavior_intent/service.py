"""behavior_intent 主服务层（Phase 9A 改走 action_schemas）。

职责：
1) 从 user message 提取行为意图（规则，不调 LLM）；
2) 对每个意图映射 action_key → 调 action_schemas.service.run_action；
3) schema 里存在的 intent：统一走 action_schemas.preconditions + effects；
4) schema 里不存在的 intent：回退到旧逻辑（relationship_stages + contact_percepts 直调），
   保证 19 条原测试不回归；
5) 返回字段语义不变：{notes, allowed, refused, contacts_created, intents}。

不替用户做决定：只推进 char 侧认知/关系，不改 user 实体。
对外签名严格保持旧版 process_user_message 不变。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

import paths
from features.behavior_intent.config_loader import load_behavior_config
from features.behavior_intent.extractor import extract_intents


# ======================================================================
# action_key 映射表：intent.behavior → action_schemas.action_key
# 不在这个表里的 behavior 走旧逻辑 fallback
# ======================================================================
_SCHEMA_MAPPING: Dict[str, str] = {
    "hand_hold": "hand_hold",
    "hug": "hug",
    "kiss": "kiss",
    "gift": "gift",
    "confession": "confession",
    "invite": "invite",
    "apologize": "apologize",
    "conflict": "conflict",
    "professional_contact": "professional_contact",
    "pat_shoulder": "pat_shoulder",
    "eat": "eat",
    "drink": "drink",
}

# 旧逻辑还覆盖的 intent（schema 里暂时没有）
_LEGACY_BEHAVIORS = {"proposal", "marriage"}


_VERB_MAP: Dict[str, str] = {
    "hand_hold": "牵手",
    "hug": "拥抱",
    "kiss": "亲吻",
    "gift": "送礼",
    "confession": "表白",
    "proposal": "求婚",
    "marriage": "结婚",
    "invite": "相约",
    "professional_contact": "职业接触",
    "conflict": "冲突",
    "apologize": "道歉",
}


def process_user_message(
    *,
    char_entity_id: str,
    user_entity_id: str,
    message: str,
    char_profession: str = "",
    source_event_id: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
    relationship_data_dir: Optional[str] = None,
    contact_data_dir: Optional[str] = None,
    rs_store: Optional[Any] = None,
    cp_store: Optional[Any] = None,
    events_service: Optional[Any] = None,
    memory_service: Optional[Any] = None,
    social_context_key: str = "",
) -> Dict[str, Any]:
    """执行完整行为意图处理链。返回 {notes, allowed, refused, contacts_created, intents, action_keys}。"""
    cfg = cfg or load_behavior_config()
    if not cfg.get("enabled", True):
        return {"notes": [], "allowed": 0, "refused": 0, "contacts_created": 0, "intents": [], "action_keys": []}

    intents = extract_intents(message, cfg)
    if not intents:
        return {"notes": [], "allowed": 0, "refused": 0, "contacts_created": 0, "intents": [], "action_keys": []}

    notes: List[str] = []
    allowed_count = 0
    refused_count = 0
    contacts_created = 0
    action_keys: List[str] = []

    professional_context = bool(str(char_profession or "").strip())

    for intent in intents:
        behavior = str(intent.get("behavior") or "")
        is_contact = bool(intent.get("is_contact"))
        verb = _VERB_MAP.get(behavior, behavior)

        action_key = _SCHEMA_MAPPING.get(behavior)

        if action_key is not None:
            # ---------- 走 action_schemas ----------
            action_keys.append(action_key)
            result = _run_via_schema(
                action_key=action_key,
                char_entity_id=char_entity_id,
                user_entity_id=user_entity_id,
                char_profession=char_profession,
                source_event_id=source_event_id,
                relationship_data_dir=relationship_data_dir,
                contact_data_dir=contact_data_dir,
                rs_store=rs_store,
                cp_store=cp_store,
                events_service=events_service,
                memory_service=memory_service,
                social_context_key=social_context_key,
            )
            if result.get("allowed"):
                allowed_count += 1
                contacts_created += int(result.get("contacts_created") or 0)
            else:
                refused_count += 1
            note = result.get("note") or ""
            if note:
                notes.append(note)
            elif result.get("reason") == "missing_resource":
                notes.append(f"好像缺少必要的资源，没法{verb}")
            elif result.get("reason") == "consent_denied":
                notes.append(f"对方想{verb}，但你有些犹豫，没有回应")
            else:
                notes.append(f"对方的{verb}意图在当前阶段显得突兀，你保持了距离")
        else:
            # ---------- 旧逻辑 fallback（schema 未覆盖的 intent）----------
            action_keys.append(f"legacy:{behavior}")
            legacy_result = _run_via_legacy(
                intent=intent,
                verb=verb,
                is_contact=is_contact,
                professional_context=professional_context,
                char_entity_id=char_entity_id,
                user_entity_id=user_entity_id,
                source_event_id=source_event_id,
                relationship_data_dir=relationship_data_dir,
                contact_data_dir=contact_data_dir,
                rs_store=rs_store,
                cp_store=cp_store,
                events_service=events_service,
                memory_service=memory_service,
                social_context_key=social_context_key,
            )
            if legacy_result["allowed"]:
                allowed_count += 1
                contacts_created += legacy_result["contacts_created"]
            else:
                refused_count += 1
            notes.extend(legacy_result["notes"])

    return {
        "notes": notes,
        "allowed": allowed_count,
        "refused": refused_count,
        "contacts_created": contacts_created,
        "intents": intents,
        "action_keys": action_keys,
    }


# ======================================================================
# 两条执行路径
# ======================================================================


def _run_via_schema(**kwargs: Any) -> Dict[str, Any]:
    """调 action_schemas.service.run_action（懒加载避免循环依赖）。"""
    from features.action_schemas.service import run_action as _s_run
    return _s_run(**kwargs)


def _run_via_legacy(
    *,
    intent: Dict[str, Any],
    verb: str,
    is_contact: bool,
    professional_context: bool,
    char_entity_id: str,
    user_entity_id: str,
    source_event_id: str,
    relationship_data_dir: Optional[str],
    contact_data_dir: Optional[str],
    rs_store: Optional[Any],
    cp_store: Optional[Any],
    events_service: Optional[Any],
    memory_service: Optional[Any],
    social_context_key: str = "",
) -> Dict[str, Any]:
    """旧逻辑：直调 relationship_stages + contact_percepts（仅 schema 未覆盖的 intent 用）。"""
    from features.contact_percepts.service import create_contact as _cp_create
    from features.contact_percepts.store import evaluate_consent
    from features.relationship_stages.service import (
        advance_intimacy_from_behavior,
        is_behavior_allowed,
        get_stage as _rs_get,
    )

    behavior = str(intent.get("behavior") or "")
    notes: List[str] = []
    contacts_created = 0

    current_stage_key = "stranger"
    try:
        snap = _rs_get(char_entity_id, user_entity_id, store=rs_store, data_dir=relationship_data_dir)
        current_stage_key = str(snap.get("stage") or "stranger")
    except Exception:
        current_stage_key = "stranger"

    rel_allowed = is_behavior_allowed(
        char_entity_id, user_entity_id,
        behavior,
        professional_context=professional_context,
        store=rs_store,
        data_dir=relationship_data_dir,
    )
    # 社会身份边界：结合 social_identity allowed_overrides，取更严格结果（空 context_key 时退化为纯关系判定）
    try:
        from features.social_identity.service import check_behavior_boundary
        bnd = check_behavior_boundary(
            entity_id=char_entity_id,
            user_entity_id=user_entity_id,
            behavior=behavior,
            context_key=social_context_key or "",
            relationship_allowed=bool(rel_allowed),
            data_dir=relationship_data_dir,
        )
        allowed = bool(bnd.get("allowed"))
    except Exception:
        allowed = bool(rel_allowed)

    if allowed:
        advance_intimacy_from_behavior(
            char_entity_id, user_entity_id,
            behavior,
            reason=f"user_intent:{intent.get('intent_key')}",
            event_id=source_event_id,
            store=rs_store,
            data_dir=relationship_data_dir,
            events_service=events_service,
            memory_service=memory_service,
        )

        if is_contact:
            consent = evaluate_consent(
                contact_type=str(intent.get("contact_type") or behavior),
                intimacy_level=_intimacy_level_for(behavior),
                relationship_stage=current_stage_key,
                is_professional=professional_context,
                professional_role="",
            )
            if consent == "accepted":
                try:
                    _cp_create(
                        party_a=char_entity_id, party_b=user_entity_id,
                        contact_type=str(intent.get("contact_type") or behavior),
                        duration_minutes=2,
                        consent_state="accepted",
                        source_event_id=source_event_id,
                        data_dir=contact_data_dir,
                        store=cp_store,
                    )
                    contacts_created += 1
                    notes.append(f"你感知到对方想和你{verb}，你自然地{verb}了对方")
                except Exception:
                    notes.append(f"你感知到对方想和你{verb}")
            else:
                notes.append(f"对方想和你{verb}，但你有些犹豫，没有回应")
        else:
            notes.append(f"你察觉到对方的{verb}意图，你们的关系更近了一步")
        return {"allowed": True, "contacts_created": contacts_created, "notes": notes}
    else:
        if is_contact:
            notes.append(f"对方想和你{verb}，但你们还没熟到那个程度，你礼貌地回避了")
        else:
            notes.append(f"对方的{verb}意图在当前阶段显得突兀，你保持了距离")
        return {"allowed": False, "contacts_created": 0, "notes": notes}


def _intimacy_level_for(behavior: str) -> int:
    """contact_type → 默认 intimacy_level（给 evaluate_consent 兜底）。"""
    levels = {
        "hand_hold": 1,
        "hug": 4,
        "kiss_lip": 5,
        "kiss_cheek": 4,
        "massage": 3,
    }
    return int(levels.get(str(behavior or ""), 1))
