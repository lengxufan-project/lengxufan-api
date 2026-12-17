"""proactive_behavior 服务层 —— 角色在用户缺席期间的自主行为（最小 MVP）。

硬约束：
- 不读 secrets / identity_core
- 不写权威 entities.json / relations.jsonl
- 不写 events.jsonl（主动行为走独立 proactive_actions.jsonl，不进对话哈希链）
- 不替用户做决定；不启动后台线程
- 默认不调 LLM（规则合成；LLM 润色预留开关，默认关闭）
"""
from __future__ import annotations

import datetime
import uuid
from typing import Any, Callable, Dict, List, Mapping, Optional

from features.character_life.service import get_character_life
from features.drives.service import decay as drives_decay
from features.drives.service import get_drives
from features.proactive_behavior.config_loader import load_proactive_config
from features.proactive_behavior.store import ProactiveStore


def _get_store(data_dir: Optional[str] = None) -> ProactiveStore:
    return ProactiveStore(data_dir=data_dir)


def _now_iso(clock: Optional[Callable[[], str]]) -> str:
    if clock is not None:
        try:
            return str(clock())
        except Exception:
            pass
    return datetime.datetime.now().isoformat(timespec="seconds")


def _char_id_from_entity(entity_id: str) -> str:
    eid = str(entity_id or "").strip()
    if ":" in eid:
        return eid.split(":", 1)[1]
    return eid


def _life_blob(char_life: Mapping[str, Any]) -> str:
    parts: List[str] = []
    for item in (char_life.get("duties") or []):
        parts.append(str(item))
    for item in (char_life.get("schedule") or {}).values():
        parts.append(str(item))
    for item in (char_life.get("goals") or []):
        parts.append(str(item))
    return " ".join(p for p in parts if p)


def _render_summary(
    template: str,
    char_name: str,
    goal: str,
    location: str,
    drive_label: str,
) -> str:
    """用外置模板合成语义化短句；模板缺失/失败时回退到通用句（无数字）。"""
    variables = {
        "char_name": str(char_name or "角色"),
        "goal": str(goal or "手头的事"),
        "location": str(location or "日常"),
        "drive_label": str(drive_label or ""),
    }
    tpl = str(template or "").strip()
    if tpl:
        try:
            return tpl.format(**variables)
        except (KeyError, IndexError, ValueError):
            pass
    return f"{variables['char_name']}在{variables['location']}独自{variables['goal']}"


def simulate_absence(
    entity_id: str,
    turns: int = 1,
    data_dir: Optional[str] = None,
    *,
    clock: Optional[Callable[[], str]] = None,
    base_turn: int = 0,
    char_name: Optional[str] = None,
    location: Optional[str] = None,
    goal: Optional[str] = None,
    store: Optional[ProactiveStore] = None,
) -> Dict[str, Any]:
    """模拟 entity 在用户缺席期间的 turns 轮叙事，按 drive 阈值生成主动行为。

    每轮：decay drives → 读当前 drives → 命中阈值且 schedule/duties 允许 → 生成一条。
    去重：同 entity + 同 action_type + 同 turn 不重复；总量 ≤ max_actions_per_absence。
    写入 proactive_actions.jsonl；不写 events.jsonl。

    Returns:
        {"actions_created": int, "simulated_turns": int, "base_turn": int}
    """
    cfg = load_proactive_config()
    if not cfg.get("enabled", True):
        return {"actions_created": 0, "simulated_turns": 0, "base_turn": int(base_turn or 0)}

    # turns 为叙事轮数；缺省/非正 → 按 1 轮处理
    n_turns = int(turns or 0)
    if n_turns <= 0:
        n_turns = 1

    max_total = int(cfg.get("max_actions_per_absence", 5) or 5)
    if max_total <= 0:
        return {"actions_created": 0, "simulated_turns": n_turns, "base_turn": int(base_turn or 0)}

    low = float(cfg.get("min_drive_threshold", 30) or 30)
    high = float(cfg.get("high_drive_threshold", 70) or 70)
    drive_map: Mapping[str, Any] = cfg.get("drive_to_action") or {}
    labels: Mapping[str, Any] = cfg.get("drive_labels") or {}
    templates: Mapping[str, Any] = cfg.get("action_templates") or {}
    schedule_aware = bool(cfg.get("schedule_aware", True))
    conflicts: Mapping[str, Any] = cfg.get("schedule_conflicts") or {}

    store = store or _get_store(data_dir)

    char_id = _char_id_from_entity(entity_id)
    char_life: Mapping[str, Any] = get_character_life(char_id) if schedule_aware else {}
    life_blob = _life_blob(char_life) if schedule_aware else ""

    if char_name is None:
        char_name = char_id or (entity_id.split(":")[-1] if ":" in str(entity_id) else str(entity_id))
    if location is None:
        location = ""
    if goal is None:
        goals = char_life.get("goals") or []
        goal = str(goals[0]) if goals else ""

    eid = str(entity_id or "").strip()
    created = 0

    for step in range(1, n_turns + 1):
        if created >= max_total:
            break
        turn = int(base_turn or 0) + step

        # 1) 衰减 drives（不传 events_service → 不写 events.jsonl）
        try:
            drives_decay(entity_id=eid, turn=turn, data_dir=data_dir)
        except Exception:
            pass

        # 2) 读当前 drives
        values = get_drives(eid, data_dir=data_dir)

        # 3) 按 drive_to_action 顺序检查阈值
        for drive, mapping in drive_map.items():
            if created >= max_total:
                break
            if not isinstance(mapping, Mapping):
                continue
            when = str(mapping.get("when") or "low").strip()
            action_type = str(mapping.get("action_type") or "").strip()
            if not action_type:
                continue
            try:
                val = float(values.get(drive, 50))
            except (TypeError, ValueError):
                val = 50.0
            if when == "high":
                triggered = val >= high
            else:
                triggered = val < low
            if not triggered:
                continue

            # schedule/duties 允许性检查（显式配置冲突词，空则默认允许）
            if schedule_aware:
                blocked = False
                for kw in (conflicts.get(action_type) or []):
                    kw_s = str(kw or "").strip()
                    if kw_s and kw_s in life_blob:
                        blocked = True
                        break
                if blocked:
                    continue

            # 去重：同 entity + 同 action_type + 同 turn
            if store.exists(eid, action_type, turn):
                continue

            drive_label = str(labels.get(drive, drive))
            summary = _render_summary(
                str(templates.get(action_type) or ""),
                char_name=str(char_name),
                goal=str(goal or ""),
                location=str(location or ""),
                drive_label=drive_label,
            )
            record = {
                "action_id": uuid.uuid4().hex,
                "entity_id": eid,
                "turn": turn,
                "drive_triggered": str(drive),
                "action_type": action_type,
                "summary": summary,
                "source": "proactive",
                "created_at": _now_iso(clock),
            }
            store.append(record)
            created += 1

    return {
        "actions_created": created,
        "simulated_turns": n_turns,
        "base_turn": int(base_turn or 0),
    }


def get_recent_proactive_actions(
    entity_id: str,
    since_turn: int = 0,
    data_dir: Optional[str] = None,
    limit: int = 5,
) -> List[Dict[str, str]]:
    """返回指定 entity 自 since_turn 之后的主动行为语义化摘要（无 action_id / 无原始数字）。

    Returns:
        [{"text": summary, "action_type": str}, ...]，最近在前，最多 limit 条。
    """
    store = _get_store(data_dir)
    records = store.recent(
        entity_id=str(entity_id or ""),
        since_turn=int(since_turn or 0),
        limit=int(limit or 0),
    )
    result: List[Dict[str, str]] = []
    for item in records:
        summary = str(item.get("summary") or "").strip()
        if not summary:
            continue
        result.append({
            "text": summary,
            "action_type": str(item.get("action_type") or ""),
        })
    return result
