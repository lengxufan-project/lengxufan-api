"""entity_markdown —— 向后兼容重导出垫片。

所有实现已迁到 services/world_archive/ 包；外部 import 保持不变。
"""
from __future__ import annotations

from services.world_archive import (  # noqa: F401
    BODY_PLACEHOLDER,
    DRAFT_LAYER,
    ENTITY_ID_PATTERN,
    EntityMarkdownService,
    META_KEYS,
    MAX_ENTITY_NAME,
    MAX_TREE_DEPTH,
    TREE_CACHE_SECONDS,
    TYPE_DIRS,
    VISUAL_KEYS,
    WorldArchiveError,
)

__all__ = [
    "EntityMarkdownService",
    "WorldArchiveError",
    "MAX_ENTITY_NAME",
    "MAX_TREE_DEPTH",
    "TREE_CACHE_SECONDS",
    "ENTITY_ID_PATTERN",
    "DRAFT_LAYER",
    "TYPE_DIRS",
    "META_KEYS",
    "VISUAL_KEYS",
    "BODY_PLACEHOLDER",
]
