"""计划/约定提取器（规则驱动，不调 LLM）。

核心设计：
- goal / location / time 全部从 hints 词表扫描得到（不依赖模板捕获组的脏数据）
- 模板匹配只用于确认"有计划意图"，同一句归一化后只产出 1 个主计划
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

from features.plans.config_loader import load_plans_config


def _scan_time(text: str, cfg: Mapping[str, Any]) -> str:
    time_words = list(cfg.get("time_words") or [])
    # 按长度降序匹配（优先长的词如"星期三"而非"三"）
    for tw in sorted(time_words, key=len, reverse=True):
        if tw in text:
            return tw
    return ""


def _scan_goal(text: str, cfg: Mapping[str, Any]) -> str:
    goal_hints = list(cfg.get("goal_hints") or [])
    for gh in sorted(goal_hints, key=len, reverse=True):
        if gh in text:
            return gh
    return ""


def _scan_location(text: str, cfg: Mapping[str, Any]) -> str:
    loc_hints = list(cfg.get("location_hints") or [])
    for lh in sorted(loc_hints, key=len, reverse=True):
        if lh in text:
            return lh
    return ""


def _has_create_intent(text: str, cfg: Mapping[str, Any]) -> bool:
    """检查消息是否包含"创建计划"意图（模板匹配 OR hints 同时命中 goal/location）。"""
    create_patterns = cfg.get("patterns", {}).get("create") or []
    for tmpl in create_patterns:
        if "{goal}" not in str(tmpl) and "{location}" not in str(tmpl) and "{time}" not in str(tmpl):
            continue
        escaped = re.escape(str(tmpl))
        placeholder_map = {
            "{goal}": r"[\u4e00-\u9fa5A-Za-z0-9·]{1,15}",
            "{location}": r"[\u4e00-\u9fa5A-Za-z0-9·]{1,15}",
            "{time}": r"[\u4e00-\u9fa5A-Za-z0-9·]{1,10}",
        }
        for ph, capture in placeholder_map.items():
            escaped = escaped.replace(re.escape(ph), capture)
        try:
            if re.search(escaped, text):
                return True
        except re.error:
            continue

    # 兜底：如果同时命中 goal_hints + location_hints（或 time），也视为有计划意图
    goal = _scan_goal(text, cfg)
    loc = _scan_location(text, cfg)
    time = _scan_time(text, cfg)
    if goal and (loc or time):
        return True
    if loc and time:
        return True

    return False


def extract_plan_candidates(
    message: str,
    cfg: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """从用户 message 中提取计划 candidates。

    归一化策略：同一句消息只产出 1 个主计划。
    """
    text = str(message or "")
    if not text.strip():
        return []

    config = cfg or load_plans_config()
    if not config.get("enabled", True):
        return []

    if not _has_create_intent(text, config):
        return []

    # 归一化：从 hints 词表扫描 goal/location/time
    goal = _scan_goal(text, config)
    location = _scan_location(text, config)
    time_text = _scan_time(text, config)

    # 至少要有 goal 或 location 才算有效计划
    if not goal and not location:
        return []

    return [{
        "goal": goal,
        "location": location,
        "planned_time_text": time_text,
    }]


def extract_all_plan_candidates(
    message: str,
    cfg: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """从用户 message 中提取所有计划 candidates（多个不同意图时）。

    当消息中包含多个不同的计划请求（不同 goal 或 location）时，
    本函数返回多条。对于 MVP 的常见"一起去吃饭"类对话，
    extract_plan_candidates（归一化单条）更合适。
    """
    text = str(message or "")
    if not text.strip():
        return []

    config = cfg or load_plans_config()
    if not config.get("enabled", True):
        return []

    # 尝试找出多个不同的 goal/location 组合
    goals_found = []
    for gh in sorted(config.get("goal_hints") or [], key=len, reverse=True):
        if gh in text and gh not in goals_found:
            goals_found.append(gh)

    locations_found = []
    for lh in sorted(config.get("location_hints") or [], key=len, reverse=True):
        if lh in text and lh not in locations_found:
            locations_found.append(lh)

    # 如果只有一个 goal/location，直接走归一化单条
    if len(goals_found) <= 1 and len(locations_found) <= 1:
        return extract_plan_candidates(message, config)

    # 多个组合：生成所有 (goal, location) 对
    candidates: List[Dict[str, Any]] = []
    seen: set = set()
    time_text = _scan_time(text, config)

    for g in goals_found or [""]:
        for l in locations_found or [""]:
            if not g and not l:
                continue
            key = f"{g}|{l}|{time_text}"
            if key in seen:
                continue
            seen.add(key)
            candidates.append({
                "goal": g,
                "location": l,
                "planned_time_text": time_text,
            })

    return candidates


def check_status_change(
    message: str,
    cfg: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    """检查消息是否包含确认/完成/取消关键词。

    返回：None / "confirmed" / "completed" / "cancelled"
    """
    text = str(message or "").strip()
    if not text:
        return None

    config = cfg or load_plans_config()
    patterns = config.get("patterns") or {}

    confirm_words = patterns.get("confirm") or []
    complete_words = patterns.get("complete") or []
    cancel_words = patterns.get("cancel") or []

    for w in cancel_words:
        if str(w) in text:
            return "cancelled"
    for w in complete_words:
        if str(w) in text:
            return "completed"
    for w in confirm_words:
        if len(text) <= 10 and str(w) in text:
            return "confirmed"
        if text.startswith(str(w)):
            return "confirmed"

    return None
