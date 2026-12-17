"""body_state 存储（paths.V2_DATA_DIR / body_state.json，JSON 整体覆写）。

每 entity_id 独立一个 body state 条目；支持 get / upsert / apply_event_effects / advance / render_notes。
"""
from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from typing import Any, Dict, List, Mapping, Optional

import paths
from events.models import utcnow_iso


class BodyStateStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "body_state.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Dict[str, Any]] = {}
        self._load()

    # ---- IO ----

    def _load(self) -> None:
        with self._lock:
            self._data = {}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict):
                    self._data = raw
            except (OSError, json.JSONDecodeError):
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                with open(self._path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
            except OSError:
                pass

    # ---- 基础读写 ----

    def get(self, entity_id: str) -> Dict[str, Any]:
        """返回 entity_id 的 body state（不存在则返回新建的默认值副本，不持久化）。"""
        eid = str(entity_id or "").strip()
        if not eid:
            return self._default_state()
        with self._lock:
            state = self._data.get(eid)
            if state is None:
                return self._default_state()
            return copy.deepcopy(state)

    def upsert(self, entity_id: str, state: Mapping[str, Any]) -> Dict[str, Any]:
        eid = str(entity_id or "").strip()
        if not eid:
            raise ValueError("entity_id 不能为空")
        merged = self._default_state()
        merged.update({k: v for k, v in dict(state).items() if v is not None})
        with self._lock:
            self._data[eid] = merged
        self._save()
        return copy.deepcopy(merged)

    @staticmethod
    def _default_state() -> Dict[str, Any]:
        return {
            "heart_rate": 72,
            "temperature": 36.6,
            "breathing": 16,
            "fatigue": 0,          # 0-100, 0=精神饱满, 100=瘫倒
            "pain": {},             # {part: level 0-10}
            "injuries": [],         # [{part, severity, cause, source_event_id, created_at}]
            "sweat": "normal",      # none/light/heavy
            "awareness": "normal",  # normal/alert/cold/warm/fatigued
            "last_updated": utcnow_iso(),
        }

    # ---- 事件驱动修改 ----

    def apply_event_effects(
        self,
        entity_id: str,
        effect_key: str,
        *,
        body_part: Optional[str] = None,
        source_event_id: str = "",
        cause: str = "",
        cfg: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """根据 event_effects 配置修改该实体的身体状态。"""
        from features.body_state.config_loader import load_body_config
        cfg = cfg or load_body_config()
        effects = (cfg.get("event_effects") or {}).get(str(effect_key or ""))
        if not effects:
            return self.get(entity_id)

        state = self.get(entity_id)
        hr = float(state.get("heart_rate", 72))
        temp = float(state.get("temperature", 36.6))
        br = float(state.get("breathing", 16))
        fatigue = float(state.get("fatigue", 0))

        if "hr_delta" in effects:
            hr = _clamp(hr + float(effects["hr_delta"]), 30, 220)
        if "breathing_delta" in effects:
            br = _clamp(br + float(effects["breathing_delta"]), 6, 60)
        if "temp_delta" in effects:
            temp = _clamp(temp + float(effects["temp_delta"]), 33.0, 42.0)
        if "fatigue_delta" in effects:
            fatigue = _clamp(fatigue + float(effects["fatigue_delta"]), 0, 100)
        if "pain_delta" in effects and body_part:
            pain = dict(state.get("pain") or {})
            cur = float(pain.get(body_part, 0))
            pain[body_part] = int(_clamp(cur + float(effects["pain_delta"]), 0, 10))
            state["pain"] = pain
        if "injury_severity" in effects and body_part:
            injuries = list(state.get("injuries") or [])
            injuries.append({
                "part": body_part,
                "severity": int(_clamp(float(effects["injury_severity"]), 1, 10)),
                "cause": str(cause or effect_key),
                "source_event_id": str(source_event_id or ""),
                "created_at": utcnow_iso(),
                "injury_id": f"inj_{uuid.uuid4().hex[:10]}",
            })
            state["injuries"] = injuries
        if "sweat" in effects:
            state["sweat"] = str(effects["sweat"])
        if "awareness" in effects:
            state["awareness"] = str(effects["awareness"])

        state["heart_rate"] = hr
        state["temperature"] = temp
        state["breathing"] = br
        state["fatigue"] = fatigue
        state["last_updated"] = utcnow_iso()
        return self.upsert(entity_id, state)

    # ---- 缓慢恢复/恶化（每轮 advance）----

    def advance_body_state(
        self,
        entity_id: str,
        minutes_elapsed: float,
        *,
        weather_hint: str = "",
        cfg: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """时间推进后的缓慢恢复逻辑。不调 LLM，纯规则。"""
        from features.body_state.config_loader import load_body_config
        cfg = cfg or load_body_config()
        recovery = cfg.get("recovery") or {}

        state = self.get(entity_id)
        hours = max(0.0, float(minutes_elapsed) / 60.0)
        fatigue_per_hour = float(recovery.get("fatigue_per_hour", 8))
        pain_decay_per_hour = float(recovery.get("pain_decay_per_hour", 12))
        injury_decay_per_turn = float(recovery.get("injury_decay_per_turn", 2))

        # 心率 / 呼吸回归常态（缓慢）
        hr = float(state.get("heart_rate", 72))
        br = float(state.get("breathing", 16))
        temp = float(state.get("temperature", 36.6))
        fatigue = float(state.get("fatigue", 0))

        # 恢复率按小时缩放
        hr_rest_target = 72.0
        br_rest_target = 16.0
        hr = _approach(hr, hr_rest_target, rate=hours * 0.3)
        br = _approach(br, br_rest_target, rate=hours * 0.3)
        temp = _approach(temp, 36.6, rate=hours * 0.15)
        fatigue = _clamp(fatigue - hours * fatigue_per_hour, 0, 100)

        # 疼痛衰减
        pain = dict(state.get("pain") or {})
        new_pain: Dict[str, int] = {}
        for part, level in pain.items():
            decayed = _clamp(float(level) - hours * pain_decay_per_hour, 0, 10)
            if decayed >= 0.5:
                new_pain[part] = int(decayed)
        state["pain"] = new_pain

        # 旧伤 severity 缓慢下降
        injuries = list(state.get("injuries") or [])
        for inj in injuries:
            cur = float(inj.get("severity", 0))
            inj["severity"] = int(max(0, cur - injury_decay_per_turn))
        state["injuries"] = [i for i in injuries if float(i.get("severity", 0)) >= 1]

        # 天气影响：若命中 weather_awareness_hints，在 awareness 里保留 hint
        state["heart_rate"] = hr
        state["breathing"] = br
        state["temperature"] = temp
        state["fatigue"] = fatigue
        state["last_updated"] = utcnow_iso()

        # awareness 正常化
        if str(state.get("awareness") or "") not in ("cold", "warm", "alert"):
            if fatigue < 20:
                state["awareness"] = "normal"
            elif fatigue > 70:
                state["awareness"] = "fatigued"

        return self.upsert(entity_id, state)

    # ---- 语义化渲染（不暴露数字）----

    def render_body_notes(
        self,
        entity_id: str,
        *,
        weather_hint: str = "",
        cfg: Optional[Mapping[str, Any]] = None,
    ) -> List[str]:
        """把身体状态转成语义化描述行（不含任何原始数字）。"""
        from features.body_state.config_loader import load_body_config
        cfg = cfg or load_body_config()
        if not cfg.get("enabled", True):
            return []

        state = self.get(entity_id)
        notes: List[str] = []

        # 心率 / 呼吸 / 体温 → 标签
        hr = float(state.get("heart_rate", 72))
        hr_label = _classify_hr(hr, cfg)
        if hr_label:
            notes.append(hr_label)

        br = float(state.get("breathing", 16))
        br_label = _classify_breathing(br, cfg)
        if br_label and br_label != "平稳" and hr_label != br_label:
            notes.append(f"呼吸{br_label}")

        temp = float(state.get("temperature", 36.6))
        temp_label = _classify_temp(temp, cfg)
        if temp_label:
            notes.append(temp_label)

        fatigue = float(state.get("fatigue", 0))
        fatigue_label = _classify_fatigue(fatigue)
        if fatigue_label:
            notes.append(f"体力{fatigue_label}")

        # 疼痛 & 旧伤
        pain = dict(state.get("pain") or {})
        injuries = list(state.get("injuries") or [])
        injury_hints = _injuries_by_part(injuries)

        # 天气 → 旧伤触发
        weather_hints = cfg.get("weather_awareness_hints") or {}
        if weather_hint and weather_hint in weather_hints and injury_hints:
            hint = str(weather_hints[weather_hint])
            old_parts = list(injury_hints.keys())[:2]
            notes.append(f"{'、'.join(old_parts)}旧伤因{weather_hint}{hint}")

        # 当前疼痛（只提最明显部位，避免信息过载）
        if pain:
            sorted_parts = sorted(pain.items(), key=lambda kv: kv[1], reverse=True)
            top_part, top_level = sorted_parts[0]
            top_label = _classify_pain_level(top_level, cfg)
            if top_label and top_part in injury_hints:
                notes.append(f"{top_part}旧伤{top_label}")
            elif top_label:
                notes.append(f"{top_part}{top_label}")

        # sweat
        sweat = str(state.get("sweat") or "normal")
        if sweat == "heavy":
            notes.append("出汗明显")
        elif sweat == "light" and fatigue > 50:
            notes.append("有薄汗")

        # awareness
        aw = str(state.get("awareness") or "normal")
        if aw == "alert":
            notes.append("警觉状态")
        elif aw == "cold":
            notes.append("略感寒冷")
        elif aw == "warm":
            notes.append("身体发热")
        elif aw == "fatigued":
            notes.append("精神疲惫")

        return notes


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def _approach(current: float, target: float, rate: float) -> float:
    """以 rate 速率靠近 target（rate 越大拉得越快）。"""
    if current == target:
        return current
    delta = (target - current) * min(1.0, rate)
    return current + delta


def _classify_hr(hr: float, cfg: Mapping[str, Any]) -> str:
    ranges = cfg.get("hr_range") or {}
    for label, (lo, hi) in ranges.items():
        if lo <= hr <= hi:
            mapping = {"resting": "心率平稳", "normal": "心率正常", "elevated": "心率偏快", "stress": "心率偏快"}
            return mapping.get(label, "")
    if hr < 60:
        return "心率偏慢"
    return "心率偏快"


def _classify_breathing(br: float, cfg: Mapping[str, Any]) -> str:
    ranges = cfg.get("breathing_range") or {}
    for label, (lo, hi) in ranges.items():
        if lo <= br <= hi:
            mapping = {"calm": "平稳", "normal": "正常", "shallow": "偏浅", "rapid": "偏急"}
            return mapping.get(label, "")
    if br < 12:
        return "偏慢"
    return "偏急"


def _classify_temp(temp: float, cfg: Mapping[str, Any]) -> str:
    ranges = cfg.get("temp_range") or {}
    for label, (lo, hi) in ranges.items():
        if lo <= temp <= hi:
            mapping = {"normal": "体温正常", "warm": "体温偏高", "fever": "发烧中"}
            return mapping.get(label, "")
    if temp < 35.0:
        return "体温偏低"
    return "体温偏高"


def _classify_fatigue(fatigue: float) -> str:
    if fatigue < 15:
        return "充沛"
    if fatigue < 40:
        return "一般"
    if fatigue < 70:
        return "略累"
    if fatigue < 90:
        return "疲惫"
    return "耗尽"


def _classify_pain_level(level: float, cfg: Mapping[str, Any]) -> str:
    levels = cfg.get("pain_levels") or {}
    for label, (lo, hi) in levels.items():
        if lo <= level <= hi:
            mapping = {
                "minimal": "略有不适",
                "mild": "轻微疼痛",
                "moderate": "明显疼痛",
                "severe": "疼痛较重",
                "unbearable": "剧痛",
            }
            return mapping.get(label, "")
    if level <= 1:
        return "略有不适"
    return "剧痛"


def _injuries_by_part(injuries: List[Mapping[str, Any]]) -> Dict[str, List[Mapping[str, Any]]]:
    out: Dict[str, List[Mapping[str, Any]]] = {}
    for inj in injuries:
        part = str(inj.get("part") or "")
        if not part:
            continue
        out.setdefault(part, []).append(inj)
    return out
