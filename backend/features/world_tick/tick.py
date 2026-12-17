"""world_tick 最小事件生成器。

在 orchestrator.handle_chat 每轮时间推进后被调用；
根据当前 scene + character_life + 配置轻规则，
生成一条不依赖主角决定的合理世界动态，
通过 EventService 追加 action_type="world_tick" 的事件。
不启动后台线程；频率由配置控制。
"""
from __future__ import annotations

import random
import re
import uuid
from typing import Any, Dict, List, Mapping, Optional

from events.models import InitiatorKind
from features.character_life.service import get_character_life
from features.world_tick.config_loader import load_world_tick_config


# location → 关键词词表（粗略匹配，不做语义分析）
_LOCATION_KEYWORDS: Dict[str, List[str]] = {
    "307室": ["宿舍", "室", "床", "书桌"],
    "306": ["宿舍", "室"],
    "307": ["宿舍", "室"],
    "图书馆": ["图书馆", "自习", "翻书", "书架"],
    "食堂": ["食堂", "吃饭", "窗口", "饭菜"],
    "教室": ["教室", "上课", "黑板", "课桌"],
    "走廊": ["走廊", "脚步", "路过"],
    "操场": ["操场", "跑步", "打球", "训练"],
    "大门": ["大门", "门卫", "进出"],
}


def _location_blob(location: str) -> str:
    """把 location 映射成匹配词 blob，供 life 文本关键词重叠检测。"""
    loc = str(location or "").strip()
    blob = {loc}
    for key, kws in _LOCATION_KEYWORDS.items():
        if key in loc or loc in key:
            blob.update(kws)
    # 通用关键词
    blob.update(["回", "去", "在", "里", "上", "到"])
    return " ".join(blob)


def _match_life_text(char_life: Mapping[str, Any], location: str) -> Optional[str]:
    """从 character_life 的 duties / schedule / goals 里找和 location 匹配的文本片段。

    不调 LLM，纯关键词重叠。返回命中的 life 片段或 None。
    """
    blob = _location_blob(location)
    keywords = [w for w in re.findall(r"[\u4e00-\u9fa5]{2,}", blob)]

    candidates: List[str] = []
    # duties
    for item in char_life.get("duties") or []:
        candidates.append(str(item))
    # schedule values
    for item in (char_life.get("schedule") or {}).values():
        candidates.append(str(item))
    # goals
    for item in char_life.get("goals") or []:
        candidates.append(str(item))

    matched: List[str] = []
    for text in candidates:
        if not text.strip():
            continue
        if any(kw in text for kw in keywords):
            matched.append(text)

    if not matched:
        return None
    # 取最长（信息密度最高）的一条
    matched.sort(key=lambda x: -len(x))
    return matched[0]


def _generate_from_life(char_life: Mapping[str, Any], location: str) -> Optional[Dict[str, Any]]:
    """基于 character_life 生成一条 world_tick payload；返回 None 表示无匹配。

    source="life"：life 绑定生成。
    """
    matched = _match_life_text(char_life, location)
    if matched is None:
        return None

    # 简单润色：把命中的 life 片段包装成 world_tick summary
    summary = f"{location}里，{matched}"
    return {
        "category": "life_bound",
        "location": location,
        "visibility": "medium",
        "summary": summary,
        "variables": {"matched_text": matched},
        "source": "life",
    }


def _pick(category: str, location: str, cfg: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """按 category + location 生成一条世界动态 payload；返回 None 表示本轮跳过。"""
    templates = cfg.get("templates") or {}
    samples = cfg.get("sample_details") or {}
    template = str(templates.get(category) or "").strip()
    if not template:
        return None

    # 为所有模板变量填默认值
    variables: Dict[str, str] = {}
    variables["location"] = location or "未知地点"
    # 从模板里找占位符
    placeholders = set()
    for match in re.finditer(r"\{(\w+)\}", template):
        placeholders.add(match.group(1))

    for ph in placeholders:
        pool = samples.get(ph) if isinstance(samples.get(ph), list) else None
        if pool:
            variables[ph] = str(random.choice(pool))
        else:
            variables[ph] = ""

    try:
        summary = template.format(**variables)
    except (KeyError, IndexError, ValueError):
        return None

    visibility = "low"
    if category == "personnel":
        visibility = "medium"
    elif category == "environment":
        visibility = "low"

    return {
        "category": category,
        "location": location,
        "visibility": visibility,
        "summary": summary,
        "variables": variables,
        "source": "fallback",
    }


def maybe_emit_world_tick(
    *,
    events_service: Any,
    scene_state: Mapping[str, Any],
    char_id: Optional[str] = None,
    thread_id: str = "main",
    char_life: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """按当前 scene + 配置规则生成 world_tick 事件并追加到 EventService。

    返回 list[event_dict]（本轮追加的 world_tick 事件）；
    空列表表示本轮未生成任何事件。

    优先级：character_life 匹配（source=life） > 模板回退（source=fallback）。
    硬约束：
    - 不调用任何模型 API；
    - 不读取 secrets；
    - 不替主角做决定；
    - 只走 EventService.append_event 追加；
    - 空场景 / 无配置 / 配置关闭 → 直接返回空列表，不报错。
    """
    result: List[Dict[str, Any]] = []

    cfg = load_world_tick_config()
    if not cfg.get("enabled", True):
        return result

    max_events = cfg.get("max_per_turn", 1) or 0
    if max_events <= 0:
        return result

    location = str(scene_state.get("location") or "").strip()
    if not location:
        return result  # 空 location 不生成

    char_life_data = char_life or (get_character_life(char_id) if char_id else None)
    dependency_level = 1
    if isinstance(char_life_data, Mapping):
        try:
            dependency_level = int(char_life_data.get("dependency_level", 1))
        except (TypeError, ValueError):
            dependency_level = 1

    # 简单概率：dependency_level 2+ 时更容易触发 world_tick
    if dependency_level >= 3:
        probability = 0.8
    elif dependency_level >= 2:
        probability = 0.6
    else:
        probability = 0.4
    if random.random() > probability:
        return result

    # ---- 优先走 character_life 绑定 ----
    life_payload: Optional[Dict[str, Any]] = None
    if isinstance(char_life_data, Mapping):
        life_payload = _generate_from_life(char_life_data, location)

    if life_payload is not None and max_events >= 1:
        try:
            event = events_service.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.SYSTEM,
                action=life_payload["summary"],
                action_type="world_tick",
                thread_id=str(thread_id or "main"),
                payload=life_payload,
            )
        except Exception:
            pass
        else:
            result.append(life_payload)
            max_events -= 1

    # ---- 剩余配额走模板回退 ----
    categories = list(cfg.get("categories") or [])
    if not categories or max_events <= 0:
        return result

    count = min(max_events, len(categories))
    chosen_cats = random.sample(categories, count)

    for category in chosen_cats:
        payload = _pick(category, location, cfg)
        if payload is None:
            continue
        action = payload["summary"]

        try:
            events_service.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.SYSTEM,
                action=action,
                action_type="world_tick",
                thread_id=str(thread_id or "main"),
                payload=payload,
            )
        except Exception:
            continue
        result.append(payload)

    return result
