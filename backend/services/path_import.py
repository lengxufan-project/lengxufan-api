"""POST /api/import/from_path 的路径白名单与静默导入。

边界：
- 只允许用户桌面下指定的几个旧数据目录（及其子路径），其余一律 403；
- 源目录只读：不修改、不移动、不删除任何源文件；
- 复用 migrate_old_data 的台账逻辑，重复调用只处理新增/变更文件。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Mapping, Optional, Tuple

from migrate_old_data import (
    DEFAULT_DATA_DIR,
    DEFAULT_SOURCES,
    TEXT_SUFFIXES,
    TRUNCATE_KEEP_CHARS,
    OldDataMigrator,
    _decode,
)


class PathImportError(Exception):
    def __init__(self, message: str, status_code: int = 403):
        super().__init__(message)
        self.status_code = status_code


class WorldFileError(Exception):
    """GET /api/world/file 的读取错误（带 HTTP 状态码）。"""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


# 白名单：9 个旧数据源（目录与单文件）。其子路径自动允许。
ALLOWED_ROOTS: Tuple[str, ...] = tuple(DEFAULT_SOURCES)


def _raw_parts(text: str) -> List[str]:
    return [part for part in text.replace("\\", "/").split("/") if part]


def _is_within(candidate: str, root: str) -> bool:
    try:
        common = os.path.commonpath([
            os.path.normcase(candidate),
            os.path.normcase(root),
        ])
    except ValueError:
        return False
    return common == os.path.normcase(root)


def resolve_allowed_path(raw: Any, *, extra_roots: Tuple[str, ...] = ()) -> str:
    """校验并返回真实绝对路径；越界一律抛 403。

    拒绝：空值、NUL、相对路径、`..` 任意位置、无盘符/盘符劫持、UNC、
    白名单目录之外的路径。`extra_roots` 用于把 World 工作区追加进白名单。
    """
    text = str(raw or "").strip()
    if not text:
        raise PathImportError("path 不能为空", 400)
    if "\x00" in text:
        raise PathImportError("path 含非法字符", 400)
    if ".." in _raw_parts(text):
        raise PathImportError("path 不允许包含 ..", 403)

    drive, tail = os.path.splitdrive(text)
    if not drive or not os.path.isabs(text) or not tail[:1] in {"\\", "/"}:
        raise PathImportError("path 必须是带盘符的绝对路径", 403)
    if text.startswith(("\\\\", "//")):
        raise PathImportError("不支持 UNC 网络路径", 403)

    candidate = os.path.realpath(os.path.abspath(os.path.normpath(text)))
    if not _is_within(candidate, os.path.realpath(drive + os.sep)):
        raise PathImportError("path 越出盘符根目录", 403)

    for root in tuple(ALLOWED_ROOTS) + tuple(extra_roots):
        if _is_within(candidate, os.path.realpath(root)):
            return candidate

    raise PathImportError(
        "路径不在允许的桌面目录白名单内（仅允许世界引擎、小说创作、zl(jxj)/小说、"
        "Self、沉渊系列内容版、沉渊系列卡片版、knowledge-base 及两个单文件）",
        403,
    )


def normalize_paths(payload: Any) -> List[str]:
    """从 {path} / {paths} 取出并逐个校验。"""
    raw = payload
    if isinstance(payload, Mapping):
        if "paths" in payload:
            raw = payload.get("paths")
        else:
            raw = [payload.get("path")] if payload.get("path") is not None else []
    if isinstance(raw, str):
        raw_items = [raw]
    elif isinstance(raw, (list, tuple)):
        raw_items = list(raw)
    else:
        raise PathImportError("path 必须是字符串，或 paths 是字符串数组", 400)
    if not raw_items:
        raise PathImportError("path/paths 不能为空", 400)
    if len(raw_items) > 50:
        raise PathImportError("单次最多 50 个路径", 413)
    return [resolve_allowed_path(item) for item in raw_items]


def count_markdown(world_dir: str) -> int:
    total = 0
    for root, _dirs, files in os.walk(world_dir):
        total += sum(1 for name in files if name.lower().endswith(".md"))
    return total


def import_from_paths(
    paths: Any,
    *,
    data_dir: Optional[str] = None,
    world_dir: Optional[str] = None,
    ledger_path: Optional[str] = None,
    entity_service: Any = None,
) -> Dict[str, Any]:
    validated = normalize_paths(paths)
    base = os.path.abspath(data_dir or os.environ.get("VB_V2_DATA_DIR") or DEFAULT_DATA_DIR)
    world = os.path.abspath(
        world_dir or os.environ.get("VB_WORLD_DIR") or os.path.join(base, "world")
    )
    missing = [path for path in validated if not os.path.exists(path)]
    if missing:
        raise PathImportError(f"路径不存在: {missing[0]}", 404)

    migrator = OldDataMigrator(
        data_dir=base,
        world_dir=world,
        ledger_path=ledger_path or os.path.join(base, "migration_ledger.json"),
        sources=validated,
        dry_run=False,
        limit_files=0,       # 不设文件数上限
        max_total_mb=0,      # 不设总大小上限
        entity_service=entity_service,
    )
    report = migrator.run()

    entities_total = 0
    if entity_service is not None:
        try:
            entities_total = len(entity_service.public_views())
        except Exception:
            entities_total = 0

    return {
        "imported": int(report.get("imported") or 0),
        "skipped_non_text": int(report.get("skipped_non_text") or 0),
        "truncated": len(report.get("truncated_files") or []),
        "errors": len(report.get("errors") or []) + len(report.get("undecodable") or []),
        "entities_total": entities_total,
        "unchanged": int(report.get("unchanged") or 0),
        "md_total": count_markdown(world),
        "categories": dict(report.get("category_counts") or {}),
        "paths": validated,
        "world_dir": world,
        "written": list(report.get("written") or []),
    }


def resolve_world_file_path(raw: Any, *, world_dir: str) -> str:
    """校验 `GET /api/world/file?path=` 并返回可读的绝对路径。

    - 绝对路径：沿用 from_path 白名单（9 个桌面源 + World 工作区）；
    - 相对路径：只允许解析到 World 工作区内部；
    - 两种情况都先做 `..` / NUL 检查，再用 realpath 防符号链接跳出去。
    """
    text = str(raw or "").strip()
    if not text:
        raise WorldFileError("path 不能为空", 400)
    if "\x00" in text:
        raise WorldFileError("path 含非法字符", 400)
    if ".." in _raw_parts(text):
        raise WorldFileError("path 不允许包含 ..", 403)

    workspace = os.path.realpath(world_dir)
    if os.path.splitdrive(text)[0] or os.path.isabs(text):
        try:
            absolute = resolve_allowed_path(text, extra_roots=(world_dir,))
        except PathImportError as exc:
            raise WorldFileError(str(exc), exc.status_code) from exc
    else:
        absolute = os.path.realpath(os.path.abspath(os.path.join(workspace, text)))
        if not _is_within(absolute, workspace):
            raise WorldFileError("path 越出 World 工作区", 403)

    if not os.path.exists(absolute):
        raise WorldFileError("文件不存在", 404)
    if not os.path.isfile(absolute):
        raise WorldFileError("path 不是文件", 400)
    if not absolute.lower().endswith(TEXT_SUFFIXES):
        raise WorldFileError("仅支持 .md / .txt 文本文件", 415)
    return absolute


def read_world_file(raw: Any, *, world_dir: str) -> Dict[str, Any]:
    """读取世界树节点正文；超阈值截断并返回 truncated 标记，不报错。"""
    absolute = resolve_world_file_path(raw, world_dir=world_dir)
    try:
        with open(absolute, "rb") as f:
            raw_bytes = f.read()
    except OSError as exc:
        raise WorldFileError(f"文件读取失败: {exc}", 500) from exc

    text, encoding = _decode(raw_bytes)
    if text is None:
        raise WorldFileError("文件无法按 UTF-8/GBK 解码", 415)

    truncated = len(text) > TRUNCATE_KEEP_CHARS
    content = text[:TRUNCATE_KEEP_CHARS] if truncated else text
    workspace = os.path.realpath(world_dir)
    world_path = ""
    if _is_within(absolute, workspace):
        world_path = os.path.relpath(absolute, workspace).replace("\\", "/")

    return {
        "path": str(raw),
        "absolute_path": absolute,
        "world_path": world_path,
        "content": content,
        "truncated": truncated,
        "chars": len(text),
        "encoding": encoding,
    }


__all__ = [
    "ALLOWED_ROOTS",
    "DEFAULT_DATA_DIR",
    "PathImportError",
    "WorldFileError",
    "import_from_paths",
    "normalize_paths",
    "read_world_file",
    "resolve_allowed_path",
    "resolve_world_file_path",
]
