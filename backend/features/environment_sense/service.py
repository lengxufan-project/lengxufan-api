"""environment_sense 服务层 —— 角色对当前场景环境的感知（最小 MVP）。

硬约束：
- 不读 secrets / identity_core
- 不写权威 entities.json / relations.jsonl
- 不调 LLM、不访问网络（无 urllib / requests / socket import）
- 确定性生成：weather/time_period 按 turn 取模映射，禁止随机
- override 仅当配置 allow_external_override=true 时生效
- emit_event_on_change=true 时通过 EventService.append_event 写 env_changed（payload 只含标签）
"""
from __future__ import annotations

import re
from typing import Any, Dict, Mapping, Optional

from events.models import InitiatorKind
from features.environment_sense.config_loader import load_environment_config
from features.environment_sense.store import EnvironmentStore

# 变化检测用的环境字段（不含 updated_turn / source 等元字段）
_TRACKED_FIELDS = ("season", "weather", "temperature_band", "time_period", "location", "indoor_outdoor")


def _get_store(data_dir: Optional[str] = None) -> EnvironmentStore:
    return EnvironmentStore(data_dir=data_dir)


def _pick_location_modifier(location: str, cfg: Mapping[str, Any]) -> Dict[str, Any]:
    """按 location 关键词匹配 location_modifiers；未命中返回 {indoor_outdoor:'indoor', tags:[]}。"""
    loc = str(location or "").strip()
    modifiers = cfg.get("location_modifiers") or {}
    keywords = cfg.get("location_modifier_keywords") or {}
    if loc:
        for key, kws in keywords.items():
            if key in loc:
                if key in modifiers:
                    return dict(modifiers.get(key) or {})
            for kw in (kws or []):
                kw_s = str(kw or "").strip()
                if kw_s and kw_s in loc:
                    if key in modifiers:
                        return dict(modifiers.get(key) or {})
    return {"indoor_outdoor": "indoor", "tags": []}


def _cycle_value(cfg: Mapping[str, Any], key: str, season: str, turn: int, default: str) -> str:
    """按 turn 确定性取模映射；缺配置/空列表 → 回退 default。"""
    table = cfg.get(key) or {}
    if isinstance(table, list):
        seq = [str(x) for x in table if x]
        if seq:
            return seq[int(turn or 0) % len(seq)]
        return default
    if isinstance(table, dict):
        seq = [str(x) for x in (table.get(season) or []) if x]
        if seq:
            return seq[int(turn or 0) % len(seq)]
    return default


def _compute_cycle_env(cfg: Mapping[str, Any], scene_state: Mapping[str, Any], turn: int) -> Dict[str, Any]:
    """按 defaults + weather_cycle + location_modifiers 确定性生成环境（无随机、无网络）。"""
    defaults = cfg.get("defaults") or {}
    season = str(defaults.get("season") or "spring")
    weather = _cycle_value(cfg, "weather_cycle", season, turn, str(defaults.get("weather") or "sunny"))
    time_period = _cycle_value(
        cfg, "time_period_cycle", season, turn, str(defaults.get("time_period") or "morning")
    )
    # temperature_band：season 基线 → weather 偏移（确定性，无数字）
    season_temp = (cfg.get("season_temperature") or {}).get(season)
    temperature_band = str(season_temp or defaults.get("temperature_band") or "mild")
    shift = (cfg.get("weather_temperature_shift") or {}).get(weather)
    if shift:
        temperature_band = str(shift)

    location = str(scene_state.get("location") or "")
    modifier = _pick_location_modifier(location, cfg)
    env: Dict[str, Any] = {
        "season": season,
        "weather": weather,
        "temperature_band": temperature_band,
        "time_period": time_period,
        "location": location,
        "indoor_outdoor": str(modifier.get("indoor_outdoor") or "indoor"),
        "tags": list(modifier.get("tags") or []),
        "updated_turn": int(turn or 0),
        "source": "cycle",
    }
    return env


def _apply_override(env: Dict[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    """用调用方 override 覆盖已知环境字段（字段白名单，不透传未知键）。"""
    if not isinstance(override, Mapping):
        return env
    known = {"season", "weather", "temperature_band", "time_period"}
    merged = dict(env)
    for key in known:
        val = override.get(key)
        if val is not None and str(val).strip():
            merged[key] = str(val).strip()
    merged["source"] = "override"
    return merged


def _same_state(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    for f in _TRACKED_FIELDS:
        if str(a.get(f) or "") != str(b.get(f) or ""):
            return False
    return True


def _labels(cfg: Mapping[str, Any], env: Mapping[str, Any]) -> Dict[str, str]:
    weather = str(env.get("weather") or "")
    temperature = str(env.get("temperature_band") or "")
    season = str(env.get("season") or "")
    time_period = str(env.get("time_period") or "")
    return {
        "weather_label": str((cfg.get("weather_labels") or {}).get(weather, weather)),
        "temperature_label": str((cfg.get("temperature_labels") or {}).get(temperature, temperature)),
        "season_label": str((cfg.get("season_labels") or {}).get(season, season)),
        "time_period_label": str((cfg.get("time_period_labels") or {}).get(time_period, time_period)),
    }


def advance_environment(
    scene_state: Mapping[str, Any],
    turn: int,
    data_dir: Optional[str] = None,
    override: Optional[Mapping[str, Any]] = None,
    events_service: Any = None,
    thread_id: str = "main",
) -> tuple:
    """推进环境感知。

    触发条件：store 为空 / scene.location 变化 / 距上次更新达到 update_every_n_turns。
    无 override 时按 defaults + weather_cycle + location_modifiers 确定性生成；
    override 仅在 cfg.allow_external_override=true 时生效。
    状态变化且 emit_event_on_change=true 时追加 env_changed 系统事件（payload 只含标签）。

    Returns:
        (env_dict, changed: bool)
    """
    cfg = load_environment_config()
    store = _get_store(data_dir)
    current = store.read()
    tick = int(turn or 0)
    location = str(scene_state.get("location") or "")

    if not cfg.get("enabled", True):
        return (current or _compute_cycle_env(cfg, scene_state, tick), False)

    last_turn = int(current.get("updated_turn") or 0)
    n_turns = int(cfg.get("update_every_n_turns", 3) or 3)
    if n_turns <= 0:
        n_turns = 3

    # 显式 override 且配置允许时，强制一次更新（让调用方设定即时生效）；其余按 N 轮 / location 变化触发
    override_allowed = bool(override) and cfg.get("allow_external_override", False)
    need_update = (
        not current
        or str(current.get("location") or "") != location
        or (tick - last_turn) >= n_turns
        or override_allowed
    )
    if not need_update:
        return (current, False)

    new_env = _compute_cycle_env(cfg, scene_state, tick)
    if override_allowed:
        new_env = _apply_override(new_env, override)

    changed = not current or not _same_state(current, new_env)

    # 无论是否真实变化，都落盘 updated_turn（重置 N 轮计时，避免每轮重复判定）
    store.write(new_env)

    if changed and cfg.get("emit_event_on_change", False) and events_service is not None:
        _emit_env_changed_event(events_service, new_env, cfg, thread_id)

    return (new_env, changed)


def _emit_env_changed_event(events_service: Any, env: Mapping[str, Any], cfg: Mapping[str, Any], thread_id: str) -> None:
    """追加 env_changed 系统事件：payload 只含标签，不含精确数字。"""
    lab = _labels(cfg, env)
    summary = f"环境变化：{lab['weather_label']}，{lab['temperature_label']}（{lab['time_period_label']}）"
    payload = {
        "season": str(env.get("season") or ""),
        "weather": str(env.get("weather") or ""),
        "temperature_band": str(env.get("temperature_band") or ""),
        "time_period": str(env.get("time_period") or ""),
        "location": str(env.get("location") or ""),
        "indoor_outdoor": str(env.get("indoor_outdoor") or ""),
        "source": str(env.get("source") or "cycle"),
    }
    try:
        events_service.append_event(
            initiator="system",
            initiator_kind=InitiatorKind.SYSTEM,
            action=summary,
            action_type="env_changed",
            thread_id=str(thread_id or "main"),
            payload=payload,
        )
    except Exception:
        pass


def get_environment(
    scene_state: Mapping[str, Any],
    data_dir: Optional[str] = None,
    turn: Optional[int] = None,
) -> Dict[str, Any]:
    """读取当前环境快照；store 为空时按配置确定性计算一份（不落盘）。"""
    cfg = load_environment_config()
    store = _get_store(data_dir)
    current = store.read()
    if current:
        return current
    tick = int(turn or scene_state.get("tick") or 0)
    env = _compute_cycle_env(cfg, scene_state, tick)
    env["source"] = "config"
    return env


_HAS_DIGIT = re.compile(r"\d")


def render_environment_notes(env: Optional[Mapping[str, Any]]) -> str:
    """把环境快照渲染成语义化文本；绝不输出精确温度/气象数字。无数据返回空串。"""
    if not isinstance(env, Mapping) or not env:
        return ""
    cfg = load_environment_config()
    lab = _labels(cfg, env)
    indoor_outdoor = str(env.get("indoor_outdoor") or "indoor")
    templates = cfg.get("render_templates") or {}
    tpl = str(templates.get(indoor_outdoor) or templates.get("default") or "").strip()

    description = ""
    tags = list(env.get("tags") or [])
    if tags:
        description = "、".join(str(t) for t in tags if str(t).strip())

    variables = {
        "location": str(env.get("location") or ""),
        "weather_label": lab["weather_label"],
        "temperature_label": lab["temperature_label"],
        "season_label": lab["season_label"],
        "time_period": lab["time_period_label"],
        "time_period_label": lab["time_period_label"],
        "description": description or lab["weather_label"],
    }

    text = ""
    if tpl:
        try:
            text = tpl.format(**variables)
        except (KeyError, IndexError, ValueError):
            text = ""
    if not text:
        text = f"{lab['weather_label']}，{lab['temperature_label']}，{lab['time_period_label']}"

    # 铁律：绝不出现精确数字
    if _HAS_DIGIT.search(text):
        text = _HAS_DIGIT.sub("", text).strip()
    return text.strip()
