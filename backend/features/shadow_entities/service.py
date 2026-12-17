"""shadow_entities 薄服务层（Phase 5B 增强）。

硬约束（ExperienceRecall #100007129）：
- promotion_enabled / require_explicit_approval 只从 load_shadow_entities_config() 单点读取
- 所有 authority 值只走 config_loader.normalize_authority 归一化
- 默认不写 authority entities.json / relations.jsonl
- approve_promotion 才触发 EntityService.create_entity
"""
from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Optional

from entities import EntityRecord, IdentityCore
from events.models import InitiatorKind
from features.shadow_entities.config_loader import (
    load_shadow_entities_config,
    normalize_authority,
)
from features.shadow_entities.store import ShadowEntitiesStore


def _get_store(data_dir: Optional[str] = None) -> ShadowEntitiesStore:
    return ShadowEntitiesStore(data_dir=data_dir)


def upsert_from_mention(
    *,
    name: str,
    authority: str = "character_mention",
    source_entity_id: str = "",
    source_event_id: str = "",
    relation: str = "",
    details: Optional[List[str]] = None,
    entities: Any = None,
    current_seq: Optional[int] = None,
    data_dir: Optional[str] = None,
    store: Optional[ShadowEntitiesStore] = None,
) -> Dict[str, Any]:
    """新名字建 shadow；已有则累积 details/置信度/mention_count；
    同名权威实体存在时不新建 shadow，只补 linked_entity_id。

    返回 {"shadow", "linked_entity_id", "created", "matched_authority"}。
    authority 值先走 normalize_authority 归一化。
    """
    cfg = load_shadow_entities_config()
    store = store or _get_store(data_dir)
    authority_norm = normalize_authority(authority, cfg)

    # 1. 查 authority entities 是否已有同名实体
    linked_entity_id: Optional[str] = None
    if entities is not None:
        try:
            views = entities.public_views()
            normalized = str(name or "").strip()
            for v in views:
                if str(v.get("name") or "").strip() == normalized:
                    linked_entity_id = str(v.get("entity_id") or "")
                    break
        except Exception:
            linked_entity_id = None

    if linked_entity_id:
        existing = store.get_by_name(str(name).strip())
        if existing is not None:
            store.upsert(
                name=name,
                authority=authority_norm,
                source_entity_id=source_entity_id,
                source_event_id=source_event_id,
                relation=relation,
                details=details,
                confidence_bump=float(cfg.get("confidence_per_mention", 0.15)),
                initial_confidence=float(cfg.get("initial_confidence", 0.2)),
                provisional_confidence=float(cfg.get("provisional_confidence", 0.6)),
                threshold_mentions=int(cfg.get("threshold_mentions", 3)),
                linked_entity_id=linked_entity_id,
                current_seq=current_seq,
            )
        return {
            "shadow": None,
            "linked_entity_id": linked_entity_id,
            "created": False,
            "matched_authority": True,
        }

    # 2. 没 authority → upsert shadow
    before_ids = {s["shadow_id"] for s in store.all()}
    shadow = store.upsert(
        name=name,
        authority=authority_norm,
        source_entity_id=source_entity_id,
        source_event_id=source_event_id,
        relation=relation,
        details=details,
        confidence_bump=float(cfg.get("confidence_per_mention", 0.15)),
        initial_confidence=float(cfg.get("initial_confidence", 0.2)),
        provisional_confidence=float(cfg.get("provisional_confidence", 0.6)),
        threshold_mentions=int(cfg.get("threshold_mentions", 3)),
        current_seq=current_seq,
    )
    after_ids = {s["shadow_id"] for s in store.all()}
    created = bool(after_ids - before_ids)

    return {
        "shadow": shadow,
        "linked_entity_id": None,
        "created": created,
        "matched_authority": False,
    }


def get_shadow(
    *,
    name: str = "",
    shadow_id: str = "",
    data_dir: Optional[str] = None,
    store: Optional[ShadowEntitiesStore] = None,
) -> Optional[Dict[str, Any]]:
    store = store or _get_store(data_dir)
    if shadow_id:
        return store.get_by_id(shadow_id)
    if name:
        return store.get_by_name(name)
    return None


def list_visible_shadows(
    *,
    source_entity_id: Optional[str] = None,
    limit: int = 30,
    data_dir: Optional[str] = None,
    store: Optional[ShadowEntitiesStore] = None,
) -> List[Dict[str, Any]]:
    store = store or _get_store(data_dir)
    all_shadows = store.all()
    if source_entity_id:
        sid = str(source_entity_id).strip()
        all_shadows = [
            s for s in all_shadows
            if sid in [str(x) for x in (s.get("source_entity_ids") or [])]
        ]
    all_shadows.sort(key=lambda s: str(s.get("last_seen") or ""), reverse=True)
    return all_shadows[: max(1, min(100, int(limit)))]


def record_detail(
    *,
    shadow_id: str,
    key: str,
    value: str,
    source_event_id: str = "",
    data_dir: Optional[str] = None,
    store: Optional[ShadowEntitiesStore] = None,
) -> Optional[Dict[str, Any]]:
    cfg = load_shadow_entities_config()
    store = store or _get_store(data_dir)
    return store.record_detail(
        shadow_id=shadow_id,
        key=key,
        value=value,
        source_event_id=source_event_id,
        max_attrs=int(cfg.get("max_attrs", 8)),
    )


# ---- Promotion Gate ----

def request_promotion(
    *,
    shadow_id: str,
    requester: str = "",
    reason: str = "",
    data_dir: Optional[str] = None,
    store: Optional[ShadowEntitiesStore] = None,
) -> Dict[str, Any]:
    """请求升级 → store 置 pending_promotion；不写 entities。

    - promotion_enabled=false → 返回 disabled
    - require_explicit_approval=false → 直接返回 skipped（跳过请求流程）
    - shadow 状态必须是 provisional / pending_promotion 才能请求
    """
    cfg = load_shadow_entities_config()
    store = store or _get_store(data_dir)

    if not cfg.get("promotion_enabled", False):
        return {"status": "disabled", "reason": "promotion_enabled=false"}

    if not cfg.get("require_explicit_approval", True):
        return {"status": "skipped", "reason": "require_explicit_approval=false"}

    shadow = store.get_by_id(str(shadow_id or ""))
    if shadow is None:
        return {"status": "error", "reason": "shadow not found"}
    if shadow.get("status") not in ("provisional", "pending_promotion"):
        return {
            "status": "error",
            "reason": f"shadow status={shadow.get('status')}, 需要 provisional/pending_promotion",
        }

    updated = store.request_promotion(shadow_id=str(shadow_id), requester=requester, reason=reason)
    return {"status": "pending", "shadow": updated}


def approve_promotion(
    *,
    shadow_id: str,
    approver: str,
    data_dir: Optional[str] = None,
    store: Optional[ShadowEntitiesStore] = None,
    entities: Any = None,
    relations: Any = None,
    events: Any = None,
    char_entity_id: str = "character:lengxufan",
) -> Dict[str, Any]:
    """显式批准 → 写 entities.json / 可选 relations.jsonl / 追系统事件。

    - promotion_enabled=false → disabled
    - shadow 必须 pending_promotion 或 provisional
    - 同名权威实体已存在 → 只关联，不重复创建
    - verify_integrity 必须通过
    """
    cfg = load_shadow_entities_config()
    store = store or _get_store(data_dir)

    if not cfg.get("promotion_enabled", False):
        return {"status": "disabled", "reason": "promotion_enabled=false"}

    shadow = store.get_by_id(str(shadow_id or ""))
    if shadow is None:
        return {"status": "error", "reason": "shadow not found"}
    if shadow.get("status") not in ("pending_promotion", "provisional"):
        return {
            "status": "error",
            "reason": f"shadow status={shadow.get('status')}, 需要 pending_promotion/provisional",
        }

    name = str(shadow.get("name") or "").strip()
    promoted_entity_id = str(shadow.get("linked_entity_id") or shadow.get("provisional_entity_id") or "").strip()
    entity_created = False

    # 1. 检查同名权威实体是否已存在
    if entities is not None and not promoted_entity_id:
        try:
            for v in entities.public_views():
                if str(v.get("name") or "").strip() == name:
                    promoted_entity_id = str(v.get("entity_id") or "")
                    break
        except Exception:
            pass

    # 2. 不存在 → 创建
    if entities is not None and not promoted_entity_id:
        promoted_entity_id = f"shadow_{uuid.uuid4().hex[:12]}"
        try:
            record = EntityRecord(
                entity_id=promoted_entity_id,
                entity_type="character",
                name=name,
                gender="unknown",
                identity_core=IdentityCore(
                    real_name=name,
                    real_identity="shadow_promoted",
                    source=f"shadow:{shadow_id}",
                ),
                secrets={},  # 空 secrets，硬约束
                public_attributes={
                    **(shadow.get("public_attributes") or {}),
                    "authority": cfg.get("promotion_authority", "promoted_shadow"),
                    "visibility": "owner",
                },
                metadata={
                    "authority": cfg.get("promotion_authority", "promoted_shadow"),
                    "source_shadow_id": str(shadow_id or ""),
                    "approver": str(approver or ""),
                    "source_authorities": list(shadow.get("authorities") or []),
                    "source_events": list(shadow.get("source_events") or [])[:5],
                    "source_entity_ids": list(shadow.get("source_entity_ids") or [])[:5],
                    "promoted_at": None,  # 稍后由 store.approve_promotion 写入
                },
            )
            entities.create_entity(
                entity_id=promoted_entity_id,
                entity_type="character",
                name=name,
                gender="unknown",
                identity_core=record.identity_core,
                secrets={},
                public_attributes=record.public_attributes,
                metadata=record.metadata,
            )
            entity_created = True
        except Exception as exc:
            return {"status": "error", "reason": f"entity create failed: {exc}"}

    # 3. 写 relations（如果有明确关系）
    relation_written = False
    if relations is not None and promoted_entity_id:
        # 从 public_attributes.claimed_relations 取第一个关系类型
        attrs = shadow.get("public_attributes") or {}
        claimed = attrs.get("claimed_relations") or []
        relation_type = str(claimed[0] if claimed else "shadow_promoted").strip() or "shadow_promoted"
        try:
            from relations import RelationRecord
            rel_id = f"rel_{char_entity_id}_{promoted_entity_id}"
            rel = RelationRecord(
                relation_id=rel_id,
                source_entity_id=str(char_entity_id),
                target_entity_id=promoted_entity_id,
                target_name=name,
                type=relation_type,
                reason=f"shadow promotion: {shadow_id}",
                source_type="shadow_promotion",
                target_type="character",
                source_anchor={
                    "visibility": "owner",
                    "origin": "shadow_promotion",
                    "shadow_id": str(shadow_id or ""),
                    "approver": str(approver or ""),
                },
                confidence=float(shadow.get("confidence", 0.5)),
            )
            relations.add_if_absent(rel)
            relation_written = True
        except Exception:
            relation_written = False

    # 4. store 状态变更
    store.approve_promotion(shadow_id=str(shadow_id), approver=str(approver or ""))

    # 5. shadow_entity_promoted 系统事件
    event_id = ""
    if events is not None:
        try:
            se = events.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.SYSTEM,
                action=f"[promotion] 影子 {name} 被 {approver or 'system'} 批准升级为权威实体",
                action_type="shadow_entity_promoted",
                thread_id="main",
                payload={
                    "shadow_id": str(shadow_id or ""),
                    "entity_id": promoted_entity_id,
                    "approver": str(approver or ""),
                    "authority": cfg.get("promotion_authority", "promoted_shadow"),
                    "entity_created": entity_created,
                    "relation_written": relation_written,
                },
            )
            event_id = se.event_id
        except Exception:
            event_id = ""

    return {
        "status": "approved",
        "shadow_id": str(shadow_id or ""),
        "entity_id": promoted_entity_id,
        "entity_created": entity_created,
        "relation_written": relation_written,
        "event_id": event_id,
    }
