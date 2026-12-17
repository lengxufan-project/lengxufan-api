"""social_identity 服务层 —— 群体上下文 + 行为边界。

硬约束：
- 不读 secrets / identity_core
- 不写入权威 entities.json / relations.jsonl
- 不替用户做决定
- 系统事件只在 current_group 变化时追加（social_context_changed）
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Mapping, Optional

from features.social_identity.config_loader import load_social_identity_config
from features.social_identity.store import SocialIdentityStore


_STRICTNESS_RANK = {"loose": 0, "medium": 1, "strict": 2}


def _get_store(data_dir: Optional[str] = None) -> SocialIdentityStore:
    return SocialIdentityStore(data_dir=data_dir)


# ---- location → context_key 推断 ----

def _location_to_context_key(
    location: str,
    contexts: Mapping[str, Any],
    default_key: str,
) -> str:
    """根据 location 字符串匹配 contexts 的 location_keywords；找不到返回 default_key。"""
    loc = str(location or "").strip()
    if not loc:
        return default_key

    best_match: Optional[str] = None
    best_len = 0
    for ctx_key, cfg in contexts.items():
        if not isinstance(cfg, Mapping):
            continue
        keywords = cfg.get("location_keywords") or []
        for kw in keywords:
            if str(kw) in loc:
                # 取最长匹配（更具体的 keyword 优先）
                if len(str(kw)) > best_len:
                    best_len = len(str(kw))
                    best_match = ctx_key
    return best_match or default_key


def _entity_role(entity_id: str, cfg: Mapping[str, Any]) -> str:
    roles = cfg.get("entity_roles") or {}
    eid = str(entity_id or "")
    if eid in roles:
        return str(roles[eid])
    # 回退按 entity_type
    parts = eid.split(":")
    if len(parts) == 2:
        type_role = roles.get(parts[0] + ":default")
        if type_role:
            return str(type_role)
        type_role = roles.get(parts[0])
        if type_role:
            return str(type_role)
    return str(roles.get("user:default", "访客"))


# ---- 核心 API ----

def resolve_context(
    *,
    scene_location: str,
    entity_id: str,
    present_entities: Optional[List[str]] = None,
    turn: int = 0,
    events_service: Optional[Any] = None,
    data_dir: Optional[str] = None,
    store: Optional[SocialIdentityStore] = None,
) -> Dict[str, Any]:
    """根据 scene_location + 在场实体推断当前群体上下文。

    Returns:
        {
            "context_key": str,
            "label": str,
            "visibility": str,
            "behavior_strictness": str,
            "attitude_hint": str,
            "changed": bool,  # current_group 是否变化
            "events_appended": [str],
        }
    """
    cfg = load_social_identity_config()
    if not cfg.get("enabled", True):
        return {
            "context_key": "", "label": "", "visibility": "",
            "behavior_strictness": "medium", "attitude_hint": "",
            "changed": False, "events_appended": [],
        }

    store = store or _get_store(data_dir)
    contexts = cfg.get("contexts") or {}
    default_key = str(cfg.get("default_context", "campus_public"))

    context_key = _location_to_context_key(scene_location, contexts, default_key)
    ctx_cfg = contexts.get(context_key, {})

    changed = False
    events_appended: List[str] = []

    # 更新 store；若 current_group 变化则写事件
    res = store.set_current_group(
        entity_id=entity_id,
        current_group=context_key,
        role_label=_entity_role(entity_id, cfg),
        turn=int(turn),
    )
    if res and res["old"] != res["new"]:
        changed = True
        if res["new"]:  # 有新值才追加
            if events_service is not None:
                try:
                    initiator = entity_id.split(":")[-1] if ":" in entity_id else entity_id
                    events_service.append_event(
                        initiator=initiator,
                        initiator_kind="system",
                        action=f"进入新的群体上下文（{ctx_cfg.get('label', context_key)}）",
                        action_type="social_context_changed",
                        thread_id="main",
                        payload={
                            "entity_id": entity_id,
                            "old_context": res["old"],
                            "new_context": res["new"],
                            "location": scene_location,
                        },
                    )
                    events_appended.append("social_context_changed")
                except Exception:
                    pass

    return {
        "context_key": context_key,
        "label": str(ctx_cfg.get("label", context_key)),
        "visibility": str(ctx_cfg.get("visibility", "public")),
        "behavior_strictness": str(ctx_cfg.get("behavior_strictness", "medium")),
        "attitude_hint": str(ctx_cfg.get("attitude_hint", "")),
        "changed": changed,
        "events_appended": events_appended,
    }


def get_identity(
    *,
    entity_id: str,
    context_key: str,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """返回 entity 在指定 context_key 下的身份信息。"""
    cfg = load_social_identity_config()
    store = _get_store(data_dir)
    contexts = cfg.get("contexts") or {}
    ctx_cfg = contexts.get(context_key, {})
    if not isinstance(ctx_cfg, Mapping):
        ctx_cfg = {}

    # 优先用 store 里存的 role_label，其次按配置推断
    store_entry = store.get(entity_id)
    role_label = ""
    if store_entry:
        role_label = str(store_entry.get("role_label") or "")
    if not role_label:
        role_label = _entity_role(entity_id, cfg)

    override = ctx_cfg.get("allowed_behaviors_override") or {}

    return {
        "group_label": str(ctx_cfg.get("label", context_key)),
        "role_label": role_label,
        "default_titles": list(ctx_cfg.get("default_titles") or []),
        "behavior_strictness": str(ctx_cfg.get("behavior_strictness", "medium")),
        "visibility": str(ctx_cfg.get("visibility", "public")),
        "allowed_overrides": dict(override),
        "attitude_hint": str(ctx_cfg.get("attitude_hint", "")),
    }


def check_behavior_boundary(
    *,
    entity_id: str,
    user_entity_id: str,
    behavior: str,
    context_key: str,
    relationship_allowed: bool,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """结合 social_identity 的 allowed_overrides 与 relationship_stages 的允许度，取更严格者。

    Args:
        relationship_allowed: relationship_stages.is_behavior_allowed 的结果（True/False）

    Returns:
        {
            "allowed": bool,
            "reason": str,       # "social_identity_strict_block" / "relationship_blocked" / "ok"
            "context_key": str,
        }
    """
    cfg = load_social_identity_config()
    contexts = cfg.get("contexts") or {}
    ctx_cfg = contexts.get(context_key, {}) or {}
    override = ctx_cfg.get("allowed_behaviors_override") or {}

    strict_block = set(override.get("strict_block") or [])
    loosen = set(override.get("loosen") or [])

    # 1) strict_block 直接禁止（最严格优先级）
    if behavior in strict_block:
        return {
            "allowed": False,
            "reason": "social_identity_strict_block",
            "context_key": context_key,
        }

    # 2) relationship 不允许且非 loosen 覆盖 → 禁止
    if not relationship_allowed and behavior not in loosen:
        return {
            "allowed": False,
            "reason": "relationship_blocked",
            "context_key": context_key,
        }

    # 3) relationship 允许（或被 loosen 覆盖）→ 允许
    return {
        "allowed": True,
        "reason": "ok",
        "context_key": context_key,
    }


def render_identity_notes(
    *,
    entity_id: str,
    context_key: str,
    user_entity_id: str = "",
    data_dir: Optional[str] = None,
) -> List[Dict[str, str]]:
    """语义化渲染 social identity notes（无原始数字）。"""
    cfg = load_social_identity_config()
    if not cfg.get("enabled", True):
        return []

    identity = get_identity(
        entity_id=entity_id,
        context_key=context_key,
        data_dir=data_dir,
    )

    notes: List[Dict[str, str]] = []

    group = identity.get("group_label") or context_key
    role = identity.get("role_label") or ""
    visibility = identity.get("visibility") or ""
    hint = identity.get("attitude_hint") or ""
    titles = identity.get("default_titles") or []

    if group:
        notes.append({"text": f"你现在在{group}", "kind": "group"})
    if role:
        notes.append({"text": f"你的身份是：{role}", "kind": "role"})
    if hint:
        notes.append({"text": hint, "kind": "hint"})

    # 公共场合的额外提示
    if visibility == "public":
        strict_block = (identity.get("allowed_overrides") or {}).get("strict_block") or []
        if strict_block:
            notes.append({
                "text": "公共场合需注意分寸，有些亲密行为不宜在这里做",
                "kind": "boundary",
            })

    return notes
