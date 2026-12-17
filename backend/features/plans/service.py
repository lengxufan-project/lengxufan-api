"""plans 核心服务：extract_and_record_plan + get_active_plans + check_expired_plans。"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from events.models import InitiatorKind
from features.plans.config_loader import load_plans_config
from features.plans.extractor import check_status_change, extract_plan_candidates
from features.plans.store import PlansStore


def _append_plan_created_event(
    events_service: Any,
    plan: Dict[str, Any],
) -> str:
    """追加 plan_created 系统事件，返回 event_id（失败返回空串）。"""
    if events_service is None:
        return ""
    try:
        goal = plan.get("goal") or plan.get("location") or "某事"
        time_str = plan.get("planned_time_text") or ""
        action_text = f"[plans] 提议"
        if time_str:
            action_text += f"{time_str}"
        action_text += f"一起{goal}"
        ev = events_service.append_event(
            initiator="world",
            initiator_kind=InitiatorKind.SYSTEM,
            action=action_text,
            action_type="plan_created",
            thread_id="main",
            payload={
                "plan_id": plan.get("plan_id"),
                "goal": plan.get("goal"),
                "location": plan.get("location"),
                "planned_time_text": plan.get("planned_time_text"),
                "participants": plan.get("participants") or [],
            },
        )
        return ev.event_id if hasattr(ev, "event_id") else str(ev.get("event_id", "")) if isinstance(ev, dict) else ""
    except Exception:
        return ""


def _append_plan_updated_event(
    events_service: Any,
    plan: Dict[str, Any],
    new_status: str,
) -> List[str]:
    """追加 plan_updated 系统事件，返回 event_id 列表（失败返回 []）。"""
    if events_service is None:
        return []
    try:
        action_map = {
            "confirmed": "确认了计划",
            "completed": "完成了计划",
            "cancelled": "取消了计划",
        }
        goal = plan.get("goal") or plan.get("location") or "计划"
        action_text = f"[plans] {action_map.get(new_status, new_status)}：{goal}"
        ev = events_service.append_event(
            initiator="world",
            initiator_kind=InitiatorKind.SYSTEM,
            action=action_text,
            action_type="plan_updated",
            thread_id="main",
            payload={
                "plan_id": plan.get("plan_id"),
                "status": new_status,
                "goal": plan.get("goal"),
                "location": plan.get("location"),
            },
        )
        ev_id = ev.event_id if hasattr(ev, "event_id") else str(ev.get("event_id", "")) if isinstance(ev, dict) else ""
        return [ev_id] if ev_id else []
    except Exception:
        return []


def _normalized_plan_key(*, participants: List[str], goal: str, location: str, time_text: str) -> str:
    """归一化 key：用于判断是否已有相同意图的 proposed 计划。"""
    parts = sorted(str(p) for p in (participants or []) if str(p))
    return f"{'|'.join(parts)}|{goal}|{location}|{time_text}"


def _find_existing_proposed(
    store: PlansStore,
    *,
    participants: List[str],
    goal: str,
    location: str,
    time_text: str,
) -> Optional[Dict[str, Any]]:
    """查找 store 中是否已有相同归一化 key 的 proposed 计划。"""
    target_key = _normalized_plan_key(
        participants=participants, goal=goal,
        location=location, time_text=time_text,
    )
    for p in store.active_plans():
        if str(p.get("status")) != "proposed":
            continue
        if _normalized_plan_key(
            participants=p.get("participants") or [],
            goal=str(p.get("goal") or ""),
            location=str(p.get("location") or ""),
            time_text=str(p.get("planned_time_text") or ""),
        ) == target_key:
            return p
    return None


def extract_and_record_plan(
    *,
    user_id: str = "",
    char_entity_id: str = "",
    message: str,
    user_event_id: str = "",
    current_seq: int = 0,
    events_service: Any = None,
    store: Optional[PlansStore] = None,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """处理一轮用户消息中的计划提取与状态更新。

    返回：
    {
        "plans_created": [...],
        "status_changed": [...],
        "events_appended": [event_id...],
    }
    """
    cfg = load_plans_config()
    if not cfg.get("enabled", True):
        return {
            "plans_created": [],
            "status_changed": [],
            "events_appended": [],
        }

    store = store or PlansStore(data_dir=data_dir)
    events_appended: List[str] = []

    participants = [str(x) for x in [user_id, char_entity_id] if str(x)]

    # ---- 1. 先检查状态变化（确认/完成/取消） ----
    status_change = check_status_change(message, cfg=cfg)
    status_changed: List[Dict[str, Any]] = []

    if status_change:
        active = store.active_plans()

        if status_change in ("confirmed", "completed"):
            # 确认/完成：只作用于最近一轮提出的 proposed 计划（按 created_at 取最新 1 个）
            # 不得一次性 confirm 历史所有 pending
            proposed_only = [p for p in active if str(p.get("status")) == "proposed"]
            proposed_only.sort(key=lambda p: str(p.get("created_at", "")))
            if proposed_only:
                target_plan = proposed_only[-1]  # 最新的
                updated = store.update_status(
                    target_plan.get("plan_id", ""),
                    status_change,
                    source_event_id=str(user_event_id or ""),
                )
                if updated:
                    status_changed.append(updated)
                    events_appended += _append_plan_updated_event(events_service, updated, status_change)
        elif status_change == "cancelled":
            # 取消：作用于最近的 proposed 计划
            proposed_only = [p for p in active if str(p.get("status")) == "proposed"]
            proposed_only.sort(key=lambda p: str(p.get("created_at", "")))
            if proposed_only:
                target_plan = proposed_only[-1]
                updated = store.update_status(
                    target_plan.get("plan_id", ""),
                    status_change,
                    source_event_id=str(user_event_id or ""),
                )
                if updated:
                    status_changed.append(updated)
                    events_appended += _append_plan_updated_event(events_service, updated, status_change)

    # ---- 2. 提取新计划 ----
    plans_created: List[Dict[str, Any]] = []
    candidates = extract_plan_candidates(message, cfg=cfg)

    for cand in candidates:
        goal = str(cand.get("goal", ""))
        location = str(cand.get("location", ""))
        time_text = str(cand.get("planned_time_text", ""))

        # 重复匹配：已有相同归一化 key 的 proposed 计划 → 跳过，不重复创建/不追加事件
        existing = _find_existing_proposed(
            store, participants=participants,
            goal=goal, location=location, time_text=time_text,
        )
        if existing is not None:
            continue

        ttl_turns = int(cfg.get("ttl_turns", 15))
        expires_turn = int(current_seq) + ttl_turns if current_seq > 0 else 0

        new_plan = store.create_plan(
            participants=participants,
            goal=goal,
            location=location,
            planned_time_text=time_text,
            status=str(cfg.get("default_status", "proposed")),
            source_event_id=str(user_event_id or ""),
            expires_turn=expires_turn,
            max_active_plans=int(cfg.get("max_active_plans", 10)),
        )
        plans_created.append(new_plan)

        # 只在首次创建时追加 plan_created 事件
        ev_id = _append_plan_created_event(events_service, new_plan)
        if ev_id:
            events_appended.append(ev_id)

    return {
        "plans_created": plans_created,
        "status_changed": status_changed,
        "events_appended": events_appended,
    }


def get_active_plans(
    *,
    user_id: str = "",
    char_entity_id: str = "",
    store: Optional[PlansStore] = None,
    data_dir: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """加载相关活跃计划，供 prompt_builder 渲染。"""
    store = store or PlansStore(data_dir=data_dir)
    results: List[Dict[str, Any]] = []
    seen_ids: set = set()

    for pid in [str(user_id or ""), str(char_entity_id or "")]:
        if not pid:
            continue
        plans = store.active_plans(participant_id=pid)
        for p in plans:
            if p.get("plan_id") in seen_ids:
                continue
            seen_ids.add(p.get("plan_id"))
            results.append({
                "plan_id": p.get("plan_id"),
                "goal": p.get("goal", ""),
                "location": p.get("location", ""),
                "planned_time_text": p.get("planned_time_text", ""),
                "status": p.get("status", "proposed"),
            })

    # confirmed 优先，proposed 其次
    results.sort(key=lambda p: 0 if p.get("status") == "confirmed" else 1)
    return results


def check_expired_plans(
    *,
    current_seq: int,
    events_service: Any = None,
    store: Optional[PlansStore] = None,
    data_dir: Optional[str] = None,
) -> List[str]:
    """时间推进后检查过期计划，返回过期 plan_id 列表。

    不新增后台线程；由 orchestrator.handle_chat 时间推进后调用。
    """
    store = store or PlansStore(data_dir=data_dir)
    expired_ids = store.expire_overdue(current_seq=int(current_seq))

    # 追加系统事件（批量一条通知）
    if expired_ids and events_service is not None:
        try:
            events_service.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.SYSTEM,
                action=f"[plans] {len(expired_ids)} 个计划因超时自动过期",
                action_type="plan_expired",
                thread_id="main",
                payload={
                    "expired_plan_ids": expired_ids,
                    "current_seq": int(current_seq),
                },
            )
        except Exception:
            pass

    return expired_ids
