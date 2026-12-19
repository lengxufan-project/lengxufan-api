"""drives 服务层 —— 四驱力 + 情绪调节最小 MVP。

硬约束：
- 不读 secrets / identity_core
- 不写入权威 entities.json / relations.jsonl
- 不替用户做决定（只记录 drives 状态，不自动触发行为）
- 系统事件只在某 drive 跨越 low_threshold（进入或离开低值）时追加
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from features.drives.config_loader import load_drives_config
from features.drives.store import DrivesStore, _DRIVE_KEYS


def _get_store(data_dir: Optional[str] = None) -> DrivesStore:
    return DrivesStore(data_dir=data_dir)


# ---- 工具 ----

def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _ensure_entity_drives(
    entity_id: str,
    store: DrivesStore,
    cfg: Mapping[str, Any],
    turn: int = 0,
) -> Dict[str, Any]:
    """确保 entity 有 drives 条目；没有则用 config.initial 创建。"""
    existing = store.get_all(entity_id)
    if existing is not None:
        return existing

    drives_cfg = cfg.get("drives", {})
    entry: Dict[str, Any] = {"last_updated": int(turn)}
    for key in _DRIVE_KEYS:
        dc = drives_cfg.get(key, {})
        entry[key] = float(dc.get("initial", 50))
    store.set_all(entity_id, entry)
    return entry


def _crossed_threshold(old_val: float, new_val: float, low: float, high: float) -> Optional[str]:
    """判断是否跨越 low 或 high 阈值（进入低值 or 离开低值）。
    返回 None 或 "entered_low" / "exited_low" / "entered_high" / "exited_high"。
    """
    old_low = old_val < low
    new_low = new_val < low
    old_high = old_val >= high
    new_high = new_val >= high
    if old_low != new_low:
        return "entered_low" if new_low else "exited_low"
    if old_high != new_high:
        return "entered_high" if new_high else "exited_high"
    return None


# ---- 核心 API ----

def get_drives(
    entity_id: str,
    data_dir: Optional[str] = None,
) -> Dict[str, float]:
    """返回指定 entity 的四驱力值（不存在则用 config.initial 返回占位，不持久化）。"""
    cfg = load_drives_config()
    store = _get_store(data_dir)

    values = store.get(entity_id)
    if values is not None:
        return values

    drives_cfg = cfg.get("drives", {})
    return {k: float(drives_cfg.get(k, {}).get("initial", 50)) for k in _DRIVE_KEYS}


def apply_satisfaction(
    *,
    entity_id: str,
    event_key: str,
    turn: int = 0,
    store: Optional[DrivesStore] = None,
    events_service: Optional[Any] = None,
    data_dir: Optional[str] = None,
    direct_deltas: Optional[Mapping[str, float]] = None,
) -> Dict[str, Any]:
    """对 entity 的 drives 应用一个事件的增减（satisfaction 或 depletion）。

    event_key 会在所有 drives 的 satisfaction_events / depletion_events 里查；
    一个事件可以同时影响多个 drive。

    direct_deltas（Phase 10D 可选）：直接指定 {drive: delta}，与 event_key 查到的
    配置 delta 叠加；用于 char_interaction 等由外部计算好数值、不想在 drives.json
    重复配置的场景。不传时保持原行为（向后兼容）。

    Returns:
        {
            "applied": {drive: delta},
            "new_values": {drive: value},
            "threshold_changes": [{"drive": str, "kind": "entered_low"...}],
            "events_appended": [str],
        }
    """
    cfg = load_drives_config()
    if not cfg.get("enabled", True):
        return {"applied": {}, "new_values": {}, "threshold_changes": [], "events_appended": []}

    store = store or _get_store(data_dir)
    drives_cfg = cfg.get("drives", {})
    low_threshold = float(cfg.get("low_threshold", 30))
    high_threshold = float(cfg.get("high_threshold", 70))

    entry = _ensure_entity_drives(entity_id, store, cfg, turn=turn)

    applied: Dict[str, float] = {}
    new_values: Dict[str, float] = {}
    threshold_changes: List[Dict[str, str]] = []
    events_appended: List[str] = []

    for key in _DRIVE_KEYS:
        dc = drives_cfg.get(key, {})
        sat = dc.get("satisfaction_events") or {}
        dep = dc.get("depletion_events") or {}

        # 先查 satisfaction（正数），再查 depletion（负数）；后者可以覆盖
        delta = 0.0
        if event_key in sat:
            delta += float(sat[event_key])
        if event_key in dep:
            delta += float(dep[event_key])
        # 外部直接指定的 delta（char_interaction 等），与配置查到的叠加
        if direct_deltas:
            dd = direct_deltas.get(key)
            if dd is not None:
                delta += float(dd)

        if delta == 0.0:
            new_values[key] = float(entry.get(key, 50))
            continue

        old_val = float(entry.get(key, 50))
        min_v = float(dc.get("min", 0))
        max_v = float(dc.get("max", 100))
        new_val = _clamp(old_val + delta, min_v, max_v)

        applied[key] = new_val - old_val
        new_values[key] = new_val

        # 跨越阈值检测
        change = _crossed_threshold(old_val, new_val, low_threshold, high_threshold)
        if change:
            threshold_changes.append({"drive": key, "kind": change})

    # 若有变化 → 持久化 + 追加事件（仅阈值跨越时）
    if new_values:
        for k in new_values:
            entry[k] = new_values[k]
        entry["last_updated"] = int(turn)
        store.set_all(entity_id, entry)

    # 仅在阈值跨越时追加事件（避免每轮都追加）
    if threshold_changes and events_service is not None:
        try:
            initiator = entity_id.split(":")[-1] if ":" in entity_id else entity_id
            for tc in threshold_changes:
                kind_text = {
                    "entered_low": "进入低值",
                    "exited_low": "离开低值",
                    "entered_high": "进入高值",
                    "exited_high": "离开高值",
                }.get(tc["kind"], tc["kind"])
                events_service.append_event(
                    initiator=initiator,
                    initiator_kind="system",
                    action=f"内在状态变化（{tc['drive']} {kind_text}）",
                    action_type="drive_state_changed",
                    thread_id="main",
                    payload={
                        "entity_id": entity_id,
                        "drive": tc["drive"],
                        "threshold_kind": tc["kind"],
                        "new_values": new_values,
                    },
                )
                events_appended.append("drive_state_changed")
        except Exception:
            pass

    return {
        "applied": applied,
        "new_values": new_values,
        "threshold_changes": threshold_changes,
        "events_appended": events_appended,
    }


def decay(
    *,
    entity_id: str,
    turn: int = 0,
    store: Optional[DrivesStore] = None,
    events_service: Optional[Any] = None,
    data_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """每轮衰减：按各 drive 的 decay_per_turn 衰减；不低于 min。
    衰减不会让 drive 跨越 low_threshold（衰减幅度很小，通常不会跨越）。
    但如果跨越了（极罕见），仍然追加 drive_state_changed 事件。

    Returns:
        {"decayed": {drive: delta(负)}, "new_values": {...}, "threshold_changes": [...]}
    """
    cfg = load_drives_config()
    if not cfg.get("enabled", True):
        return {"decayed": {}, "new_values": {}, "threshold_changes": []}

    store = store or _get_store(data_dir)
    drives_cfg = cfg.get("drives", {})
    low_threshold = float(cfg.get("low_threshold", 30))
    high_threshold = float(cfg.get("high_threshold", 70))

    entry = _ensure_entity_drives(entity_id, store, cfg, turn=turn)

    decayed: Dict[str, float] = {}
    new_values: Dict[str, float] = {}
    threshold_changes: List[Dict[str, str]] = []
    events_appended: List[str] = []

    for key in _DRIVE_KEYS:
        dc = drives_cfg.get(key, {})
        decay_per_turn = float(dc.get("decay_per_turn", 0.5))
        min_v = float(dc.get("min", 0))
        max_v = float(dc.get("max", 100))
        old_val = float(entry.get(key, 50))
        new_val = _clamp(old_val - decay_per_turn, min_v, max_v)
        decayed[key] = new_val - old_val
        new_values[key] = new_val

        change = _crossed_threshold(old_val, new_val, low_threshold, high_threshold)
        if change:
            threshold_changes.append({"drive": key, "kind": change})

    for k in new_values:
        entry[k] = new_values[k]
    entry["last_updated"] = int(turn)
    store.set_all(entity_id, entry)

    if threshold_changes and events_service is not None:
        try:
            initiator = entity_id.split(":")[-1] if ":" in entity_id else entity_id
            for tc in threshold_changes:
                kind_text = {
                    "entered_low": "进入低值", "exited_low": "离开低值",
                    "entered_high": "进入高值", "exited_high": "离开高值",
                }.get(tc["kind"], tc["kind"])
                events_service.append_event(
                    initiator=initiator,
                    initiator_kind="system",
                    action=f"内在状态衰减后变化（{tc['drive']} {kind_text}）",
                    action_type="drive_state_changed",
                    thread_id="main",
                    payload={
                        "entity_id": entity_id,
                        "drive": tc["drive"],
                        "threshold_kind": tc["kind"],
                        "new_values": new_values,
                    },
                )
                events_appended.append("drive_state_changed")
        except Exception:
            pass

    return {
        "decayed": decayed,
        "new_values": new_values,
        "threshold_changes": threshold_changes,
        "events_appended": events_appended,
    }


def render_drives_notes(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
) -> List[Dict[str, str]]:
    """返回语义化文本列表（无原始数字）。

    规则：
    - 只渲染 low_threshold 以下的 drive（暗示有未满足的需求）
    - 只渲染 high_threshold 以上的 curiosity（高好奇暗示想探索）
    - 其余不写
    - 每条 {"text": "...", "drive": "safety", "kind": "low"}
    """
    cfg = load_drives_config()
    if not cfg.get("enabled", True):
        return []

    drives_cfg = cfg.get("drives", {})
    low_threshold = float(cfg.get("low_threshold", 30))
    high_threshold = float(cfg.get("high_threshold", 70))
    values = get_drives(entity_id, data_dir=data_dir)

    notes: List[Dict[str, str]] = []
    for key in _DRIVE_KEYS:
        v = float(values.get(key, 50))
        dc = drives_cfg.get(key, {})
        hint = str(dc.get("hint") or f"{key}低").strip()

        if v < low_threshold:
            notes.append({"text": hint, "drive": key, "kind": "low"})
        elif key == "curiosity" and v >= high_threshold:
            # 只有 curiosity 高时显式提示（其他高值不渲染，避免噪音）
            notes.append({"text": hint.replace("想", "有点想") if hint else "想探索新事物", "drive": key, "kind": "high"})

    return notes


def get_drive_pressure(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
) -> Optional[str]:
    """返回最低且低于 low_threshold 的 drive 名称（pressure driver）。
    无则返回 None。
    """
    cfg = load_drives_config()
    low_threshold = float(cfg.get("low_threshold", 30))
    values = get_drives(entity_id, data_dir=data_dir)

    lowest_key = None
    lowest_val = float("inf")
    for key in _DRIVE_KEYS:
        v = float(values.get(key, 50))
        if v < low_threshold and v < lowest_val:
            lowest_val = v
            lowest_key = key

    return lowest_key


def get_emotion_labels_from_drives(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
) -> List[str]:
    """把 drives 状态转换成 emotional_state 的标签列表（供 meta_cognition 合成用）。

    映射（可由 drives.json emotion_label_mapping 覆盖）：
    - safety < low_threshold → "不安"
    - connection < low_threshold → "有点孤独"
    - esteem < low_threshold → "有点失落"
    - curiosity >= high_threshold → "好奇"
    """
    cfg = load_drives_config()
    mapping = cfg.get("emotion_label_mapping") or {}
    low = float(cfg.get("low_threshold", 30))
    high = float(cfg.get("high_threshold", 70))
    values = get_drives(entity_id, data_dir=data_dir)

    labels: List[str] = []
    if float(values.get("safety", 50)) < low:
        labels.append(str(mapping.get("safety_low", "不安")))
    if float(values.get("connection", 50)) < low:
        labels.append(str(mapping.get("connection_low", "有点孤独")))
    if float(values.get("esteem", 50)) < low:
        labels.append(str(mapping.get("esteem_low", "有点失落")))
    if float(values.get("curiosity", 50)) >= high:
        labels.append(str(mapping.get("curiosity_high", "好奇")))

    return labels
