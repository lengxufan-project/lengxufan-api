"""text_import —— 极简文本导入：规则解析优先可用，LLM 失败自动降级。

对外重导出：TextImportService, TextImportError, default_llm_client 等。
"""
from __future__ import annotations

from services.text_import.service import (  # noqa: F401
    TextImportError,
    TextImportService,
)
from services.text_import.validators import (  # noqa: F401
    FACTION_KEYWORDS,
    MAX_FILE_CHARS,
    MAX_FILES,
    MAX_TOTAL_CHARS,
    RULE_CONFIDENCE,
    default_llm_client,
)

__all__ = [
    "TextImportService",
    "TextImportError",
    "default_llm_client",
    "MAX_FILES",
    "MAX_FILE_CHARS",
    "MAX_TOTAL_CHARS",
    "RULE_CONFIDENCE",
    "FACTION_KEYWORDS",
]
