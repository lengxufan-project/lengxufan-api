"""meta_cognition service：build_post_trace / check_drift / render / goal_stack。

全部规则合成，不调 LLM；只记录不强迫改 reply。
"""
from __future__ import annotations

import os
import uuid
from typing import Any, Dict, Iterable, List, Mapping, Optional

import paths
from features.meta_cognition.config_loader import load_meta_config, get_char_identity
from features.meta_cognition.store import MetaTraceStore, GoalStackStore, _utcnow_iso


def build_post_trace(
    *,
    entity_id: str,
    ctx: Optional[Mapping[str, Any]] = None,
    scene_location: str = "",
    recent_goal: str = "",
    emotional_state: str = "",
    narrative_intent: str = "",
    current_turn: int = 0,
    cfg: Optional[Mapping[str, Any]] = None,
    store: Optional[MetaTraceStore] = None,
) -> Dict[str, Any]:
    """规则合成一条 meta trace，追加到 meta_traces.jsonl。

    最小调用：只传 entity_id + 少量可选字段；缺省字段会尝试从 ctx 提取。
    """
    cfg = cfg or load_meta_config()
    if not cfg.get("enabled", True):
        return {"trace_id": "", "appended": False}

    # 从 ctx 兜底
    ctx = ctx or {}
    loc = scene_location or str(ctx.get("location") or "")
    if not narrative_intent:
        narrative_intent = _synthesize_intent(ctx)
    if not emotional_state:
        emotional_state = _synthesize_emotion(ctx, cfg)

    store = store or MetaTraceStore()
    trace = {
        "trace_id": f"mt_{uuid.uuid4().hex[:10]}",
        "entity_id": entity_id,
        "turn": int(current_turn or 0),
        "scene_location": loc,
        "recent_goal": recent_goal,
        "emotional_state": emotional_state,
        "narrative_intent": narrative_intent,
        "drift_flag": False,
        "drift_reason": "",
        "created_at": _utcnow_iso(),
    }
    store.append(trace)
    return {"trace_id": trace["trace_id"], "appended": True, "trace": trace}


def check_drift(
    *,
    reply_text: str,
    entity_id: str,
    narrative_identity: Optional[Mapping[str, Any]] = None,
    cfg: Optional[Mapping[str, Any]] = None,
    store: Optional[MetaTraceStore] = None,
    events_service: Optional[Any] = None,
    source_event_id: str = "",
) -> Dict[str, Any]:
    """规则检查 reply 是否与 narrative_identity 的 values_keywords 冲突。

    - 命中冲突 → drift_flag=True + drift_reason 语义化；
    - 首次出现 drift（最近条里没 drift）→ 追加 meta_drift_detected 系统事件；
    - 重复 drift 不无限追加事件。
    """
    cfg = cfg or load_meta_config()
    if not (cfg.get("drift_check") or {}).get("enabled", True):
        return {"drift_flag": False, "drift_reason": "", "event_appended": False}

    identity = narrative_identity or get_char_identity(entity_id, cfg)
    conflict_map = (cfg.get("drift_check") or {}).get("conflict_keywords_map") or {}

    # 冲突检测：价值观关键词 → 禁止的冲突词
    reason_parts: List[str] = []
    reply_lower = str(reply_text or "")
    for value_key, bad_words in conflict_map.items():
        bad_hits = [w for w in (bad_words or []) if w and w in reply_lower]
        if bad_hits:
            # 还看 reply 是否带了否定词（"不撒谎"不算 drift）
            negations = (cfg.get("drift_check") or {}).get("negation_keywords") or []
            surrounding_neg = any(
                n and n in reply_lower and reply_lower.find(n) < reply_lower.find(bad_hits[0]) + 4
                for n in negations
            )
            if not surrounding_neg:
                reason_parts.append(f"价值观「{value_key}」vs 回复里的「{'/'.join(bad_hits)}」")

    drift_flag = bool(reason_parts)
    drift_reason = "；".join(reason_parts)

    event_appended = False
    if drift_flag:
        # 只有最近没 drift 时才追加事件
        store = store or MetaTraceStore()
        if not store.has_recent_drift(entity_id, within_last=3):
            try:
                if events_service is not None:
                    events_service.append_event(
                        initiator=entity_id,
                        initiator_kind="system",
                        action=f"drift_detected:{drift_reason[:60]}",
                        action_type="meta_drift_detected",
                        payload={
                            "entity_id": entity_id,
                            "drift_reason": drift_reason[:120],
                            "source_event_id": source_event_id,
                        },
                    )
                    event_appended = True
            except Exception:
                pass

    return {
        "drift_flag": drift_flag,
        "drift_reason": drift_reason,
        "event_appended": event_appended,
    }


def refresh_goal_stack(
    *,
    entity_id: str,
    plans: Optional[Iterable[Mapping[str, Any]]] = None,
    max_goals: int = 5,
    store: Optional[GoalStackStore] = None,
    events_service: Optional[Any] = None,
    source_event_id: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """从 plans 同步 active goal。去重 + 写 goal_status_changed 事件（新增 goal 时）。"""
    cfg = cfg or load_meta_config()
    store = store or GoalStackStore()
    plans = list(plans or [])

    created = 0
    for p in plans:
        if not isinstance(p, dict):
            continue
        status = str(p.get("status") or "").lower()
        if status not in ("active", "proposed", "pending"):
            continue
        text = str(p.get("text") or p.get("goal") or "").strip()
        if not text:
            continue
        new_goal = store.upsert_goal(
            entity_id=entity_id,
            text=text,
            priority=int(p.get("priority") or 1),
            created_turn=int(p.get("created_turn") or 0),
            max_goals=max_goals,
        )
        if new_goal is not None:
            created += 1
            try:
                if events_service is not None:
                    events_service.append_event(
                        initiator=entity_id,
                        initiator_kind="system",
                        action=f"goal_added:{text[:40]}",
                        action_type="goal_status_changed",
                        payload={
                            "entity_id": entity_id,
                            "goal_id": new_goal["goal_id"],
                            "status": new_goal["status"],
                            "source_event_id": source_event_id,
                        },
                    )
            except Exception:
                pass
    return {"created": created, "active": len(store.list_active(entity_id))}


def render_meta_trace_notes(
    *,
    entity_id: str,
    cfg: Optional[Mapping[str, Any]] = None,
    store: Optional[MetaTraceStore] = None,
) -> List[str]:
    """给 prompt 用的语义化 notes（无 trace_id / 原始数字）。"""
    cfg = cfg or load_meta_config()
    if not cfg.get("enabled", True):
        return []
    store = store or MetaTraceStore()
    limit = int(cfg.get("trace_limit") or 8)
    recs = store.list_for_entity(entity_id, limit=limit)
    notes: List[str] = []
    tpl = str(cfg.get("trace_render_template") or "")
    drift_tpl = str(cfg.get("drift_render_template") or "")
    for r in recs:
        intent = str(r.get("narrative_intent") or "做了些什么")
        emo = str(r.get("emotional_state") or "平静")
        if tpl:
            notes.append(tpl.format(intent=intent, emotion=emo))
        else:
            notes.append(f"上一轮你{intent}。当前情绪：{emo}。")
        if bool(r.get("drift_flag")):
            values = (get_char_identity(entity_id, cfg).get("values_keywords") or ["正直"])[0]
            notes.append(drift_tpl.format(values=values) if drift_tpl else f"（价值观冲突信号）")
    return notes


def render_identity_note(
    *,
    entity_id: str,
    cfg: Optional[Mapping[str, Any]] = None,
) -> str:
    cfg = cfg or load_meta_config()
    identity = get_char_identity(entity_id, cfg)
    tpl = str(identity.get("render_template") or cfg.get("identity_render_prefix") or "")
    values = list(identity.get("values_keywords") or [])
    self_desc = str(identity.get("speech_self_description") or "")
    if tpl:
        return tpl.format(
            speech_self_description=self_desc,
            values_keywords_joined="、".join(values),
        )
    return f"你是一个看重{ '、'.join(values) }的人。"


def render_goal_notes(
    *,
    entity_id: str,
    cfg: Optional[Mapping[str, Any]] = None,
    store: Optional[GoalStackStore] = None,
) -> List[str]:
    cfg = cfg or load_meta_config()
    store = store or GoalStackStore()
    active = store.list_active(entity_id)
    if not active:
        return []
    prefix = str(cfg.get("goal_render_prefix") or "你当前在做的事：")
    item_tpl = str(cfg.get("goal_render_item") or "- {text}")
    notes = [prefix]
    for g in active:
        notes.append(item_tpl.format(text=str(g.get("text") or "")))
    return notes


# ======================================================================
# 内部：从 ctx 合成 intent / emotion
# ======================================================================


def _synthesize_intent(ctx: Mapping[str, Any]) -> str:
    ctx = ctx or {}
    # 简单规则：从 behavior_intent_notes / reply / message 各取前 10 字
    bi = ctx.get("behavior_intent_notes") or []
    if bi:
        text = str(bi[0])[:20]
        return text or "没有特别的意图"
    reply = str(ctx.get("reply") or "")[:20]
    if reply:
        return reply
    return "继续和对方互动"


def _synthesize_emotion(ctx: Mapping[str, Any], cfg: Mapping[str, Any]) -> str:
    ctx = ctx or {}
    labels = (cfg or {}).get("emotion_labels") or {}
    emotions: List[str] = []
    hostility = ctx.get("hostility")
    if isinstance(hostility, (int, float)):
        if hostility >= 60:
            emotions.extend(labels.get("high_hostility", ["敌意"]))
        elif hostility >= 30:
            emotions.extend(labels.get("mid_hostility", ["不悦"]))
        else:
            emotions.extend(labels.get("low_hostility", ["平静"]))
    # body_state 片段：fatigue / heart_rate
    fatigue = ctx.get("fatigue")
    if isinstance(fatigue, (int, float)):
        if fatigue >= 70:
            emotions.extend(labels.get("high_fatigue", ["疲惫"]))
        elif fatigue <= 20:
            emotions.extend(labels.get("low_fatigue", ["精神"]))
    hr = ctx.get("heart_rate")
    if isinstance(hr, (int, float)) and hr >= 95:
        emotions.extend(labels.get("high_heart_rate", ["心跳加速"]))
    # drives 情绪标签（若 ctx.drives 存在）
    drives_labels = ctx.get("drives_emotion_labels")
    if isinstance(drives_labels, list) and drives_labels:
        emotions.extend(drives_labels)
    return "、".join(dict.fromkeys(emotions)) or "平静"
