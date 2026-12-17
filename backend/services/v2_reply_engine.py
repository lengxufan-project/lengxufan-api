"""v2 可选的 LLM 回复引擎。

它只能看到 orchestrator 组装好的公开上下文（公开档案 + 主观认知 + 带锚点记忆），
无法访问 entities 的 secrets / identity_core。
"""
from __future__ import annotations

import threading
from typing import Mapping, Optional

from api.router import router as model_router
from services.prompt_builder import build_v2_system_prompt


class LLMReplyEngine:
    """通过现有多平台 ModelRouter 生成角色回复。"""

    def __call__(self, context: Mapping[str, Any]) -> str:
        prompt = self._build_system_prompt(context)
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": str(context.get("message") or "")},
        ]
        reply = model_router.call(messages)
        return str(reply or "").strip()

    def _build_system_prompt(self, context: Mapping[str, Any]) -> str:
        """Prompt 组装统一走 services.prompt_builder，避免 orchestrator 拼字符串。"""
        return build_v2_system_prompt(context)


_ENGINE_LOCK = threading.Lock()
_ENGINE: Optional[LLMReplyEngine] = None


def get_llm_reply_engine() -> LLMReplyEngine:
    global _ENGINE
    if _ENGINE is None:
        with _ENGINE_LOCK:
            if _ENGINE is None:
                _ENGINE = LLMReplyEngine()
    return _ENGINE
