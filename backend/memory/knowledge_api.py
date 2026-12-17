"""常识检索占位接口。

**占位实现**：只在本地 JSON 里做关键词匹配，不连接任何外部检索服务。
命中返回本地条目，未命中返回 None，由模型自行发挥。

接入点：orchestrator 组装上下文时调用 query_knowledge(message)，
把命中的 fact 交给 prompt_builder 注入；本模块不读取实体秘密。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Mapping, Optional

_KNOWLEDGE_FILE = os.path.join(os.path.dirname(__file__), "knowledge_samples.json")


def _load_entries() -> List[Dict[str, Any]]:
    try:
        with open(_KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except (OSError, ValueError):
        return []
    entries = payload.get("entries") if isinstance(payload, Mapping) else None
    return [dict(item) for item in (entries or []) if isinstance(item, Mapping)]


def query_knowledge(
    query: str,
    category: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """按查询文本/类别检索本地常识；命中返回条目，未命中返回 None。"""
    text = str(query or "").strip()
    if not text:
        return None
    wanted = str(category or "").strip().lower()
    for entry in _load_entries():
        if wanted and str(entry.get("category") or "").lower() != wanted:
            continue
        keywords = [str(item) for item in (entry.get("keywords") or [])]
        if any(keyword in text for keyword in keywords):
            return {
                "id": str(entry.get("id") or ""),
                "category": str(entry.get("category") or ""),
                "fact": str(entry.get("fact") or ""),
            }
    return None
