"""world_clock 核心服务。

职责：
1) start_world / stop_world：切换 SceneState.world_started；
2) tick：推进 narrative_time，sleeping 时段按 sleep_speed_multiplier 加速；
   每次 tick 后检查各角色是否跨越 wake/sleep 边界，追加 character_woke_up /
   character_fell_asleep 事件（走 events_service.append_event，不改 events.jsonl 哈希链）；
3) is_awake：纯函数，按 wake_time / sleep_time（支持跨日）判断角色在某时刻是否清醒；
4) get_awake_chars / get_sleeping_chars：批量返回当前叙事时间下清醒/睡眠角色。

硬约束：
- 不启动后台线程；tick 纯同步调用；
- 不读 secrets；
- 追加事件走 EventService.append_event，不直接写 events.jsonl；
- scene.json 兼容旧结构；
"""
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from events.models import InitiatorKind, SceneState
from features.world_clock.config_loader import load_world_clock_config


# ======================================================================
# 工具函数
# ======================================================================


def _parse_time(t: str) -> Optional[time]:
    """把 "HH:MM" 解析成 datetime.time；失败返回 None。"""
    try:
        parts = str(t or "").strip().split(":")
        if len(parts) < 2:
            return None
        h, m = int(parts[0]), int(parts[1])
        if not (0 <= h < 24 and 0 <= m < 60):
            return None
        return time(h, m)
    except (ValueError, TypeError):
        return None


def _extract_hhmm(dt: datetime) -> time:
    return dt.time().replace(second=0, microsecond=0)


def _get_life_times(char_life: Optional[Mapping[str, Any]], cfg: Mapping[str, Any]) -> Tuple[str, str]:
    """从 character_life 取 wake/sleep；缺省回退配置值。"""
    default_wake = str(cfg.get("default_wake_time") or "06:30")
    default_sleep = str(cfg.get("default_sleep_time") or "22:30")
    if not isinstance(char_life, Mapping):
        return default_wake, default_sleep
    wake = str(char_life.get("wake_time") or default_wake).strip() or default_wake
    sleep = str(char_life.get("sleep_time") or default_sleep).strip() or default_sleep
    return wake, sleep


# ======================================================================
# 纯函数
# ======================================================================


def is_awake(
    narrative_time: Any,
    wake_time: str,
    sleep_time: str,
) -> bool:
    """给定叙事时间与角色 wake/sleep，判定是否清醒（含跨日睡眠）。

    Args:
        narrative_time: datetime 对象或 ISO 字符串。
        wake_time: "HH:MM"。
        sleep_time: "HH:MM"。

    Returns:
        True = 清醒；False = 睡眠。
    """
    if isinstance(narrative_time, str):
        try:
            now = datetime.fromisoformat(narrative_time)
        except ValueError:
            now = datetime(2026, 9, 1, 8, 0, 0)
    elif isinstance(narrative_time, datetime):
        now = narrative_time
    else:
        now = datetime(2026, 9, 1, 8, 0, 0)

    wake_t = _parse_time(wake_time) or _parse_time("06:30")
    sleep_t = _parse_time(sleep_time) or _parse_time("22:30")
    now_t = _extract_hhmm(now)

    # 正常情况：wake <= sleep（比如 06:30 → 22:30），清醒时段 = [wake, sleep)
    # 跨日睡眠：sleep < wake（比如 23:00 → 06:00），清醒时段 = [wake, 次日sleep)
    if wake_t <= sleep_t:
        return wake_t <= now_t < sleep_t
    else:
        # 跨日：先算 now >= wake_t 还是 now < sleep_t（前者是当天后半夜，后者是前半夜/凌晨）
        return now_t >= wake_t or now_t < sleep_t


def get_awake_chars(
    narrative_time: Any,
    char_life_map: Mapping[str, Mapping[str, Any]],
) -> List[str]:
    """返回当前清醒角色的 entity_id 列表。"""
    cfg = load_world_clock_config()
    result: List[str] = []
    for char_id, life in (char_life_map or {}).items():
        wake, sleep = _get_life_times(life, cfg)
        if is_awake(narrative_time, wake, sleep):
            result.append(str(char_id))
    return result


def get_sleeping_chars(
    narrative_time: Any,
    char_life_map: Mapping[str, Mapping[str, Any]],
) -> List[str]:
    """返回当前睡眠角色的 entity_id 列表。"""
    cfg = load_world_clock_config()
    result: List[str] = []
    for char_id, life in (char_life_map or {}).items():
        wake, sleep = _get_life_times(life, cfg)
        if not is_awake(narrative_time, wake, sleep):
            result.append(str(char_id))
    return result


# ======================================================================
# 状态切换
# ======================================================================


def start_world(scene_state: SceneState) -> SceneState:
    """启动世界：标记 world_started=True。"""
    scene_state.world_started = True
    return scene_state


def stop_world(scene_state: SceneState) -> SceneState:
    """停止世界：标记 world_started=False / world_sleeping=False。"""
    scene_state.world_started = False
    scene_state.world_sleeping = False
    return scene_state


# ======================================================================
# tick
# ======================================================================


def tick(
    scene_state: SceneState,
    *,
    minutes: int = 5,
    events_service: Optional[Any] = None,
    char_life_map: Optional[Mapping[str, Mapping[str, Any]]] = None,
    thread_id: str = "main",
    source: str = "idle",
) -> Dict[str, Any]:
    """推进世界时间。

    Args:
        scene_state: 当前场景状态（会被原地 advance + 更新 world_sleeping）。
        minutes: 基础推进分钟数；sleeping 时段会乘 sleep_speed_multiplier。
        events_service: 可选，传入则在跨越 wake/sleep 边界时追加事件。
        char_life_map: 可选 {entity_id: char_life_dict}；用于判断各角色边界。
        thread_id: 事件线程。
        source: 调用方标注（idle/action/manual）。

    Returns:
        {
            "scene": SceneState (更新后),
            "effective_minutes": int (实际推进的分钟数),
            "was_sleeping_before": bool,
            "is_sleeping_after": bool,
            "awake_before": list[str],
            "awake_after": list[str],
            "sleeping_before": list[str],
            "sleeping_after": list[str],
            "woke_up": list[str],
            "fell_asleep": list[str],
        }
    """
    cfg = load_world_clock_config()
    mult = float(cfg.get("sleep_speed_multiplier") or 1)

    # 1) 推进前各角色状态快照
    lives = dict(char_life_map or {})
    awake_before = set(get_awake_chars(scene_state.narrative_time, lives))
    sleeping_before = set(get_sleeping_chars(scene_state.narrative_time, lives))
    # 只有全员 sleeping 才加速（避免跨越 woke_up 边界）
    was_sleeping_before = bool(lives) and len(awake_before) == 0 and len(sleeping_before) == len(lives)

    # 2) 计算 effective_minutes：如果 sleeping 角色多 → 加速
    if was_sleeping_before and mult > 1:
        effective = int(max(1, round(minutes * mult)))
    else:
        effective = int(max(1, minutes))

    # 3) 推进 narrative_time
    scene_state.advance(minutes=effective)

    # 4) 推进后各角色状态快照
    awake_after = set(get_awake_chars(scene_state.narrative_time, lives))
    sleeping_after = set(get_sleeping_chars(scene_state.narrative_time, lives))
    is_sleeping_after = len(sleeping_after) > len(awake_after) and bool(lives)

    # 更新 SceneState.world_sleeping
    scene_state.world_sleeping = is_sleeping_after

    # 5) 差异集合
    woke_up = sorted(awake_after - awake_before)
    fell_asleep = sorted(sleeping_after - sleeping_before)

    # 6) 追加事件（只在传入 events_service 时）
    _append_wake_sleep_events(
        events_service=events_service,
        scene_state=scene_state,
        woke_up=woke_up,
        fell_asleep=fell_asleep,
        thread_id=thread_id,
        source=source,
    )

    return {
        "scene": scene_state,
        "effective_minutes": effective,
        "was_sleeping_before": was_sleeping_before,
        "is_sleeping_after": is_sleeping_after,
        "awake_before": sorted(awake_before),
        "awake_after": sorted(awake_after),
        "sleeping_before": sorted(sleeping_before),
        "sleeping_after": sorted(sleeping_after),
        "woke_up": woke_up,
        "fell_asleep": fell_asleep,
    }


def _append_wake_sleep_events(
    *,
    events_service: Optional[Any],
    scene_state: SceneState,
    woke_up: Iterable[str],
    fell_asleep: Iterable[str],
    thread_id: str,
    source: str,
) -> None:
    """内部：追加 character_woke_up / character_fell_asleep 事件。"""
    if events_service is None:
        return
    for entity_id in woke_up:
        try:
            events_service.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.WORLD,
                action=f"{entity_id} 醒来了",
                action_type="character_woke_up",
                thread_id=str(thread_id or "main"),
                scene_id=scene_state.scene_id,
                payload={
                    "entity_id": entity_id,
                    "narrative_time": scene_state.narrative_time,
                    "source": str(source or "tick"),
                },
            )
        except Exception:
            pass
    for entity_id in fell_asleep:
        try:
            events_service.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.WORLD,
                action=f"{entity_id} 睡着了",
                action_type="character_fell_asleep",
                thread_id=str(thread_id or "main"),
                scene_id=scene_state.scene_id,
                payload={
                    "entity_id": entity_id,
                    "narrative_time": scene_state.narrative_time,
                    "source": str(source or "tick"),
                },
            )
        except Exception:
            pass
