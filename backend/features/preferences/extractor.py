"""偏好提取器（规则驱动，不调 LLM）。

从用户 message 识别"我喜欢XX""我爱吃XX""我讨厌XX""我不吃XX"等句式，
返回 preference candidate 列表。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

from features.preferences.config_loader import load_preferences_config


_TARGET_CHAR = r"[\u4e00-\u9fa5A-Za-z0-9·]{1,20}"


def _infer_category(target: str, cfg: Mapping[str, Any]) -> str:
    hints = cfg.get("category_hints") or {}
    for cat, keywords in hints.items():
        for kw in keywords:
            if str(kw) in str(target):
                return str(cat)
    return "other"


def _clean_target(raw: str, cfg: Mapping[str, Any]) -> Optional[str]:
    target = str(raw or "").strip()
    if not target or len(target) < 1:
        return None

    stop_words = set(cfg.get("stop_words") or [])

    # 整词黑名单
    if target in stop_words:
        return None

    # 循环裁剪尾部停用词
    changed = True
    while changed:
        changed = False
        for w in sorted(stop_words, key=lambda x: -len(x)):
            if target.endswith(w) and len(target) > len(w):
                target = target[: -len(w)].strip()
                changed = True
                break

    # 循环裁剪头部停用词
    changed = True
    while changed:
        changed = False
        for w in sorted(stop_words, key=lambda x: -len(x)):
            if target.startswith(w) and len(target) > len(w):
                target = target[len(w):].strip()
                changed = True
                break

    # 循环裁剪中间停用词（如 "辣的火锅" → "辣火锅" → 但"的"是单字，这里用整词替换）
    changed = True
    while changed:
        changed = False
        for w in sorted(stop_words, key=lambda x: -len(x)):
            if w in target and len(target) > len(w):
                # 只裁非首尾的中间停用词
                idx = target.find(w)
                if idx > 0 and idx + len(w) < len(target):
                    target = (target[:idx] + target[idx + len(w):]).strip()
                    changed = True
                    break

    # 再做一轮首尾裁剪
    changed = True
    while changed:
        changed = False
        for w in sorted(stop_words, key=lambda x: -len(x)):
            if target.endswith(w) and len(target) > len(w):
                target = target[: -len(w)].strip()
                changed = True
                break
            if target.startswith(w) and len(target) > len(w):
                target = target[len(w):].strip()
                changed = True
                break

    if not target or len(target) < 1:
        return None

    if target in stop_words:
        return None

    # 纯数字跳过
    if target.replace("·", "").replace(" ", "").isdigit():
        return None

    return target


def extract_preferences(
    message: str,
    cfg: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """从用户 message 中提取偏好 candidates。"""
    text = str(message or "")
    if not text.strip():
        return []

    config = cfg or load_preferences_config()
    if not config.get("enabled", True):
        return []

    candidates: List[Dict[str, Any]] = []
    seen_pairs: set = set()  # (polarity, target) 去重
    patterns = config.get("patterns") or {}

    for polarity, tmpl_list in patterns.items():
        for tmpl in sorted(tmpl_list or [], key=len, reverse=True):
            if "{target}" not in str(tmpl):
                continue
            escaped = re.escape(str(tmpl)).replace(
                re.escape("{target}"), "(" + _TARGET_CHAR + ")"
            )
            try:
                pat = re.compile(escaped)
            except re.error:
                continue

            for m in pat.finditer(text):
                raw_target = m.group(1).strip()
                clean = _clean_target(raw_target, config)
                if not clean:
                    continue
                pair = (str(polarity), clean)
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                category = _infer_category(clean, config)
                candidates.append({
                    "target_name": clean,
                    "polarity": str(polarity),
                    "category": category,
                })

    return candidates
