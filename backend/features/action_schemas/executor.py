"""action_schemas executor：按 schema 执行行为的核心引擎。

职责：
1) 取 schema；不存在返回 {allowed: False, reason: "unknown_action"}；
2) preconditions 检查：relationship_stage_min → behavior_allowed → consent → required_resources；
3) 全通过：按 effects 分发到 relationship_stages / contact_percepts / body_state / memory；
4) 被拒：返回 reason + refused template；缺资源：missing_resource template。

不读 secrets；不直接写 entities.json/relations.jsonl。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from features.action_schemas.config_loader import ActionSchema, get_registry, load_action_config


def run_action(
    *,
    action_key: str,
    ctx: Mapping[str, Any],
    cfg: Optional[Mapping[str, Any]] = None,
    body_store: Optional[Any] = None,
) -> Dict[str, Any]:
    """执行一个行为 schema。

    Args:
        action_key: schema 的 action_key（如 "eat" / "hand_hold"）。
        ctx: 最小 dict，至少含 char_entity_id、user_entity_id；
             可选：char_profession, source_event_id, scene_resources,
                   rs_store, cp_store, events_service, memory_service,
                   relationship_data_dir, contact_data_dir。
        cfg: 可选的 action_schemas 配置（默认走全局 registry）。

    Returns:
        {
            "action_key": str,
            "allowed": bool,
            "reason": str,                    # 被拒/缺资源原因
            "note": str,                      # 渲染后的语义化 note（给 behavior_intent_notes）
            "effects_applied": Dict[str, Any],# body/relationship/contact/memory 各分支是否执行
            "contacts_created": int,
            "warnings": List[str],
        }
    """
    cfg = cfg or load_action_config()
    if not cfg.get("enabled", True):
        return _unknown(action_key, "action_schemas_disabled")

    reg = get_registry(cfg)
    schema = reg.get(action_key)
    if schema is None:
        return _unknown(action_key, "unknown_action")

    char_id = str(ctx.get("char_entity_id") or "")
    user_id = str(ctx.get("user_entity_id") or "")
    char_profession = str(ctx.get("char_profession") or "")
    source_event_id = str(ctx.get("source_event_id") or "")
    scene_resources = ctx.get("scene_resources") or []
    rs_store = ctx.get("rs_store")
    cp_store = ctx.get("cp_store")
    events_service = ctx.get("events_service")
    memory_service = ctx.get("memory_service")
    relationship_data_dir = ctx.get("relationship_data_dir")
    contact_data_dir = ctx.get("contact_data_dir")
    social_context_key = str(ctx.get("social_context_key") or "")

    professional_context = bool(char_profession.strip())
    warnings: List[str] = []

    # --- preconditions ---
    reason = _check_preconditions(
        schema=schema,
        char_id=char_id,
        user_id=user_id,
        professional_context=professional_context,
        char_profession=char_profession,
        rs_store=rs_store,
        relationship_data_dir=relationship_data_dir,
        social_context_key=social_context_key,
        warnings=warnings,
    )
    if reason is not None:
        return _refused(
            schema=schema,
            action_key=action_key,
            reason=reason,
            effects_applied={},
            warnings=warnings,
        )

    # --- required_resources ---
    missing = _check_resources(schema, scene_resources)
    if missing:
        missing_str = "、".join(missing)
        template = schema.render_missing_resource_template or f"好像没有{missing_str}"
        note = template.replace("{missing_resource}", missing_str).replace("{reason}", f"缺少{missing_str}")
        return {
            "action_key": action_key,
            "allowed": False,
            "reason": "missing_resource",
            "note": note,
            "effects_applied": {},
            "contacts_created": 0,
            "warnings": warnings,
            "missing_resources": missing,
        }

    # --- effects ---
    effects_applied: Dict[str, Any] = {}
    contacts_created = 0

    # body effects：直接落 body_state（通过 apply_raw_effects）
    body_effects = (schema.effects or {}).get("body") or {}
    body_applied: Dict[str, Any] = {}
    if body_effects:
        try:
            applied = _apply_raw_body_effects(
                char_id=char_id,
                delta_map=body_effects,
                data_dir=None,
                store=body_store,
            )
            body_applied = applied
            effects_applied["body"] = body_applied
        except Exception as exc:
            warnings.append(f"body_effect_failed:{exc}")

    # relationship
    rel_effects = (schema.effects or {}).get("relationship") or {}
    if rel_effects:
        behavior = str(rel_effects.get("behavior") or action_key)
        try:
            from features.relationship_stages.service import advance_intimacy_from_behavior
            res = advance_intimacy_from_behavior(
                char_id, user_id, behavior,
                reason=f"schema:{action_key}",
                event_id=source_event_id,
                store=rs_store,
                data_dir=relationship_data_dir,
                events_service=events_service,
                memory_service=memory_service,
            )
            effects_applied["relationship"] = {"behavior": behavior, "result": res}
        except Exception as exc:
            warnings.append(f"relationship_effect_failed:{exc}")

    # contact
    contact_effects = (schema.effects or {}).get("contact") or {}
    if contact_effects:
        # consent_required 的 schema 必须过 evaluate_consent
        consent_ok = True
        if bool((schema.preconditions or {}).get("consent_required", False)):
            consent_ok = _check_consent(
                schema=schema,
                char_id=char_id,
                user_id=user_id,
                professional_context=professional_context,
                char_profession=char_profession,
                rs_store=rs_store,
                relationship_data_dir=relationship_data_dir,
            )
        if consent_ok:
            try:
                from features.contact_percepts.service import create_contact
                contact_type = str(contact_effects.get("contact_type") or action_key)
                dur = int(contact_effects.get("duration_minutes") or 2)
                create_contact(
                    party_a=char_id,
                    party_b=user_id,
                    contact_type=contact_type,
                    duration_minutes=dur,
                    consent_state="accepted",
                    source_event_id=source_event_id,
                    data_dir=contact_data_dir,
                    store=cp_store,
                )
                contacts_created += 1
                effects_applied["contact"] = contact_effects
            except Exception as exc:
                warnings.append(f"contact_create_failed:{exc}")
        else:
            # consent 未通过 → 被拒
            return _refused(
                schema=schema,
                action_key=action_key,
                reason="consent_denied",
                effects_applied=effects_applied,
                warnings=warnings,
            )

    # memory
    mem_effects = (schema.effects or {}).get("memory") or {}
    if mem_effects and memory_service is not None and source_event_id:
        try:
            tag = str(mem_effects.get("tag") or f"action_{action_key}")
            memory_service.remember(
                content=f"执行行为:{action_key}",
                anchor={"event_id": source_event_id, "quote": action_key, "origin": "action_schema"},
                tags=[tag],
                importance=float(mem_effects.get("importance") or 0.5),
            )
            effects_applied["memory"] = mem_effects
        except Exception as exc:
            warnings.append(f"memory_remember_failed:{exc}")

    note = schema.render_allowed_template or f"执行了{schema.label or action_key}"

    # --- world_clock tick：duration_minutes > 0 时推进叙事时间 ---
    duration = int(getattr(schema, "duration_minutes", 1) or 1)
    if duration > 0:
        scene_state = ctx.get("scene_state")
        if scene_state is not None:
            try:
                from features.world_clock import tick as world_clock_tick
                char_life_map = ctx.get("char_life_map")
                world_clock_tick(
                    scene_state,
                    minutes=duration,
                    events_service=events_service,
                    char_life_map=char_life_map,
                    thread_id=str(ctx.get("thread_id") or "main"),
                    source=f"action:{action_key}",
                )
            except Exception as exc:
                warnings.append(f"world_clock_tick_failed:{exc}")

    return {
        "action_key": action_key,
        "allowed": True,
        "reason": "",
        "note": note,
        "effects_applied": effects_applied,
        "contacts_created": contacts_created,
        "warnings": warnings,
    }


# ======================================================================
# 内部辅助
# ======================================================================


def _unknown(action_key: str, reason: str) -> Dict[str, Any]:
    return {
        "action_key": action_key,
        "allowed": False,
        "reason": reason,
        "note": "",
        "effects_applied": {},
        "contacts_created": 0,
        "warnings": [],
    }


def _refused(
    *,
    schema: ActionSchema,
    action_key: str,
    reason: str,
    effects_applied: Dict[str, Any],
    warnings: List[str],
) -> Dict[str, Any]:
    template = schema.render_refused_template or reason
    note = template.replace("{reason}", _human_readable_reason(reason, schema))
    return {
        "action_key": action_key,
        "allowed": False,
        "reason": reason,
        "note": note,
        "effects_applied": effects_applied,
        "contacts_created": 0,
        "warnings": warnings,
    }


def _check_preconditions(
    *,
    schema: ActionSchema,
    char_id: str,
    user_id: str,
    professional_context: bool,
    char_profession: str,
    rs_store: Optional[Any],
    relationship_data_dir: Optional[str],
    social_context_key: str = "",
    warnings: List[str],
) -> Optional[str]:
    """按顺序检查 preconditions；返回 reason 字符串（None 表示全过）。"""
    pre = schema.preconditions or {}

    # 1) professional_context 强制要求
    required_pro = pre.get("professional_context")
    if required_pro is True and not professional_context:
        return "need_professional_context"

    # 2) relationship_stage_min（通过 relationship_stages.json 里的 order 比较）
    try:
        from features.relationship_stages.service import get_stage
        snap = get_stage(char_id, user_id, store=rs_store, data_dir=relationship_data_dir)
        current_key = str(snap.get("stage") or "stranger")
        min_key = pre.get("relationship_stage_min")
        if min_key:
            cur_rank = _stage_order(current_key)
            min_rank = _stage_order(str(min_key))
            if cur_rank < min_rank:
                return f"stage_too_low:{current_key}<{min_key}"
    except Exception as exc:
        warnings.append(f"get_stage_failed:{exc}")

    # 3) behavior_allowed（结合 social_identity 边界，取更严格；空 context_key 退化为纯关系判定）
    behavior = pre.get("behavior_allowed")
    if behavior:
        try:
            from features.relationship_stages.service import is_behavior_allowed
            rel_allowed = is_behavior_allowed(
                char_id, user_id, str(behavior),
                professional_context=professional_context,
                store=rs_store,
                data_dir=relationship_data_dir,
            )
            try:
                from features.social_identity.service import check_behavior_boundary
                bnd = check_behavior_boundary(
                    entity_id=char_id,
                    user_entity_id=user_id,
                    behavior=str(behavior),
                    context_key=social_context_key or "",
                    relationship_allowed=bool(rel_allowed),
                    data_dir=relationship_data_dir,
                )
                allowed = bool(bnd.get("allowed"))
            except Exception:
                allowed = bool(rel_allowed)
            if not allowed:
                return f"behavior_not_allowed:{behavior}"
        except Exception as exc:
            warnings.append(f"is_behavior_allowed_failed:{exc}")

    return None


def _stage_order(stage_key: str) -> int:
    """从 relationship_stages.json 取 stage 的 order 值；未知 key 返回 -1。"""
    try:
        import os as _os
        import json as _json
        import paths as _paths
        p = _os.path.join(_paths.CONFIG_DIR, "relationship_stages.json")
        if not _os.path.isfile(p):
            return 0
        with open(p, "r", encoding="utf-8") as fh:
            data = _json.load(fh)
        for s in (data.get("stages") or []):
            if str(s.get("key") or "") == str(stage_key):
                return int(s.get("order", 0))
    except Exception:
        pass
    return 0


def _check_consent(
    *,
    schema: ActionSchema,
    char_id: str,
    user_id: str,
    professional_context: bool,
    char_profession: str,
    rs_store: Optional[Any],
    relationship_data_dir: Optional[str],
) -> bool:
    """contact_percepts.evaluate_consent 的薄包装；异常保守地返回 True（不阻断）。"""
    try:
        from features.relationship_stages.service import get_stage as _rs_get
        snap = _rs_get(char_id, user_id, store=rs_store, data_dir=relationship_data_dir)
        stage_key = str(snap.get("stage") or "stranger")
    except Exception:
        stage_key = "stranger"

    behavior = str((schema.preconditions or {}).get("behavior_allowed") or schema.action_key)
    try:
        from features.contact_percepts.store import evaluate_consent
        consent = evaluate_consent(
            contact_type=behavior,
            intimacy_level=1,
            relationship_stage=stage_key,
            is_professional=professional_context,
            professional_role=char_profession,
        )
        return consent == "accepted"
    except Exception:
        return True  # 异常时不阻断


def _check_resources(schema: ActionSchema, scene_resources: Any) -> List[str]:
    """required_resources 关键词匹配；无 scene_resources 时不阻断。"""
    required = list(schema.required_resources or [])
    if not required:
        return []
    if not scene_resources:
        return []  # 没传场景资源时不阻断（不破坏老场景）

    # scene_resources 可以是 list[str]、str、或 dict 内的列表
    haystacks: List[str] = []
    if isinstance(scene_resources, str):
        haystacks.append(scene_resources)
    elif isinstance(scene_resources, list):
        for item in scene_resources:
            haystacks.append(str(item))
    elif isinstance(scene_resources, dict):
        for v in scene_resources.values():
            haystacks.append(str(v))

    joined = "\n".join(haystacks)
    missing: List[str] = []
    for r in required:
        if r and r not in joined:
            missing.append(r)
    return missing


def _apply_raw_body_effects(
    *,
    char_id: str,
    delta_map: Mapping[str, Any],
    data_dir: Optional[str] = None,
    store: Optional[Any] = None,
) -> Dict[str, Any]:
    """schema.effects.body → 直接用 BodyStateStore.upsert 落盘。"""
    from features.body_state.store import BodyStateStore
    bs_store = store or BodyStateStore(data_dir=data_dir)

    # 先读当前状态（如果 state 里没有该键，用 _default_state 的值兜底，保证能被 delta 影响）
    state = bs_store.get(char_id) or {}
    from features.body_state.store import BodyStateStore as _BSStore
    default = _BSStore._default_state()
    state.setdefault("fatigue", default.get("fatigue", 0))
    state.setdefault("heart_rate", default.get("heart_rate", 72))
    state.setdefault("breathing", default.get("breathing", 16))
    state.setdefault("temperature", default.get("temperature", 36.6))

    applied: Dict[str, Any] = {"before": {
        "fatigue": state.get("fatigue", 0),
        "heart_rate": state.get("heart_rate", 72),
    }}

    # 直接 upsert 新状态（绕过 event_effects 配置表，用 schema 的显式 delta）
    new_state = dict(state)
    delta_map = dict(delta_map or {})

    if "fatigue_delta" in delta_map:
        new_state["fatigue"] = _clamp_int(
            int(float(new_state.get("fatigue", 0)) + float(delta_map["fatigue_delta"])),
            0, 100,
        )
    # heart_rate_delta 或 hr_delta
    hr_delta = float(delta_map.get("heart_rate_delta", delta_map.get("hr_delta", 0)) or 0)
    if hr_delta:
        new_state["heart_rate"] = _clamp_int(
            int(float(new_state.get("heart_rate", 72)) + hr_delta),
            30, 220,
        )
    if "breathing_delta" in delta_map:
        new_state["breathing"] = _clamp_int(
            int(float(new_state.get("breathing", 16)) + float(delta_map["breathing_delta"])),
            6, 60,
        )
    if "temp_delta" in delta_map:
        new_state["temperature"] = round(
            float(new_state.get("temperature", 36.6)) + float(delta_map["temp_delta"]), 1
        )
    if "awareness" in delta_map:
        new_state["awareness"] = str(delta_map["awareness"])
    if "sweat" in delta_map:
        new_state["sweat"] = str(delta_map["sweat"])

    # 写回
    bs_store.upsert(char_id, new_state)

    after = bs_store.get(char_id) or {}
    applied["after"] = {
        "fatigue": after.get("fatigue", 0),
        "heart_rate": after.get("heart_rate", 72),
    }
    applied["delta_applied"] = delta_map
    return applied


def _clamp_int(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


def _human_readable_reason(reason: str, schema: ActionSchema) -> str:
    """把 machine-friendly reason 转成渲染模板可用的自然语言片段。"""
    mapping: Dict[str, str] = {
        "unknown_action": f"未知行为：{schema.action_key}",
        "action_schemas_disabled": "行为容器未启用",
        "need_professional_context": "需要职业身份场景",
        "consent_denied": "对方没有同意",
    }
    if reason.startswith("stage_too_low:"):
        return "当前关系阶段还不到"
    if reason.startswith("behavior_not_allowed:"):
        return f"当前阶段不允许 {reason.split(':', 1)[-1]}"
    return mapping.get(reason, reason)
