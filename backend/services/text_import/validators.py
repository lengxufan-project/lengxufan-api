"""text_import —— 常量与 LLM 客户端。"""
from __future__ import annotations

import os
from typing import Any, Callable, Mapping, Optional, Sequence


MAX_FILES = 10
MAX_FILE_CHARS = 20000
MAX_TOTAL_CHARS = 200000
RULE_CONFIDENCE = 0.5

LLM_SYSTEM_PROMPT = (
    "你是世界设定解析器，从文本提取实体（角色/势力）、种族、属性、关系，返回严格 JSON。"
    "只输出一个 JSON 对象，不要输出解释、Markdown 或代码块。"
    "schema: {\"entities\":[{\"name\":\"\",\"type\":\"character|faction\","
    "\"race\":\"\",\"moral_spectrum\":\"\",\"faction\":\"\",\"attributes\":{},"
    "\"confidence\":0.0}],\"relations\":[{\"source\":\"\",\"target\":\"\","
    "\"type\":\"\",\"reason\":\"\",\"confidence\":0.0}]}"
)

FACTION_KEYWORDS = ("宗", "门", "派", "学院", "帮", "会", "盟", "教", "族", "阁")


def default_llm_client(messages: Sequence[Mapping[str, str]]) -> str:
    """使用现有 OpenAI 兼容适配器；无 Key 时直接返回空串，触发规则降级。"""
    try:
        from api.model_registry import MODEL_REGISTRY
        from api.siliconflow_adapter import call_ai
    except Exception:
        return ""

    for config in sorted(MODEL_REGISTRY, key=lambda item: item.get("priority", 99)):
        key = os.environ.get(config.get("key_env", ""), config.get("default_key", ""))
        if not key:
            continue
        try:
            result = call_ai(
                list(messages),
                key,
                config["api_url"],
                config["model"],
                max_tokens=2000,
                temperature=0.1,
                retries=0,
            )
        except Exception:
            continue
        if result and "……" not in result:
            return str(result)
    return ""
