"""behavior_intent extractor —— 规则驱动，不调 LLM。"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Tuple


def extract_intents(text: str, cfg: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """从 user message 里提取行为意图。

    返回 [{intent_key, behavior, contact_type, is_contact, matched_pattern, match_pos}]
    去重：同一 intent_key 只保留第一个命中。
    """
    msg = str(text or "")
    if not msg:
        return []

    ext = cfg.get("extractor") or {}
    case_sensitive = bool(ext.get("case_sensitive", False))
    min_match = int(ext.get("min_match_chars", 2))

    haystack = msg if case_sensitive else msg.lower()

    results: List[Dict[str, Any]] = []
    seen = set()
    for intent_key, info in (cfg.get("intents") or {}).items():
        if intent_key in seen:
            continue
        patterns = info.get("patterns") or []
        for p in patterns:
            needle = str(p)
            if len(needle) < min_match:
                continue
            needle_search = needle if case_sensitive else needle.lower()
            idx = haystack.find(needle_search)
            if idx >= 0:
                results.append({
                    "intent_key": intent_key,
                    "behavior": info.get("behavior"),
                    "contact_type": info.get("contact_type", ""),
                    "is_contact": bool(info.get("is_contact", False)),
                    "matched_pattern": needle,
                    "match_pos": idx,
                })
                seen.add(intent_key)
                break

    # 按 match_pos 排序（先出现的在前）
    results.sort(key=lambda r: r["match_pos"])
    return results
