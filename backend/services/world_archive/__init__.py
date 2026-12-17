"""world_archive —— 实体 Markdown 双模绑定 + 世界目录操作包。

公开符号：EntityMarkdownService, WorldArchiveError 以及路径/frontmatter 辅助函数。
"""
from __future__ import annotations

from .errors import WorldArchiveError
from .frontmatter import (
    BODY_PLACEHOLDER,
    META_KEYS,
    VISUAL_KEYS,
    _atomic_write_bytes,
    _first_heading,
    _is_empty,
    _iso_from_ns,
    _now_local_iso,
    _parse_since,
    _read_frontmatter,
    _read_text_with_bom,
    _reject_sensitive,
    _reject_sensitive_body,
    _reject_unsafe_strings,
    _render_frontmatter,
    _split_frontmatter,
    _split_frontmatter_prefix,
    _utcnow_iso,
    _validate_parsed_types,
    _validate_types,
)
from .path_utils import (
    DRAFT_LAYER,
    ENTITY_ID_PATTERN,
    MAX_ENTITY_NAME,
    MAX_TREE_DEPTH,
    TREE_CACHE_SECONDS,
    TYPE_DIRS,
    _canonical_dir,
    _count_markdown,
    _db_entity_id,
    _entity_type_of,
    _file_entity_id,
    _hash_file,
    _is_writable_dir,
    _is_within,
    _iter_markdown,
    _iter_root_markdown,
    _realpath,
    _rel_posix,
)
from .service import EntityMarkdownService

__all__ = [
    "EntityMarkdownService",
    "WorldArchiveError",
    # 常量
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
