"""物品生命周期 lazy aging 核心逻辑（MVP）。

不依赖定时器、不新增后台线程；由 orchestrator 在 handle_chat() 时间推进后调用。
遍历 repository 中的 item 类型实体，按 location 匹配当前场景，
对每个实体计算 delta_age → durability 衰减 → 状态判定。

状态变化：
  - metadata.item_lifecycle 里更新 age_days / durability / state / last_aged_at / degradation_log
  - public_attributes.condition_desc 同步写入（只写文字描述，不暴露数字）
  - events.jsonl 追加一条 initiator_kind=system / action_type=item_state_change 的事件
"""
from __future__ import annotations

import copy
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .state import (
    condition_desc_for,
    merge_lifecycle_meta,
    state_from_durability,
)


def _parse_iso(iso: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None


def _delta_hours(now_iso: str, last_aged_at: Optional[str]) -> float:
    if not last_aged_at:
        return 24.0  # 首次衰减默认算 1 天（避免 0 天不触发）
    now = _parse_iso(now_iso)
    last = _parse_iso(last_aged_at)
    if now is None or last is None:
        return 24.0
    delta = (now - last).total_seconds() / 3600.0
    return max(0.0, delta)


def advance_item_age(
    record,
    now_narrative: str,
    config: Mapping[str, Any],
) -> Dict[str, Any]:
    """对单个 EntityRecord（或 dict 版）执行一次 lazy aging。

    返回 dict:
        {
            "changed": bool,
            "old_state": str,
            "new_state": str,
            "age_days": float,
            "durability": int,
            "durability_delta": int,
            "meta_patch": dict,         # 调用方用 update_profile(metadata=...) 写入
            "public_patch": dict,       # 调用方用 update_profile(public_attributes=...) 写入
        }
    """
    entity_id = record.entity_id if hasattr(record, "entity_id") else str(record.get("entity_id", ""))
    entity_type = record.entity_type if hasattr(record, "entity_type") else str(record.get("entity_type", ""))

    existing_meta = None
    if hasattr(record, "metadata"):
        existing_meta = copy.deepcopy(dict(record.metadata or {}))
    else:
        existing_meta = copy.deepcopy(dict(record.get("metadata") or {}))

    ilc_config = dict(config or {})
    thresholds = dict(ilc_config.get("state_thresholds") or {})

    current = merge_lifecycle_meta(
        existing_meta.get("item_lifecycle"),
        entity_type=entity_type,
        config=ilc_config,
        now_narrative=now_narrative,
    )

    step_minutes = int(ilc_config.get("degradation_minutes_step", 60))
    global_mult = float(ilc_config.get("global_multiplier", 1.0))
    local_mult = float(current.get("multiplier", 1.0))

    delta_h = _delta_hours(now_narrative, current.get("last_aged_at"))
    if delta_h * 60 < step_minutes:
        # 未到最小衰减步长，跳过
        return {
            "changed": False,
            "old_state": current["state"],
            "new_state": current["state"],
            "age_days": current["age_days"],
            "durability": current["durability"],
            "durability_delta": 0,
            "meta_patch": {},
            "public_patch": {},
        }

    # 计算新值
    delta_days = delta_h / 24.0
    new_age = float(current["age_days"]) + delta_days
    # 每 30 天 durability 降 1，乘以 multiplier（MVP 简化）
    durability_consumed = delta_days * local_mult * global_mult / 30.0
    new_durability = max(0.0, float(current["durability"]) - durability_consumed)
    old_state = current["state"]
    new_state = state_from_durability(new_durability, thresholds)

    changed = (
        old_state != new_state
        or abs(new_durability - float(current["durability"])) >= 0.01
    )

    next_meta = copy.deepcopy(current)
    next_meta["age_days"] = round(new_age, 4)
    next_meta["durability"] = round(new_durability, 2)
    next_meta["state"] = new_state
    next_meta["last_aged_at"] = now_narrative

    if new_state != old_state:
        log_entry = {
            "time": now_narrative,
            "old_state": old_state,
            "new_state": new_state,
            "reason": f"自然衰减 age_days={round(new_age, 1)}",
        }
        next_meta["degradation_log"] = list(current.get("degradation_log") or []) + [log_entry]

    meta_patch = {"item_lifecycle": next_meta}
    public_patch = {
        "condition_desc": condition_desc_for(new_state, ilc_config),
    }

    return {
        "changed": changed,
        "old_state": old_state,
        "new_state": new_state,
        "age_days": round(new_age, 4),
        "durability": round(new_durability, 2),
        "durability_delta": round(durability_consumed, 2),
        "meta_patch": meta_patch,
        "public_patch": public_patch,
    }


def advance_scene_items(
    *,
    entity_service,
    events_service,
    scene_location: str,
    now_narrative: str,
    thread_id: str = "main",
    config: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    """遍历场景内所有 item 类型实体，逐个执行 advance_item_age。

    过滤条件：entity_type=="item" AND public_attributes.location == scene_location。
    场景内没有匹配 item → 返回空列表，不报错。
    """
    from .state import merge_lifecycle_meta  # noqa: F401

    events_written: List[Dict[str, Any]] = []
    ilc_config = dict(config or {})

    try:
        all_records = list(entity_service._repository.all())
    except Exception:
        return events_written

    scene_items = []
    for record in all_records:
        if record.entity_type != "item":
            continue
        public_attrs = dict(record.public_attributes or {})
        record_loc = str(public_attrs.get("location") or "").strip()
        if record_loc and record_loc == str(scene_location or "").strip():
            scene_items.append(record)

    if not scene_items:
        return events_written

    for record in scene_items:
        result = advance_item_age(record, now_narrative, ilc_config)
        if not result["changed"]:
            continue

        # 1. 写 EntityService：metadata + public_attributes 同步更新
        try:
            entity_service.update_profile(
                entity_id=record.entity_id,
                metadata=result["meta_patch"],
                public_attributes=result["public_patch"],
            )
        except Exception:
            # 写 DB 失败不阻断整体流程，降级只写事件
            pass

        # 2. 追加 system 事件
        action_text = (
            f"【物品】{record.name}：状态从 {result['old_state']} → {result['new_state']} "
            f"(累计老化 {result['age_days']:.1f} 天)"
        )
        try:
            event = events_service.append_event(
                initiator="item_lifecycle",
                initiator_kind="system",
                action=action_text,
                action_type="item_state_change",
                thread_id=thread_id,
                payload={
                    "entity_id": record.entity_id,
                    "entity_type": "item",
                    "old_state": result["old_state"],
                    "new_state": result["new_state"],
                    "age_days": result["age_days"],
                    "durability": result["durability"],
                    "durability_delta": result["durability_delta"],
                },
            )
            events_written.append({
                "entity_id": record.entity_id,
                "event_id": event.event_id,
                "old_state": result["old_state"],
                "new_state": result["new_state"],
            })
        except Exception:
            events_written.append({
                "entity_id": record.entity_id,
                "event_id": None,
                "old_state": result["old_state"],
                "new_state": result["new_state"],
                "error": "event_append_failed",
            })

    return events_written
