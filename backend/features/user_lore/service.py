"""user_lore 核心服务：process_user_lore + get_user_lore_notes + L3 Gate/Promotion。"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Mapping, Optional

from entities import EntityRecord, IdentityCore
from events.models import InitiatorKind
from features.user_lore.config_loader import load_user_lore_config
from features.user_lore.extractor import extract_claims
from features.user_lore.store import UserLoreStore
from relations import RelationRecord


def _has_duplicate(claims: List[Dict[str, Any]], name: str) -> Optional[Dict[str, Any]]:
    for c in claims:
        if str(c.get("claimed_name", "")) == str(name or "").strip():
            return c
    return None


def _find_authoritative_match(
    name: str,
    entities_service: Any,
) -> Optional[str]:
    """检查是否存在同名权威实体；存在则返回 entity_id。

    不写入 entities.json/relations.jsonl（默认关闭 authoritative promotion），
    仅在 draft/provisional claim 中备注关联。
    """
    if entities_service is None:
        return None
    try:
        for record in entities_service._repository.all():
            if str(getattr(record, "name", "") or "") == str(name or "").strip():
                return getattr(record, "entity_id", None)
    except Exception:
        return None
    return None


def process_user_lore(
    *,
    user_id: str,
    message: str,
    user_event_id: str,
    char_entity_id: str,
    char_name: str,
    entities: Any = None,
    cognition: Any = None,
    memory: Any = None,
    events: Any = None,
    store: Optional[UserLoreStore] = None,
    data_dir: Optional[str] = None,
    current_seq: Optional[int] = None,
) -> Dict[str, Any]:
    """处理一轮用户消息中的 user_lore claim。

    返回处理摘要：
    {
        "claims_extracted": [...],          # 本轮提取到的 candidates
        "claims_upserted": [...],           # 本轮 upsert 后最终的 claim 列表（含 status/confidence）
        "events_appended": [action_type...], # 本轮追加的系统事件类型
        "cognition_updates": [...],          # 写入 cognition 的 predicate 列表
        "memory_updates": [...],             # 写入 memory 的 content 列表
        "promoted_to_provisional": [...],    # 本轮从 draft 升到 provisional 的 claim 列表
    }
    """
    cfg = load_user_lore_config()
    if not cfg.get("enabled", True):
        return {
            "claims_extracted": [],
            "claims_upserted": [],
            "events_appended": [],
            "cognition_updates": [],
            "memory_updates": [],
            "promoted_to_provisional": [],
        }

    store = store or UserLoreStore(data_dir=data_dir)
    extracted = extract_claims(message, char_name=char_name, cfg=cfg)
    upserted: List[Dict[str, Any]] = []
    events_appended: List[str] = []
    cognition_updates: List[str] = []
    memory_updates: List[str] = []
    promoted_to_provisional: List[Dict[str, Any]] = []

    for cand in extracted:
        claimed_name = str(cand.get("claimed_name", "")).strip()
        if not claimed_name:
            continue
        relation = str(cand.get("claimed_relation_to_user", "")).strip()
        etype = str(cand.get("claimed_entity_type", cfg.get("keywords", {}).get("entity_type_default", "person")))
        details = [str(d).strip() for d in (cand.get("details") or []) if str(d).strip()]

        # 检查是否与现有 claim 重复
        existing = _has_duplicate(upserted, claimed_name)
        if existing is not None:
            # 合并 details，不新建
            for d in details:
                if d not in existing.get("details", []):
                    existing.setdefault("details", []).append(d)
            continue

        # 查同名权威实体（存在则关联 entity_id，不创建新权威实体）
        authoritative_entity_id = None
        if entities is not None and cfg.get("enable_authoritative_promotion") is False:
            authoritative_entity_id = _find_authoritative_match(claimed_name, entities)

        # 首次出现 → initial_confidence；后续提及 → mention_step 累加（但不能超过 provisional_confidence）
        initial_conf = float(cfg.get("initial_confidence", 0.25))
        mention_step = float(cfg.get("mention_step", 0.15))
        provisional_conf = float(cfg.get("provisional_confidence", 0.6))

        current = store.upsert_claim(
            owner_user_id=str(user_id or ""),
            claimed_name=claimed_name,
            claimed_entity_type=etype,
            claimed_relation_to_user=relation,
            details=details,
            mention_bump=1,
            confidence_bump=initial_conf if not authoritative_entity_id else initial_conf * 0.5,
            event_id=str(user_event_id or ""),
            provisional_confidence_threshold=provisional_conf,
            source_events=[str(user_event_id or "")],
            provisional_entity_id=authoritative_entity_id,
            current_seq=current_seq,
        )

        # 如果已有 claim 不是首次，额外 bump confidence
        prev_status = current.get("status")
        # 判断是否刚从 draft 升到 provisional
        was_promoted = current.get("status") == "provisional"

        upserted.append(current)

        # ---- cognition 低置信 belief ----
        if cognition is not None:
            predicate = "user_claimed_relation" if relation else "user_claimed_entity"
            value_parts = [claimed_name]
            if relation:
                value_parts.append(f"[关系: {relation}]")
            value_str = " ".join(value_parts)
            # 低置信，上限 0.45，不会变成"已知事实"
            belief_conf = min(0.45, current.get("confidence", 0.25) * 0.8)
            try:
                cognition.apply_evidence(
                    subject_id=str(char_entity_id or "character"),
                    predicate=predicate,
                    value=value_str,
                    anchor={"event_id": str(user_event_id or "")},
                    confidence=belief_conf,
                    half_life_hours=48.0,
                )
                cognition_updates.append(f"{predicate}={value_str}@conf{belief_conf:.2f}")
            except Exception:
                pass

        # ---- memory 记忆（带 anchor）----
        if memory is not None:
            mem_content = f"用户{user_id}提到一个人：{claimed_name}"
            if relation:
                mem_content += f"，据称是用户的{relation}"
            if details:
                mem_content += f"，细节：{'；'.join(details[:2])}"
            try:
                memory.remember(
                    content=mem_content,
                    anchor={
                        "event_id": str(user_event_id or ""),
                        "quote": message[:120],
                        "speaker": str(user_id or ""),
                        "origin": "user_lore",
                    },
                    tags=["user_lore_claim"],
                    arousal=min(0.5, current.get("confidence", 0.25)),
                    salience=min(0.5, current.get("confidence", 0.25)),
                )
                memory_updates.append(mem_content[:60])
            except Exception:
                pass

        # ---- 追加系统事件（仅新 claim 或状态变更时追加，避免链膨胀）----
        if events is not None:
            action_type = "user_lore_claim_provisional" if current.get("status") == "provisional" else "user_lore_claim"
            action_text = f"用户{user_id}声称认识{claimed_name}"
            if relation:
                action_text += f"，据称是{relation}"
            elif current.get("claimed_relation_to_user"):
                action_text += f"，关系：{current['claimed_relation_to_user']}"

            payload = {
                "lore_id": current.get("lore_id"),
                "claimed_name": claimed_name,
                "owner_user_id": str(user_id or ""),
                "status": current.get("status"),
                "mention_count": current.get("mention_count"),
                "confidence": current.get("confidence"),
                "event_time": current.get("last_seen"),
            }
            try:
                events.append_event(
                    initiator="world",
                    initiator_kind=InitiatorKind.SYSTEM,
                    action=action_text,
                    action_type=action_type,
                    thread_id=events._repository.load_scene().mainline_thread or "main",
                    payload=payload,
                )
                events_appended.append(action_type)
            except Exception:
                pass

        if was_promoted:
            promoted_to_provisional.append(current)

    return {
        "claims_extracted": [dict(c) for c in extracted],
        "claims_upserted": upserted,
        "events_appended": events_appended,
        "cognition_updates": cognition_updates,
        "memory_updates": memory_updates,
        "promoted_to_provisional": promoted_to_provisional,
    }


def get_user_lore_notes(
    *,
    user_id: str,
    store: Optional[UserLoreStore] = None,
    data_dir: Optional[str] = None,
    char_name: str = "",
    current_seq: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """加载指定 owner 的 draft/provisional claims，供 prompt_builder 渲染。

    **唯一有效 claim 入口**：走 store.valid_claims 统一过滤 expired（TTL 过期降级）。
    禁止任何上层自行遍历 claims_for 后 status!=expired 过滤——必须收敛到 store 单一契约。
    """
    cfg = load_user_lore_config()
    store = store or UserLoreStore(data_dir=data_dir)
    ttl_turns = int(cfg.get("ttl_turns", 20))
    claims = store.valid_claims(
        str(user_id or ""),
        current_seq=current_seq,
        ttl_turns=ttl_turns,
    )
    notes: List[Dict[str, Any]] = []
    for c in claims:
        notes.append({
            "claimed_name": c.get("claimed_name", ""),
            "relation": c.get("claimed_relation_to_user", ""),
            "details": c.get("details", [])[:3],
            "status": c.get("status", "draft"),
            "confidence": round(float(c.get("confidence", 0.0)), 3),
            "mention_count": c.get("mention_count", 0),
            "provisional_entity_id": c.get("provisional_entity_id"),
        })
    return notes


# ============================================================
# L3 Gate / Promotion（权威实体审批链）
# ============================================================

def request_promotion(
    *,
    lore_id: str,
    store: Optional[UserLoreStore] = None,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """请求把某个 claim 升级为权威实体。

    硬约束：
    - enable_authoritative_promotion=False 时直接返回 {"status": "disabled"}
    - 只对 status=provisional 且 confidence >= promotion_threshold 的 claim 生效
    - 不写 entities.json / relations.jsonl；只标记 pending_promotion 元数据
    """
    cfg = load_user_lore_config()
    store = store or UserLoreStore(data_dir=data_dir)

    if not cfg.get("enable_authoritative_promotion", False):
        return {"status": "disabled", "reason": "authoritative promotion disabled"}

    claim = store.get_claim(str(lore_id or ""))
    if claim is None:
        return {"status": "error", "reason": "lore_id not found"}
    if claim.get("status") != "provisional":
        return {"status": "error", "reason": f"claim status={claim.get('status')}, 需 provisional"}

    threshold = float(cfg.get("promotion_threshold", cfg.get("provisional_confidence", 0.6)))
    if float(claim.get("confidence", 0.0)) < threshold:
        return {
            "status": "error",
            "reason": f"confidence {claim.get('confidence')} < threshold {threshold}",
        }

    # 标记 pending_promotion（在 store 里就地加字段，不写 entities）
    with store._lock:
        for c in store._data["claims"]:
            if str(c.get("lore_id") or "") == str(lore_id or ""):
                c["pending_promotion"] = True
                c["promotion_requested_at"] = store._now_iso()
                store._atomic_save()
                break

    return {
        "status": "pending",
        "lore_id": lore_id,
        "claimed_name": claim.get("claimed_name"),
        "confidence": claim.get("confidence"),
        "threshold": threshold,
    }


def approve_promotion(
    *,
    lore_id: str,
    approver: str,
    store: Optional[UserLoreStore] = None,
    data_dir: Optional[str] = None,
    entities: Any = None,
    relations: Any = None,
    events: Any = None,
    char_entity_id: str = "character:lengxufan",
) -> Dict[str, Any]:
    """审批并写入权威实体 + 关系链。

    硬约束：
    - 必须显式调用此函数才会写 entities.json / relations.jsonl
    - 写入的实体 metadata 标记 authority="user_lore" + visibility="owner"
    - 追加 lore_claim_promoted 系统事件（action_type="lore_claim_promoted"，initiator_kind=SYSTEM）
    """
    store = store or UserLoreStore(data_dir=data_dir)
    claim = store.get_claim(str(lore_id or ""))
    if claim is None:
        return {"status": "error", "reason": "lore_id not found"}
    if claim.get("status") not in ("provisional", "pending_promotion"):
        return {
            "status": "error",
            "reason": f"claim status={claim.get('status')}, 需 provisional/pending_promotion",
        }

    # ---- 1. 写权威实体（entities.json）----
    promoted_entity_id = str(claim.get("provisional_entity_id") or "").strip()
    created_entity_view: Optional[Dict[str, Any]] = None

    if entities is not None:
        claimed_name = str(claim.get("claimed_name", "")).strip()
        if not promoted_entity_id:
            # 没有预先关联 → 新建
            import uuid as _uuid
            promoted_entity_id = f"user_lore_{_uuid.uuid4().hex[:12]}"
            try:
                record = EntityRecord(
                    entity_id=promoted_entity_id,
                    entity_type="character",  # ENTITY_TYPES 里没有 person，最接近的是 character
                    name=claimed_name,
                    gender="unknown",
                    identity_core=IdentityCore(
                        real_name=claimed_name,
                        real_identity="user_lore_promoted",
                        source="user_lore_approval",
                    ),
                    secrets={},
                    public_attributes={
                        "authority": "user_lore",
                        "visibility": "owner",
                    },
                    metadata={
                        "authority": "user_lore",
                        "promoted_by": str(approver or ""),
                        "source_lore_id": lore_id,
                        "promotion_approved_at": store._now_iso(),
                    },
                )
                entities._repository.upsert(record)
                created_entity_view = record.public_view()
            except Exception as exc:
                return {"status": "error", "reason": f"entity create failed: {exc}"}

    # ---- 2. 写关系链（relations.jsonl）----
    relation_written = False
    if relations is not None and promoted_entity_id:
        relation_type = str(claim.get("claimed_relation_to_user") or "user_claimed").strip() or "user_claimed"
        try:
            rel = RelationRecord(
                relation_id=f"rel_{promoted_entity_id}_{char_entity_id}",
                source_entity_id=char_entity_id,
                target_entity_id=promoted_entity_id,
                target_name=str(claim.get("claimed_name", "")).strip(),
                type=relation_type,
                reason=str(claim.get("details") or [""])[0] if claim.get("details") else "",
                source_type="user_lore",
                target_type="character",
                source_anchor={
                    "visibility": "owner",
                    "origin": "user_lore_promoted",
                    "lore_id": lore_id,
                    "approver": str(approver or ""),
                },
                confidence=float(claim.get("confidence", 0.0)),
            )
            relations.add_if_absent(rel)
            relation_written = True
        except Exception:
            relation_written = False

    # ---- 3. 把 claim 状态改为 authoritative + 清除 pending_promotion ----
    store.set_status(lore_id, "authoritative")

    # ---- 4. 追 lore_claim_promoted 系统事件 ----
    event_id = ""
    if events is not None:
        try:
            action_text = (
                f"[user_lore] {claim.get('claimed_name')} 被 {approver or 'system'} 审批升级为权威实体"
            )
            payload = {
                "lore_id": lore_id,
                "promoted_entity_id": promoted_entity_id,
                "authority": "user_lore",
                "visibility": "owner",
                "approver": str(approver or ""),
                "confidence": claim.get("confidence"),
                "claim_status": "authoritative",
            }
            event = events.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.SYSTEM,
                action=action_text,
                action_type="lore_claim_promoted",
                thread_id="main",
                payload=payload,
            )
            event_id = event.event_id
        except Exception:
            event_id = ""

    return {
        "status": "approved",
        "lore_id": lore_id,
        "promoted_entity_id": promoted_entity_id,
        "entity_created": created_entity_view is not None,
        "relation_written": relation_written,
        "event_id": event_id,
    }
