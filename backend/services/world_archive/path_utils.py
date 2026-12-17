"""路径安全 / 文件扫描 / 实体 ID 映射 —— 纯函数。"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from typing import Any, List, Mapping, Optional


# ---- 常量 ----

MAX_ENTITY_NAME = 80
MAX_TREE_DEPTH = 8
TREE_CACHE_SECONDS = 3.0
ENTITY_ID_PATTERN = re.compile(
    r"^(character|user|item|faction):[A-Za-z0-9_\-\u4e00-\u9fff]+$"
)
FILE_ID_PATTERN = re.compile(
    r"^(character|user|item|faction)_[A-Za-z0-9_\-\u4e00-\u9fff]+$"
)
TYPE_DIRS = {"character": "characters", "faction": "factions", "user": "characters", "item": "characters"}
DRAFT_LAYER = "_Old_Draft"


# ---- 路径安全 ----

def _canonical_dir(path: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(str(path))))


def _realpath(path: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(str(path))))


def _is_within(root: str, path: str) -> bool:
    root = _realpath(root)
    target = _realpath(path)
    try:
        return os.path.commonpath([root, target]) == root
    except ValueError:
        return False


def _is_writable_dir(path: str) -> bool:
    if not os.path.isdir(path):
        return False
    fd, probe = tempfile.mkstemp(prefix=".write_probe_", dir=path)
    try:
        os.close(fd)
        return True
    except OSError:
        return False
    finally:
        try:
            os.unlink(probe)
        except OSError:
            pass


# ---- Markdown 扫描 ----

def _count_markdown(directory: str) -> int:
    if not os.path.isdir(directory):
        return 0
    return sum(1 for name in os.listdir(directory) if name.lower().endswith(".md"))


def _iter_markdown(directory: str, *, recursive: bool = False) -> List[str]:
    if not os.path.isdir(directory):
        return []
    results: List[str] = []
    for root, dirs, files in os.walk(directory):
        dirs.sort()
        for name in sorted(files):
            if name.lower().endswith(".md"):
                results.append(os.path.join(root, name))
        if not recursive:
            break
    return results


def _iter_root_markdown(world_dir: str) -> List[str]:
    if not os.path.isdir(world_dir):
        return []
    return [
        os.path.join(world_dir, name)
        for name in sorted(os.listdir(world_dir))
        if name.lower().endswith(".md")
        and os.path.isfile(os.path.join(world_dir, name))
    ]


def _hash_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _rel_posix(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace("\\", "/")


# ---- 实体 ID 映射 ----

def _file_entity_id(entity_id: str) -> str:
    return str(entity_id).replace(":", "_")


def _db_entity_id(file_entity_id: str) -> Optional[str]:
    value = str(file_entity_id or "").strip()
    if ENTITY_ID_PATTERN.fullmatch(value):
        return value
    if FILE_ID_PATTERN.fullmatch(value):
        entity_type, slug = value.split("_", 1)
        if entity_type in ("character", "user", "item", "faction"):
            return f"{entity_type}:{slug}"
    return None


def _entity_type_of(payload: Mapping[str, Any], folder_type: str) -> str:
    entity_type = str(payload.get("entity_type") or "").strip().lower()
    if entity_type in ("character", "faction", "user", "item"):
        return entity_type
    entity_id = _db_entity_id(str(payload.get("entity_id") or ""))
    if entity_id:
        return entity_id.split(":", 1)[0]
    return folder_type
