"""pending_concern 服务层 —— 跨时间因果链关切（observer-only，不替用户决定）。

硬约束：
- 不读 secrets / identity_core
- 不写入权威 entities.json / relations.jsonl
- 不自动替用户行动；只记录观察，resolve 时给微小 intimacy 微调
- 系统事件只在 concern 创建 / resolve 时追加（pending_concern_created / pending_concern_resolved）
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Mapping, Optional

from features.pending_concern.config_loader import load_pending_concern_config
from features.pending_concern.store import PendingConcernStore


def _get_store(data_dir: Optional[str] = None) -> PendingConcernStore:
    return PendingConcernStore(data_dir=data_dir)


# ---- 关键词匹配 ----

def _match_patterns(
    text: str,
    patterns: Mapping[str, Any],
    *,
    subject_target: Optional[str] = None,
) -> List[str]:
    """在 text 里找 trigger patterns 的命中类型列表（concern_type）。

    Args:
        text: 要检测的文本（用户 message 或 AI reply）
        patterns: trigger_patterns dict（来自配置）
        subject_target: 可选的 subject 过滤（"char" 或 "user"）

    Returns:
        命中的 concern_type 列表（可能重复，调用方去重）
    """
    hits: List[str] = []
    if not text or not isinstance(patterns, Mapping):
        return hits
    lower = str(text).lower()

    for ctype, cfg in patterns.items():
        if not isinstance(cfg, Mapping):
            continue
        # subject 过滤
        if subject_target is not None:
            allowed_subjects = cfg.get("subject") or ["char", "user"]
            if subject_target not in allowed_subjects:
                continue
        keywords = cfg.get("keywords") or []
        if not isinstance(keywords, list):
            continue
        for kw in keywords:
            if not str(kw).strip():
                continue
            if str(kw).lower() in lower:
                hits.append(str(ctype))
                break  # 同一 ctype 命中一个 kw 就够了
    return hits


def _match_resolve_signals(
    text_parts: List[str],
    resolve_signals: Mapping[str, Any],
) -> Dict[str, List[str]]:
    """在 text_parts 里找 resolve 信号。返回 {concern_type: [命中的信号词]}。"""
    result: Dict[str, List[str]] = {}
    if not resolve_signals:
        return result
    # 合并所有文本
    combined = "\n".join(str(p).lower() for p in text_parts if p)

    for ctype, signals in resolve_signals.items():
        if not isinstance(signals, list):
            continue
        hits: List[str] = []
        for sig in signals:
            if not str(sig).strip():
                continue
            if str(sig).lower() in combined:
                hits.append(str(sig))
        if hits:
            result[str(ctype)] = hits
    return result


# ---- 主函数 ----

def _resolve_observer_subject(
    message: str,
    speaker_entity_id: str,
    receiver_entity_id: str,
) -> Optional[Dict[str, str]]:
    """从 message 的指代判定 concern 的 observer / subject。

    规则（按优先级）：
    1. "我/我的/自己" 开头且命中 trigger → observer=receiver，subject=speaker（说话人自说自话的状态，旁听者注意到）
    2. "你/你的" 开头 → observer=speaker，subject=receiver（说话人观察到对方状态）
    3. 无明确指代（如"地板凉"）→ 默认 observer=receiver，subject=speaker

    observer == subject → 返回 None（跳过）。
    """
    text = str(message or "").strip()
    speaker = str(speaker_entity_id or "").strip()
    receiver = str(receiver_entity_id or "").strip()

    if not speaker or not receiver or speaker == receiver:
        return None

    # 1. 第一人称（说话人自描述）→ 旁听者观察说话人
    if text.startswith(("我", "我的", "自己")) or "我" in text[:4]:
        obs, subj = receiver, speaker
    # 2. 第二人称（说话人描述对方）→ 说话人观察对方
    elif text.startswith(("你", "你的")) or "你" in text[:4]:
        obs, subj = speaker, receiver
    # 3. 无明确指代 → 保守：旁听者观察说话人
    else:
        obs, subj = receiver, speaker

    if obs == subj:
        return None
    return {"observer": obs, "subject": subj}


def record_observation(
    *,
    speaker_entity_id: str = "",
    receiver_entity_id: str = "",
    message: str,
    source_event_id: str = "",
    turn: int = 0,
    store: Optional[PendingConcernStore] = None,
    events_service: Optional[Any] = None,
    data_dir: Optional[str] = None,
    # ---- 兼容旧签名 ----
    observer_entity_id: str = "",
    subject_entity_id: str = "",
) -> Dict[str, Any]:
    """从 message 里检测 trigger_patterns，创建/更新 concerns。

    Args:
        speaker_entity_id: 说出这句话的实体（user:xxx 或 character:xxx）。
        receiver_entity_id: 这句话的接收方（另一个实体）。
        message: 待检测文本。
        observer_entity_id / subject_entity_id: 兼容旧签名；若提供则直接使用，跳过指代解析。
            推荐新代码用 speaker/receiver + 指代自动解析。
    """
    cfg = load_pending_concern_config()
    if not cfg.get("enabled", True):
        return {"hits": [], "created": 0, "updated": 0, "events_appended": [], "details": []}

    store = store or _get_store(data_dir)

    # ---- 判定 observer / subject ----
    if observer_entity_id and subject_entity_id:
        # 兼容路径：直接用
        observer = str(observer_entity_id).strip()
        subject = str(subject_entity_id).strip()
    elif speaker_entity_id and receiver_entity_id:
        resolved = _resolve_observer_subject(
            message,
            speaker_entity_id=speaker_entity_id,
            receiver_entity_id=receiver_entity_id,
        )
        if resolved is None:
            return {"hits": [], "created": 0, "updated": 0, "events_appended": [], "details": []}
        observer = resolved["observer"]
        subject = resolved["subject"]
    else:
        return {"hits": [], "created": 0, "updated": 0, "events_appended": [], "details": []}

    if not observer or not subject or observer == subject:
        return {"hits": [], "created": 0, "updated": 0, "events_appended": [], "details": []}

    # subject_target 过滤：pattern 的 subject 白名单
    subject_target = "char" if subject.startswith("character:") else "user"

    trigger_patterns = cfg.get("trigger_patterns") or {}
    hits = _match_patterns(message or "", trigger_patterns, subject_target=subject_target)
    unique_hits: List[str] = sorted(set(hits))

    if not unique_hits:
        return {
            "hits": [], "created": 0, "updated": 0, "events_appended": [], "details": [],
            "resolved_observer": observer, "resolved_subject": subject,
        }

    max_open = int(cfg.get("max_open", 10))
    events_appended: List[str] = []
    details: List[Dict[str, Any]] = []
    created = 0
    updated = 0

    for ctype in unique_hits:
        ctype_cfg = trigger_patterns.get(ctype) or {}
        desc = str(ctype_cfg.get("description") or ctype).strip()

        result = store.upsert_concern(
            observer_entity_id=observer,
            subject_entity_id=subject,
            concern_type=ctype,
            description=desc,
            source_event_id=source_event_id,
            current_turn=int(turn),
            max_open=max_open,
        )

        concern = result.get("concern")
        is_new = bool(result.get("_is_new"))
        if concern is None:
            details.append({"concern_type": ctype, "is_new": False, "concern": None, "reason": result.get("_reason")})
            continue

        if is_new:
            created += 1
            if events_service is not None:
                try:
                    initiator = observer.split(":")[-1] if ":" in observer else observer
                    events_service.append_event(
                        initiator=initiator,
                        initiator_kind="system",
                        action=f"注意到了关于对方的情况: {desc}",
                        action_type="pending_concern_created",
                        thread_id="main",
                        payload={
                            "concern_id": concern.get("concern_id"),
                            "observer_entity_id": observer,
                            "subject_entity_id": subject,
                            "concern_type": ctype,
                            "source_event_id": source_event_id,
                        },
                    )
                    events_appended.append("pending_concern_created")
                except Exception:
                    pass
        else:
            updated += 1

        details.append({"concern_type": ctype, "is_new": is_new, "concern": concern})

    return {
        "hits": unique_hits,
        "created": created,
        "updated": updated,
        "events_appended": events_appended,
        "details": details,
        "resolved_observer": observer,
        "resolved_subject": subject,
    }


def maybe_resolve(
    *,
    subject_entity_id: str,
    message: str = "",
    scene_props: Optional[Mapping[str, Any]] = None,
    source_event_id: str = "",
    turn: int = 0,
    store: Optional[PendingConcernStore] = None,
    events_service: Optional[Any] = None,
    memory_service: Optional[Any] = None,
    relationship_service: Optional[Any] = None,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """检查所有 observer 针对 subject 的 open concerns，看是否有 resolve_signal 命中。

    Returns:
        {
            "resolved": [resolved concern dict...],
            "events_appended": [str],
            "resolution_details": [{concern_type, concern_id, signals, bonus_applied, memory_written}],
        }
    """
    cfg = load_pending_concern_config()
    if not cfg.get("enabled", True):
        return {"resolved": [], "events_appended": [], "resolution_details": []}

    store = store or _get_store(data_dir)
    resolve_signals = cfg.get("resolve_signals") or {}

    # 收集文本候选：message + scene_props.visible_items + scene_props.environment
    text_parts: List[str] = [str(message or "")]
    if isinstance(scene_props, Mapping):
        vis_items = scene_props.get("visible_items") or []
        if isinstance(vis_items, list):
            text_parts.extend(str(v) for v in vis_items)
        env = str(scene_props.get("environment") or "").strip()
        if env:
            text_parts.append(env)

    signal_hits = _match_resolve_signals(text_parts, resolve_signals)
    if not signal_hits:
        return {"resolved": [], "events_appended": [], "resolution_details": []}

    # 找所有 subject_entity_id 为当前 subject 的 open concerns
    all_concerns = store.all()
    resolved_concerns: List[Dict[str, Any]] = []
    resolution_details: List[Dict[str, Any]] = []
    events_appended: List[str] = []
    resolve_bonus = int(cfg.get("resolve_bonus", 1))
    min_intimacy = int(cfg.get("min_intimacy_for_resolve_bonus", 0))

    for c in all_concerns:
        if str(c.get("subject_entity_id") or "") != str(subject_entity_id or ""):
            continue
        if str(c.get("status") or "") != "open":
            continue

        ctype = str(c.get("concern_type") or "")
        if ctype not in signal_hits:
            continue

        # 找到了匹配 —— 标记 resolved
        updated = store.mark_resolved(
            concern_id=str(c.get("concern_id") or ""),
            resolved_by_event_id=str(source_event_id or ""),
            resolved_at_turn=int(turn),
        )
        if updated is None:
            continue

        resolved_concerns.append(updated)
        signals_hit = signal_hits.get(ctype, [])

        # resolve 时调 relationship_service 做 intimacy 微调（受 clamp）
        bonus_applied = 0
        memory_written = False
        concern_id = str(updated.get("concern_id") or "")

        # 给 observer → subject 加分
        observer = str(updated.get("observer_entity_id") or "")
        subject = str(updated.get("subject_entity_id") or "")

        # 同时给 drives.connection 正向加成（observer 侧——"我注意到了对方，感觉更近了"）
        # 注意：resolve 后直接用 service 内部调 drives，不等 apply_satisfaction 轮次；
        # 用配置化的 concern_resolved 正向 key（见 drives.json connection.satisfaction_events），
        # 只作用于 observer，不污染 subject/user 侧 drives。
        try:
            from features.drives.service import apply_satisfaction as _d_apply
            _d_apply(
                entity_id=observer,
                event_key="concern_resolved",  # connection 正向（见 drives.json）
                turn=int(turn),
                data_dir=data_dir,
            )
        except Exception:
            pass

        if resolve_bonus != 0:
            try:
                # 可选：当前 intimacy ≥ min_intimacy 才给 bonus（默认 0 就总是给）
                snap_intimacy = 50  # 默认宽松
                if relationship_service is not None:
                    snap = relationship_service.get_stage(observer, subject, data_dir=data_dir)
                    snap_intimacy = int(snap.get("intimacy", 50))
                elif data_dir:
                    from features.relationship_stages.service import get_stage as _rs_get
                    snap = _rs_get(observer, subject, data_dir=data_dir)
                    snap_intimacy = int(snap.get("intimacy", 50))

                ok_to_bonus = snap_intimacy >= int(min_intimacy)

                if ok_to_bonus:
                    if relationship_service is not None:
                        relationship_service.adjust_intimacy(
                            observer, subject,
                            delta=resolve_bonus,
                            reason=f"pending_concern_resolved:{ctype}",
                            event_id=source_event_id or concern_id,
                            data_dir=data_dir,
                            events_service=events_service,
                            memory_service=memory_service,
                        )
                    else:
                        from features.relationship_stages.service import adjust_intimacy as _rs_adj
                        _rs_adj(
                            observer, subject,
                            delta=resolve_bonus,
                            reason=f"pending_concern_resolved:{ctype}",
                            event_id=source_event_id or concern_id,
                            data_dir=data_dir,
                            events_service=events_service,
                            memory_service=memory_service,
                        )
                    bonus_applied = resolve_bonus
            except Exception:
                pass

        # memory 写入
        if memory_service is not None:
            try:
                mem_content = f"注意到的情况有了变化（{ctype}）"
                memory_service.remember(
                    content=mem_content,
                    anchor={
                        "event_id": source_event_id or concern_id,
                        "quote": f"pending_concern_resolved:{ctype}",
                        "origin": "pending_concern",
                        "concern_id": concern_id,
                    },
                    importance=0.35,
                    kind="episodic",
                    tags=("pending_concern_resolved",),
                    arousal=0.3,
                    salience=0.3,
                )
                memory_written = True
            except Exception:
                pass

        # 追加系统事件
        if events_service is not None:
            try:
                events_service.append_event(
                    initiator=observer.split(":")[-1] if ":" in observer else observer,
                    initiator_kind="system",
                    action=f"关切有了变化（{ctype}）",
                    action_type="pending_concern_resolved",
                    thread_id="main",
                    payload={
                        "concern_id": concern_id,
                        "subject_entity_id": subject_entity_id,
                        "resolved_by_event_id": str(source_event_id or ""),
                        "resolve_bonus_applied": bonus_applied,
                        "signals": signals_hit,
                    },
                )
                events_appended.append("pending_concern_resolved")
            except Exception:
                pass

        resolution_details.append({
            "concern_type": ctype,
            "concern_id": concern_id,
            "signals": signals_hit,
            "bonus_applied": bonus_applied,
            "memory_written": memory_written,
        })

    return {
        "resolved": resolved_concerns,
        "events_appended": events_appended,
        "resolution_details": resolution_details,
    }


def expire_overdue(
    *,
    current_turn: int,
    store: Optional[PendingConcernStore] = None,
    ttl_turns: Optional[int] = None,
    data_dir: Optional[str] = None,
) -> int:
    """过期处理。返回标 expired 的数量；不追加事件。"""
    cfg = load_pending_concern_config()
    if ttl_turns is None:
        ttl_turns = int(cfg.get("ttl_turns", 20))
    store = store or _get_store(data_dir)
    return store.expire_overdue(int(current_turn), int(ttl_turns))


# ---- 语义化 notes 渲染（给 prompt）----

def _concern_type_human(concern_type: str, pattern_cfg: Optional[Mapping[str, Any]]) -> str:
    """把 concern_type 翻译成自然语言描述。"""
    if pattern_cfg and str(pattern_cfg.get("description") or "").strip():
        return str(pattern_cfg["description"]).strip()
    fallback = {
        "cold_foot": "对方没穿鞋，地板凉",
        "cold_body": "对方说冷",
        "cough": "对方咳嗽",
        "fatigue": "对方疲惫",
        "pale": "对方脸色不好",
        "cold_hand": "对方手很凉",
    }
    return fallback.get(str(concern_type or ""), str(concern_type or ""))


def render_concern_notes(
    *,
    observer_entity_id: str,
    turn: int = 0,
    store: Optional[PendingConcernStore] = None,
    data_dir: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """返回 observer 视角的语义化 concerns notes（observer-only，不展示 concern_id）。

    规则：
    - 只给 observer 自己（subject 不会调用此函数）
    - 不展示 concern_id / 原始 ttl 数字
    - status=open → 展示；status=resolved → 最近 15 轮内展示；status=expired → 不展示
    - 每条 note 是 {text: str, status: "open"|"resolved"} 格式
    """
    cfg = load_pending_concern_config()
    store = store or _get_store(data_dir)
    pattern_cfg = cfg.get("trigger_patterns") or {}

    open_concerns = store.get_open_for_observer(observer_entity_id)
    resolved_concerns = store.get_recent_resolved_for_observer(
        observer_entity_id, within_turns=15,
    )

    notes: List[Dict[str, Any]] = []

    for c in open_concerns:
        ctype = str(c.get("concern_type") or "")
        desc = _concern_type_human(ctype, pattern_cfg.get(ctype))
        notes.append({
            "text": f"你注意到：{desc}",
            "status": "open",
        })

    for c in resolved_concerns:
        ctype = str(c.get("concern_type") or "")
        desc = _concern_type_human(ctype, pattern_cfg.get(ctype))
        notes.append({
            "text": f"你之前注意到的（{desc}）现在有了变化",
            "status": "resolved",
        })

    return notes
