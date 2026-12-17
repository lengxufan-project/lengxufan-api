"""EntityMarkdownService —— 实体 Markdown 双模绑定 + 世界目录操作。

所有路径/文件/frontmatter/校验辅助函数均来自同包兄弟模块。
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import yaml

from entities import (
    EntityAlreadyExists,
    EntityNotFound,
    EntityService,
    IdentityCore,
)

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
    _realpath,
    _rel_posix,
)


class EntityMarkdownService:
    def __init__(
        self,
        *,
        entities: EntityService,
        world_dir: str,
        db_path: str = "",
        relations_service: Any = None,
        sync_ledger_path: str = "",
    ):
        self._entities = entities
        self._db_path = str(db_path or "")
        self._relations_service = relations_service
        # world/sync 的增量台账：rel_path -> 上次同步的 SHA-256。
        default_ledger = (
            os.path.join(os.path.dirname(self._db_path), "world_sync_ledger.json")
            if self._db_path
            else os.path.join(world_dir, ".world_sync_ledger.json")
        )
        self._sync_ledger_path = str(sync_ledger_path or default_ledger)
        self._lock = threading.RLock()
        self.world_dir = _canonical_dir(world_dir)
        self._world_dir_display = os.path.abspath(os.path.normpath(str(world_dir)))
        self._tree_cache: Optional[Tuple[float, Dict[str, Any]]] = None
        self._ensure_layout()

    # ---- 世界目录配置 ----

    def set_world_dir(self, world_dir: str) -> Dict[str, Any]:
        path = str(world_dir or "").strip()
        if not path:
            raise WorldArchiveError("world_dir 不能为空", 400)
        if "\x00" in path:
            raise WorldArchiveError("world_dir 含非法字符", 400)
        raw_parts = path.replace("\\", "/").split("/")
        if ".." in raw_parts:
            raise WorldArchiveError("world_dir 不允许包含 ..", 400)
        normalized = os.path.normpath(path)
        if not os.path.isabs(normalized):
            raise WorldArchiveError("world_dir 必须是绝对路径", 400)
        parent = os.path.dirname(normalized)
        if not os.path.isdir(parent):
            raise WorldArchiveError("world_dir 的父目录不存在", 400)
        if not _is_writable_dir(parent):
            raise WorldArchiveError("world_dir 的父目录不可写", 400)
        if os.path.exists(normalized) and not os.path.isdir(normalized):
            raise WorldArchiveError("world_dir 已存在且不是目录", 400)
        if os.path.islink(normalized) or _realpath(normalized) != os.path.normcase(
            os.path.abspath(normalized)
        ):
            raise WorldArchiveError("world_dir 不允许是符号链接或 junction", 400)

        with self._lock:
            os.makedirs(normalized, exist_ok=True)
            for name in ("characters", "factions", "scenes"):
                os.makedirs(os.path.join(normalized, name), exist_ok=True)
            self.world_dir = _canonical_dir(normalized)
            self._world_dir_display = os.path.abspath(normalized)
            self._tree_cache = None
            if not _is_writable_dir(self.world_dir):
                raise WorldArchiveError("world_dir 不可写", 400)
            return self.config()

    def config(self) -> Dict[str, Any]:
        root = self.world_dir
        exists = os.path.isdir(root)
        return {
            "world_dir": self._world_dir_display,
            "exists": exists,
            "writable": bool(exists and _is_writable_dir(root)),
            "file_counts": {
                name: _count_markdown(os.path.join(root, name)) if exists else 0
                for name in ("characters", "factions", "scenes")
            },
        }

    # ---- 实体创建 / 读取 / 更新 ----

    def create(
        self,
        *,
        name: str,
        entity_type: str,
        public_attributes: Optional[Mapping[str, Any]] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        name = str(name or "").strip()
        if not name:
            raise WorldArchiveError("name 不能为空", 400)
        if len(name) > MAX_ENTITY_NAME:
            raise WorldArchiveError(f"name 过长（最多 {MAX_ENTITY_NAME} 字）", 400)
        if "\n" in name or "\r" in name:
            raise WorldArchiveError("name 不能包含换行", 400)

        entity_type = str(entity_type or "").strip().lower()
        if entity_type not in {"character", "faction"}:
            raise WorldArchiveError("entity_type 只支持 character 或 faction", 400)

        attrs = self._validate_attributes(public_attributes)
        faction_path = self._validate_faction_path(attrs.get("faction_path"))
        entity_id = f"{entity_type}:{self._slugify(name)}"

        with self._lock:
            if self._entities.has_entity(entity_id):
                raise WorldArchiveError(f"实体已存在: {entity_id}", 409)

            path, rel_path = self._choose_create_path(
                entity_id, entity_type=entity_type, faction_path=faction_path,
                overwrite=overwrite,
            )
            text = self._render(
                entity_id=entity_id,
                entity_type=entity_type,
                name=name,
                attrs=attrs,
            )
            file_existed = os.path.exists(path)
            try:
                self._atomic_write(path, text)
            except Exception as exc:
                raise WorldArchiveError(f"Markdown 写入失败: {exc}", 500) from exc

            try:
                view = self._entities.create_entity(
                    entity_id=entity_id,
                    entity_type=entity_type,
                    name=name,
                    gender="未知",
                    identity_core=IdentityCore(
                        real_name=name,
                        real_identity="世界档案占位身份，待权威登记。",
                        verified=False,
                        source="world_archive",
                    ),
                    secrets={},
                    public_attributes=attrs,
                    metadata=self._file_metadata(path, rel_path, text, faction_path),
                )
            except EntityAlreadyExists as exc:
                if not file_existed:
                    self._remove_quietly(path)
                raise WorldArchiveError(str(exc), 409) from exc
            except Exception:
                if not file_existed:
                    self._remove_quietly(path)
                raise
            self._tree_cache = None

        return {
            "version": "v2",
            "entity": view,
            "markdown_path": rel_path,
        }

    def markdown(self, entity_id: str) -> str:
        entity_id = str(entity_id or "").strip()
        self._validate_entity_id(entity_id)
        with self._lock:
            if not self._entities.has_entity(entity_id):
                raise WorldArchiveError(f"实体不存在: {entity_id}", 404)
            path = self._locate_path(entity_id)
            if path is None:
                raise WorldArchiveError(f"Markdown 档案不存在: {entity_id}", 404)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as exc:
                raise WorldArchiveError(f"Markdown 读取失败: {exc}", 500) from exc

    def update(
        self,
        entity_id: str,
        *,
        public_attributes: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        entity_id = str(entity_id or "").strip()
        self._validate_entity_id(entity_id)
        attrs = self._validate_attributes(public_attributes)
        if not attrs:
            raise WorldArchiveError("public_attributes 不能为空", 400)
        if "faction_path" in attrs:
            self._validate_faction_path(attrs["faction_path"])

        with self._lock:
            try:
                current_view = self._entities.public_view(entity_id)
            except EntityNotFound as exc:
                raise WorldArchiveError(str(exc), 404) from exc

            try:
                updated_view = self._entities.update_profile(
                    entity_id,
                    public_attributes=attrs,
                )
            except EntityNotFound as exc:
                raise WorldArchiveError(str(exc), 404) from exc
            except Exception as exc:
                raise WorldArchiveError(f"实体属性更新失败: {exc}", 400) from exc

            path = self._locate_path(entity_id)
            markdown_created = False
            try:
                if path is not None and os.path.exists(path):
                    with open(path, "r", encoding="utf-8") as f:
                        original = f.read()
                    text = self._patch_markdown(original=original, view=updated_view)
                    rel_path = _rel_posix(path, self.world_dir)
                else:
                    faction_path = updated_view.get("public_attributes", {}).get("faction_path")
                    path, rel_path = self._choose_create_path(
                        entity_id,
                        entity_type=str(updated_view["entity_type"]),
                        faction_path=self._validate_faction_path(faction_path),
                        overwrite=True,
                    )
                    text = self._render(
                        entity_id=entity_id,
                        entity_type=str(updated_view["entity_type"]),
                        name=str(updated_view.get("name") or ""),
                        attrs=updated_view.get("public_attributes") or {},
                    )
                    markdown_created = True
                self._atomic_write(path, text)
                self._entities.update_profile(
                    entity_id,
                    metadata=self._file_metadata(
                        path, rel_path, text,
                        updated_view.get("public_attributes", {}).get("faction_path"),
                    ),
                )
            except WorldArchiveError:
                raise
            except Exception as exc:
                try:
                    self._entities.update_profile(
                        entity_id,
                        public_attributes=current_view.get("public_attributes") or {},
                    )
                except Exception:
                    pass
                raise WorldArchiveError(f"Markdown 同步失败: {exc}", 500) from exc
            self._tree_cache = None

        return {
            "version": "v2",
            "entity": updated_view,
            "markdown_path": rel_path,
            "markdown_created": markdown_created,
            "updated_fields": sorted(attrs.keys()),
        }

    # ---- 反向扫描 ----

    def rescan(self, *, full: bool = False) -> Dict[str, Any]:
        started = time.monotonic()
        result: Dict[str, Any] = {
            "scanned": 0,
            "added": 0,
            "updated": 0,
            "unchanged": 0,
            "skipped": [],
            "conflicts": [],
            "db_path": self._db_path,
            "elapsed_ms": 0,
        }
        seen_rel_paths = set()

        with self._lock:
            self._ensure_layout()
            for path in sorted(_iter_markdown(self.world_dir, recursive=True)):
                rel_path = _rel_posix(path, self.world_dir)
                if rel_path.startswith("scenes/"):
                    result["skipped"].append({
                        "file": rel_path,
                        "reason": "场景目录暂不参与实体反扫",
                    })
                    continue
                if rel_path.startswith(f"{DRAFT_LAYER}/"):
                    seen_rel_paths.add(rel_path)
                    result["skipped"].append({
                        "file": rel_path,
                        "reason": "旧数据草稿层不参与实体反扫",
                    })
                    continue
                seen_rel_paths.add(rel_path)
                result["scanned"] += 1
                folder = rel_path.split("/", 1)[0]
                entity_type = {"characters": "character", "factions": "faction"}.get(
                    folder, ""
                )
                try:
                    outcome = self._rescan_file(
                        path=path, rel_path=rel_path, entity_type=entity_type,
                        full=full, result=result,
                    )
                    result[outcome] += 1
                except Exception as exc:
                    result["skipped"].append({
                        "file": rel_path,
                        "reason": str(exc) or exc.__class__.__name__,
                    })

            result["updated"] += self._mark_missing_files(seen_rel_paths)
            self._tree_cache = None

        result["elapsed_ms"] = int((time.monotonic() - started) * 1000)
        return result

    def _rescan_file(
        self,
        *,
        path: str,
        rel_path: str,
        entity_type: str,
        full: bool,
        result: Dict[str, Any],
    ) -> str:
        stat = os.stat(path)
        existing = self._find_by_world_file(rel_path)
        stored = (existing or {}).get("metadata") or {}

        if (
            not full
            and existing is not None
            and stored.get("world_mtime") == stat.st_mtime_ns
            and stored.get("world_size") == stat.st_size
        ):
            return "unchanged"

        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

        if (
            not full
            and existing is not None
            and stored.get("world_hash") == digest
        ):
            self._entities.update_profile(
                str(existing["entity_id"]),
                metadata={"world_mtime": stat.st_mtime_ns, "world_size": stat.st_size},
            )
            return "updated"

        parsed = self._parse_markdown(text, folder_type=entity_type)
        if parsed is None:
            raise WorldArchiveError("YAML frontmatter 或实体标题无法解析")

        attrs, type_issues = _validate_parsed_types(parsed["public_attributes"])
        for issue in type_issues:
            result["conflicts"].append({
                "entity_id": parsed.get("entity_id") or "",
                "file": rel_path,
                "field": issue["field"],
                "old_value": None,
                "new_value": issue["value"],
                "reason": issue["reason"],
            })

        entity_id = parsed.get("entity_id")
        record = None
        if entity_id:
            record = self._entities.public_view(entity_id) if self._entities.has_entity(entity_id) else None
        if record is None:
            record = self._find_by_name(str(parsed.get("entity_type") or entity_type), parsed["name"])
        if record is None:
            record = self._find_by_filename(rel_path)

        metadata = self._file_metadata(
            path, rel_path, text, parsed.get("faction_path")
        )

        if record is None:
            entity_id = parsed.get("entity_id") or self._next_entity_id(
                entity_type, parsed["name"]
            )
            self._entities.create_entity(
                entity_id=entity_id,
                entity_type=parsed.get("entity_type") or entity_type,
                name=parsed["name"],
                gender=str(parsed.get("gender") or "未知"),
                identity_core=IdentityCore(
                    real_name=parsed["name"],
                    real_identity="世界档案反扫占位身份，待权威登记。",
                    verified=False,
                    source="world_rescan",
                ),
                secrets={},
                public_attributes=attrs,
                metadata=metadata,
            )
            return "added"

        entity_id = str(record["entity_id"])
        old_attrs = dict(record.get("public_attributes") or {})
        for key, new_value in attrs.items():
            old_value = old_attrs.get(key)
            if old_value is not None and not _is_empty(old_value) and old_value != new_value:
                result["conflicts"].append({
                    "entity_id": entity_id,
                    "file": rel_path,
                    "field": key,
                    "old_value": old_value,
                    "new_value": new_value,
                })
        if parsed["name"] != record.get("name"):
            result["conflicts"].append({
                "entity_id": entity_id,
                "file": rel_path,
                "field": "name",
                "old_value": record.get("name"),
                "new_value": parsed["name"],
                "note": "实体名不可由文件改写，仅记录冲突",
            })

        self._entities.update_profile(
            entity_id,
            public_attributes=attrs,
            metadata=metadata,
        )
        return "updated"

    def _mark_missing_files(self, seen_rel_paths: set) -> int:
        changed = 0
        for view in self._entities.public_views():
            metadata = self._entities.metadata_view(str(view["entity_id"]))
            rel_path = str(metadata.get("world_file") or "")
            if not rel_path or rel_path in seen_rel_paths:
                continue
            if str(metadata.get("world_root") or "") != self._world_dir_display:
                continue
            absolute = os.path.abspath(os.path.join(self.world_dir, rel_path))
            if not _is_within(self.world_dir, absolute):
                continue
            if os.path.exists(absolute) or metadata.get("source_missing"):
                continue
            self._entities.update_profile(str(view["entity_id"]), metadata={"source_missing": True})
            changed += 1
        return changed

    # ---- SHA-256 增量同步 ----

    def sync(self) -> Dict[str, Any]:
        """扫描工作区，按 SHA-256 只处理新增/变更/删除的文件。"""
        started = time.monotonic()
        with self._lock:
            self._ensure_layout()
            previous = self._load_sync_ledger()
            current: Dict[str, str] = {}
            paths: Dict[str, str] = {}
            for path in sorted(_iter_markdown(self.world_dir, recursive=True)):
                rel_path = _rel_posix(path, self.world_dir)
                if rel_path.startswith("scenes/") or rel_path.startswith(f"{DRAFT_LAYER}/"):
                    continue
                try:
                    current[rel_path] = _hash_file(path)
                except OSError:
                    continue
                paths[rel_path] = path

            added = sorted(rel for rel in current if rel not in previous)
            changed = sorted(
                rel for rel in current
                if rel in previous and previous[rel] != current[rel]
            )
            removed = sorted(rel for rel in previous if rel not in current)
            result: Dict[str, Any] = {
                "changed": [],
                "added": [],
                "removed": removed,
                "unchanged": sorted(rel for rel in current if rel not in added and rel not in changed),
                "conflicts": [],
                "errors": [],
                "ledger": self._sync_ledger_path,
                "elapsed_ms": 0,
            }

            for rel_path in added + changed:
                bucket = "added" if rel_path in added else "changed"
                result[bucket].append(rel_path)
                folder = rel_path.split("/", 1)[0]
                entity_type = {"characters": "character", "factions": "faction"}.get(folder, "")
                try:
                    self._rescan_file(
                        path=paths[rel_path],
                        rel_path=rel_path,
                        entity_type=entity_type,
                        full=True,
                        result=result,
                    )
                except Exception as exc:
                    result["errors"].append({
                        "file": rel_path,
                        "reason": str(exc) or exc.__class__.__name__,
                    })

            self._mark_missing_files(set(current))
            self._save_sync_ledger(current)
            self._tree_cache = None

        result["elapsed_ms"] = int((time.monotonic() - started) * 1000)
        return result

    def _load_sync_ledger(self) -> Dict[str, str]:
        path = self._sync_ledger_path
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                payload = json.load(f)
        except (OSError, ValueError):
            return {}
        entries = payload.get("entries") if isinstance(payload, Mapping) else None
        if not isinstance(entries, Mapping):
            return {}
        return {
            str(key): str(value)
            for key, value in entries.items()
            if isinstance(key, str) and isinstance(value, str)
        }

    def _save_sync_ledger(self, entries: Mapping[str, str]) -> None:
        path = self._sync_ledger_path
        directory = os.path.dirname(path)
        if not directory:
            return
        try:
            os.makedirs(directory, exist_ok=True)
            tmp_path = path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(
                    {"version": 1, "updated_at": _utcnow_iso(), "entries": dict(entries)},
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        except OSError:
            pass

    # ---- 文件树 ----

    def tree(self) -> Dict[str, Any]:
        with self._lock:
            now = time.monotonic()
            if self._tree_cache and now - self._tree_cache[0] <= TREE_CACHE_SECONDS:
                return copy.deepcopy(self._tree_cache[1])

            counts = {"dirs": 0, "files": 0}
            root_node = self._scan_tree(self.world_dir, relative="", depth=0, counts=counts)
            payload = {
                "root": root_node,
                "counts": counts,
                "scanned_at": _utcnow_iso(),
            }
            self._tree_cache = (now, payload)
            return copy.deepcopy(payload)

    def _scan_tree(self, directory: str, *, relative: str, depth: int, counts: Dict[str, int]) -> Dict[str, Any]:
        name = os.path.basename(directory) or os.path.basename(self.world_dir)
        node: Dict[str, Any] = {
            "name": name,
            "path": relative,
            "type": "dir",
            "children": [],
        }
        if depth >= MAX_TREE_DEPTH:
            return node

        try:
            entries = sorted(
                os.scandir(directory),
                key=lambda item: (not item.is_dir(follow_symlinks=False), item.name.lower()),
            )
        except OSError:
            return node

        for entry in entries:
            child_relative = f"{relative}/{entry.name}" if relative else entry.name
            try:
                if entry.is_dir(follow_symlinks=False):
                    child = self._scan_tree(
                        entry.path,
                        relative=child_relative,
                        depth=depth + 1,
                        counts=counts,
                    )
                    counts["dirs"] += 1
                    node["children"].append(child)
                elif entry.name.lower().endswith(".md") and entry.is_file(follow_symlinks=False):
                    child = self._file_node(entry.path, child_relative)
                    counts["files"] += 1
                    node["children"].append(child)
            except OSError:
                continue
        return node

    def _file_node(self, path: str, relative: str) -> Dict[str, Any]:
        entity_id = None
        entity_type = None
        display_name = None
        source_missing = False
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
            frontmatter, _body = _split_frontmatter(text)
            if frontmatter is not None:
                payload = yaml.safe_load(frontmatter)
                if isinstance(payload, Mapping):
                    entity_id = _db_entity_id(str(payload.get("entity_id") or ""))
                    entity_type = _entity_type_of(payload, relative)
                    display_name = str(payload.get("name") or "").strip() or None
            if display_name is None:
                heading = _first_heading(text)
                display_name = heading
        except Exception:
            display_name = display_name or os.path.splitext(os.path.basename(path))[0]
        if entity_id and self._entities.has_entity(entity_id):
            source_missing = bool(self._entities.metadata_view(entity_id).get("source_missing"))
        return {
            "name": os.path.basename(path),
            "path": relative,
            "type": "file",
            "entity_id": entity_id,
            "entity_type": entity_type,
            "display_name": display_name,
            "source_missing": source_missing,
        }

    def entity_detail(self, entity_id: str) -> Dict[str, Any]:
        entity_id = str(entity_id or "").strip()
        self._validate_entity_id(entity_id)
        with self._lock:
            if not self._entities.has_entity(entity_id):
                raise WorldArchiveError(f"实体不存在: {entity_id}", 404)
            view = self._entities.public_view(entity_id)
            attrs = view.get("public_attributes") or {}
            visual = {key: str(attrs.get(key) or "") for key in VISUAL_KEYS}
            metadata = self._entities.metadata_view(entity_id)
            path = self._locate_path(entity_id)
            rel_path = metadata.get("world_file") or (
                _rel_posix(path, self.world_dir) if path else None
            )
            file_info = {
                "path": rel_path,
                "exists": bool(path and os.path.exists(path)),
                "mtime": None,
                "hash": None,
            }
            source = "db"
            if file_info["exists"]:
                stat = os.stat(path)
                file_info["mtime"] = _iso_from_ns(stat.st_mtime_ns)
                file_info["hash"] = _hash_file(path)
                source = "file"
            relations = []
            try:
                relations = self._relations_list(entity_id)
            except Exception:
                relations = []
            return {
                "entity": dict(view, visual=visual),
                "file": file_info,
                "relations": relations,
                "source": source,
                "source_missing": bool(metadata.get("source_missing")),
            }

    def _relations_list(self, entity_id: str) -> List[Dict[str, Any]]:
        service = getattr(self, "_relations_service", None)
        if service is None:
            return []
        return service.list_relations(source=entity_id, limit=200).get("items", [])

    # ---- 文件操作 ----

    def mkdir(self, path: str) -> Dict[str, Any]:
        rel = self._normalize_rel(path)
        target = self._resolve_rel(rel)
        with self._lock:
            if os.path.exists(target):
                raise WorldArchiveError(f"目录已存在: {rel}", 409)
            os.makedirs(target, exist_ok=False)
            self._tree_cache = None
        return {"path": rel, "created": True}

    def move(self, source: str, target_dir: str) -> Dict[str, Any]:
        src_rel = self._normalize_rel(source)
        dst_dir_rel = self._normalize_rel(target_dir) if target_dir else ""
        src = self._resolve_rel(src_rel)
        dst_dir = self._resolve_rel(dst_dir_rel)
        with self._lock:
            if not os.path.exists(src):
                raise WorldArchiveError(f"源路径不存在: {src_rel}", 404)
            if not os.path.isdir(dst_dir):
                raise WorldArchiveError(f"目标目录不存在: {dst_dir_rel}", 404)
            destination = os.path.join(dst_dir, os.path.basename(src))
            if os.path.exists(destination):
                raise WorldArchiveError(f"目标已存在: {_rel_posix(destination, self.world_dir)}", 409)
            if not _is_within(self.world_dir, destination):
                raise WorldArchiveError("目标路径越界", 400)
            os.rename(src, destination)
            moved = []
            if os.path.isdir(destination):
                for md_path in _iter_markdown(destination, recursive=True):
                    moved.append(self._reindex_moved_file(md_path))
            elif destination.lower().endswith(".md"):
                moved.append(self._reindex_moved_file(destination))
            self._tree_cache = None
        return {
            "source": src_rel,
            "path": _rel_posix(destination, self.world_dir),
            "updated_entities": [item for item in moved if item],
        }

    def rename(self, path: Any, new_name: Any) -> Dict[str, Any]:
        src_rel = self._normalize_rel(path)
        if not src_rel.lower().endswith(".md"):
            raise WorldArchiveError("只允许重命名 .md 文件", 400)

        name = str(new_name or "").strip()
        if not name:
            raise WorldArchiveError("new_name 不能为空", 400)
        if "\x00" in name or "\n" in name or "\r" in name:
            raise WorldArchiveError("new_name 含非法字符", 400)
        if name in {".", ".."} or re.search(r'[\\/:*?"<>|]', name):
            raise WorldArchiveError("new_name 只能是纯文件名", 400)
        if not name.lower().endswith(".md"):
            name += ".md"
        if len(name) > 160:
            raise WorldArchiveError("new_name 过长（最多 160 字符）", 400)

        parent_rel = os.path.dirname(src_rel).replace("\\", "/")
        new_rel = f"{parent_rel}/{name}" if parent_rel else name
        src = self._resolve_rel(src_rel)
        destination = self._resolve_rel(new_rel)
        if not _is_within(self.world_dir, destination):
            raise WorldArchiveError("目标路径越界", 400)

        with self._lock:
            if not os.path.exists(src):
                raise WorldArchiveError(f"源路径不存在: {src_rel}", 404)
            if not os.path.isfile(src):
                raise WorldArchiveError("只允许重命名文件", 400)
            if os.path.exists(destination):
                raise WorldArchiveError(f"目标已存在: {new_rel}", 409)

            os.rename(src, destination)
            updated_entities: List[str] = []
            try:
                try:
                    raw, _bom, _text = _read_text_with_bom(destination)
                    payload = _read_frontmatter(destination)
                except Exception:
                    payload, raw = None, b""
                entity_id = None
                if isinstance(payload, Mapping):
                    entity_id = _db_entity_id(str(payload.get("entity_id") or ""))
                if entity_id and raw and self._entities.has_entity(entity_id):
                    metadata = self._file_metadata_bytes(
                        destination, new_rel, raw,
                        faction_path=self._faction_path_for(entity_id, new_rel),
                    )
                    self._entities.update_profile(entity_id, metadata=metadata)
                    updated_entities.append(entity_id)
            finally:
                self._tree_cache = None

        return {
            "source": src_rel,
            "path": new_rel,
            "updated_entities": updated_entities,
        }

    def _reindex_moved_file(self, path: str) -> Optional[str]:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        frontmatter, body = _split_frontmatter(text)
        if frontmatter is None:
            return None
        payload = yaml.safe_load(frontmatter)
        if not isinstance(payload, Mapping):
            return None
        entity_id = _db_entity_id(str(payload.get("entity_id") or ""))
        if not entity_id or not self._entities.has_entity(entity_id):
            return None
        new_path = _rel_posix(path, self.world_dir)
        parent = os.path.dirname(new_path).replace("\\", "/")
        entity_type = str(payload.get("entity_type") or "character")
        new_faction_path = "" if parent == TYPE_DIRS.get(entity_type, "characters") else parent
        updated = dict(payload)
        updated["faction_path"] = new_faction_path
        new_text = _render_frontmatter(updated) + body
        self._atomic_write(path, new_text)
        self._entities.update_profile(
            entity_id,
            public_attributes={"faction_path": new_faction_path},
            metadata=self._file_metadata(
                path, new_path, new_text, new_faction_path
            ),
        )
        return entity_id

    def delete(self, path: str, *, recursive: bool = False) -> Dict[str, Any]:
        rel = self._normalize_rel(path)
        target = self._resolve_rel(rel)
        with self._lock:
            if not os.path.exists(target):
                raise WorldArchiveError(f"路径不存在: {rel}", 404)
            marked: List[str] = []
            if os.path.isdir(target):
                if not recursive:
                    raise WorldArchiveError("删除目录需要 recursive=true", 400)
                for md_path in _iter_markdown(target, recursive=True):
                    entity_id = self._mark_missing_for_file(md_path)
                    if entity_id:
                        marked.append(entity_id)
                shutil.rmtree(target)
            else:
                entity_id = self._mark_missing_for_file(target)
                if entity_id:
                    marked.append(entity_id)
                os.unlink(target)
            self._tree_cache = None
        return {"path": rel, "deleted": True, "marked_source_missing": marked}

    def _mark_missing_for_file(self, path: str) -> Optional[str]:
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError:
            return None
        frontmatter, _body = _split_frontmatter(text)
        if frontmatter is None:
            return None
        try:
            payload = yaml.safe_load(frontmatter)
        except yaml.YAMLError:
            return None
        if not isinstance(payload, Mapping):
            return None
        entity_id = _db_entity_id(str(payload.get("entity_id") or ""))
        if entity_id and self._entities.has_entity(entity_id):
            self._entities.update_profile(entity_id, metadata={"source_missing": True})
            return entity_id
        return None

    def changes(self, since: str) -> Dict[str, Any]:
        since_ts = _parse_since(since)
        changed = []
        for path in _iter_markdown(self.world_dir, recursive=True):
            rel_path = _rel_posix(path, self.world_dir)
            if rel_path.startswith("scenes/"):
                continue
            stat = os.stat(path)
            if stat.st_mtime < since_ts:
                continue
            changed.append({
                "path": rel_path,
                "mtime": _iso_from_ns(stat.st_mtime_ns),
                "size": stat.st_size,
            })
        changed.sort(key=lambda item: item["path"])
        return {
            "since": since,
            "changed": changed,
            "count": len(changed),
            "scanned_at": _utcnow_iso(),
        }

    def open_folder(self, path: Any = None) -> Dict[str, Any]:
        raw = str(path or "").strip()
        rel = self._normalize_rel(raw) if raw else ""
        target = self._resolve_rel(rel)
        if not os.path.exists(target):
            raise WorldArchiveError("目录不存在", 404)
        if not os.path.isdir(target):
            raise WorldArchiveError("只允许打开目录，不能打开文件", 400)

        try:
            if os.name == "nt":
                os.startfile(target)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(
                    ["open", target],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                subprocess.Popen(
                    ["xdg-open", target],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except Exception as exc:
            raise WorldArchiveError(f"打开目录失败: {exc}", 500) from exc

        platform = "windows" if os.name == "nt" else ("macos" if sys.platform == "darwin" else "linux")
        return {
            "opened": True,
            "path": rel or ".",
            "platform": platform,
        }

    def update_body(
        self,
        entity_id: str,
        *,
        content: Any,
        expected_hash: Any = None,
        mode: Any = "replace",
        base_mtime: Any = None,
    ) -> Dict[str, Any]:
        entity_id = str(entity_id or "").strip()
        self._validate_entity_id(entity_id)

        body_mode = str(mode or "replace").strip().lower()
        if body_mode not in {"replace", "append"}:
            raise WorldArchiveError("mode 只支持 replace 或 append", 400)
        if not isinstance(content, str):
            raise WorldArchiveError("content 必须是字符串", 400)
        if not content.strip():
            raise WorldArchiveError("content 不能为空", 400)
        _reject_sensitive_body(content, entity_id)

        with self._lock:
            if not self._entities.has_entity(entity_id):
                raise WorldArchiveError(f"实体不存在: {entity_id}", 404)
            path = self._locate_path(entity_id)
            if not path or not os.path.isfile(path):
                raise WorldArchiveError("实体没有对应的 Markdown 档案", 404)

            raw, bom, text = _read_text_with_bom(path)
            prefix, body = _split_frontmatter_prefix(text)
            if prefix is None:
                raise WorldArchiveError("档案缺少 YAML frontmatter，拒绝写回正文", 400)

            current_hash = hashlib.sha256(raw).hexdigest()
            stat = os.stat(path)
            current_mtime = _iso_from_ns(stat.st_mtime_ns)

            expected = str(expected_hash or "").strip()
            if expected:
                if expected != current_hash:
                    raise WorldArchiveError(
                        "文件已被外部修改，请先刷新",
                        409,
                        payload={
                            "code": "stale_write",
                            "current_hash": current_hash,
                            "current_mtime": current_mtime,
                            "current_size": stat.st_size,
                        },
                    )
            elif base_mtime is not None and str(base_mtime).strip():
                try:
                    base_ts = _parse_since(base_mtime)
                except WorldArchiveError:
                    raise WorldArchiveError(
                        "base_mtime 必须是 ISO 时间或秒级时间戳", 400
                    ) from None
                if abs(stat.st_mtime - base_ts) > 1.0:
                    raise WorldArchiveError(
                        "文件已被外部修改，请先刷新",
                        409,
                        payload={
                            "code": "stale_write",
                            "current_hash": current_hash,
                            "current_mtime": current_mtime,
                            "current_size": stat.st_size,
                        },
                    )
            else:
                raise WorldArchiveError(
                    "expected_hash 或 base_mtime 至少提供一个，用于 stale 校验", 400
                )

            newline = "\r\n" if "\r\n" in text else "\n"
            normalized = content.replace("\r\n", "\n").replace("\r", "\n")
            normalized = normalized.replace("\n", newline)
            if body_mode == "replace":
                new_body = newline + normalized
            else:
                separator = "" if body.endswith(("\n", "\r")) else newline
                new_body = body + separator + normalized

            new_raw = bom + (prefix + new_body).encode("utf-8")
            _atomic_write_bytes(path, new_raw)
            self._tree_cache = None

            stat = os.stat(path)
            rel_path = _rel_posix(path, self.world_dir)
            metadata = self._file_metadata_bytes(
                path, rel_path, new_raw,
                faction_path=self._faction_path_for(entity_id, rel_path),
            )
            self._entities.update_profile(entity_id, metadata=metadata)
            return {
                "entity_id": entity_id,
                "path": rel_path,
                "hash": metadata["world_hash"],
                "mtime": _iso_from_ns(stat.st_mtime_ns),
                "size": stat.st_size,
                "mode": body_mode,
            }

    # ---- Markdown 渲染 / 更新 ----

    def _render(self, *, entity_id: str, entity_type: str, name: str, attrs: Mapping[str, Any]) -> str:
        payload = self._frontmatter_payload(
            entity_id=entity_id, entity_type=entity_type, name=name, attrs=attrs
        )
        body = f"# {name}\n\n{BODY_PLACEHOLDER}\n"
        return _render_frontmatter(payload) + "\n" + body

    def _frontmatter_payload(
        self,
        *,
        entity_id: str,
        entity_type: str,
        name: str,
        attrs: Mapping[str, Any],
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "entity_id": _file_entity_id(entity_id),
            "entity_type": entity_type,
            "name": name,
        }
        for key in ("race", "moral_spectrum", "faction", "faction_path", "tags"):
            if key in attrs and attrs[key] is not None:
                payload[key] = copy.deepcopy(attrs[key])
        for key, value in attrs.items():
            if key in payload or key in META_KEYS:
                continue
            payload[key] = copy.deepcopy(value)
        payload["updated_at"] = _now_local_iso()
        return payload

    def _patch_markdown(self, *, original: str, view: Mapping[str, Any]) -> str:
        attrs = view.get("public_attributes") or {}
        payload = self._frontmatter_payload(
            entity_id=str(view.get("entity_id") or ""),
            entity_type=str(view.get("entity_type") or "character"),
            name=str(view.get("name") or ""),
            attrs=attrs,
        )
        block = _render_frontmatter(payload)
        frontmatter, body = _split_frontmatter(original)
        if frontmatter is None:
            body = "\n" + original
        return block + body

    # ---- 解析（rescan 用，不调 LLM） ----

    def _parse_markdown(self, text: str, *, folder_type: str) -> Optional[Dict[str, Any]]:
        frontmatter, body = _split_frontmatter(text)
        payload: Dict[str, Any] = {}
        if frontmatter is not None:
            try:
                loaded = yaml.safe_load(frontmatter)
            except yaml.YAMLError as exc:
                raise WorldArchiveError(f"YAML frontmatter 解析失败: {exc}", 400) from exc
            if loaded is not None and not isinstance(loaded, Mapping):
                raise WorldArchiveError("YAML frontmatter 必须是映射", 400)
            payload = dict(loaded or {})

        name = str(payload.get("name") or "").strip() or _first_heading(body or text)
        if not name:
            return None

        entity_id = _db_entity_id(str(payload.get("entity_id") or ""))
        resolved_type = _entity_type_of(payload, folder_type or "character")
        attrs = {
            key: copy.deepcopy(value)
            for key, value in payload.items()
            if key not in META_KEYS
        }
        return {
            "entity_id": entity_id,
            "entity_type": resolved_type,
            "name": name,
            "gender": payload.get("gender"),
            "faction_path": payload.get("faction_path"),
            "public_attributes": attrs,
        }

    # ---- 路径与原子写入 ----

    def _ensure_layout(self) -> None:
        os.makedirs(self.world_dir, exist_ok=True)
        for name in ("characters", "factions", "scenes"):
            os.makedirs(os.path.join(self.world_dir, name), exist_ok=True)

    def _slugify(self, name: str) -> str:
        chars = [ch if (ch.isalnum() or ch in {"_", "-"}) else "_" for ch in name.strip()]
        slug = re.sub(r"_+", "_", "".join(chars)).strip("_-")
        if not slug:
            slug = "entity_" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:10]
        return slug[:40]

    @staticmethod
    def _validate_entity_id(entity_id: str) -> None:
        if not ENTITY_ID_PATTERN.fullmatch(entity_id):
            raise WorldArchiveError(
                "entity_id 不合法：只允许 character|user|item|faction:安全字符，"
                "禁止路径分隔符、.. 与绝对路径",
                400,
            )

    @staticmethod
    def _validate_faction_path(value: Any) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            raise WorldArchiveError("faction_path 必须是字符串", 400)
        if "\x00" in value or "\n" in value or "\r" in value:
            raise WorldArchiveError("faction_path 含非法字符", 400)
        if value.strip() in ("", "."):
            return ""
        if value.startswith("/") or re.match(r"^[A-Za-z]:", value):
            raise WorldArchiveError("faction_path 必须是相对路径", 400)
        parts = value.replace("\\", "/").split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise WorldArchiveError("faction_path 不允许空段、. 或 ..", 400)
        if any(any(ord(ch) < 0x20 for ch in part) for part in parts):
            raise WorldArchiveError("faction_path 含控制字符", 400)
        return "/".join(parts)

    def _path_for(self, entity_id: str, *, entity_type: str, faction_path: str = "") -> str:
        self._validate_entity_id(entity_id)
        file_id = _file_entity_id(entity_id)
        base = self._world_dir_display
        if faction_path:
            directory = os.path.join(base, *faction_path.split("/"))
        else:
            directory = os.path.join(base, TYPE_DIRS.get(entity_type, "characters"))
        path = os.path.abspath(os.path.join(directory, f"{file_id}.md"))
        if not _is_within(self.world_dir, path):
            raise WorldArchiveError("路径越界：实体档案必须位于世界目录内", 400)
        return path

    def _locate_path(self, entity_id: str) -> Optional[str]:
        metadata = self._entities.metadata_view(entity_id)
        rel_path = str(metadata.get("world_file") or "")
        if rel_path:
            absolute = os.path.abspath(os.path.join(self.world_dir, rel_path))
            if _is_within(self.world_dir, absolute) and os.path.exists(absolute):
                return absolute
        view = self._entities.public_view(entity_id)
        faction_path = str((view.get("public_attributes") or {}).get("faction_path") or "")
        default = self._path_for(
            entity_id,
            entity_type=str(view.get("entity_type") or "character"),
            faction_path=faction_path,
        )
        if os.path.exists(default):
            return default
        target_file_id = _file_entity_id(entity_id)
        for candidate in _iter_markdown(self.world_dir, recursive=True):
            if os.path.basename(candidate).lower() != f"{target_file_id.lower()}.md":
                continue
            payload = _read_frontmatter(candidate)
            if isinstance(payload, Mapping) and _db_entity_id(
                str(payload.get("entity_id") or "")
            ) == entity_id:
                return candidate
        return None

    def _choose_create_path(
        self,
        entity_id: str,
        *,
        entity_type: str,
        faction_path: str,
        overwrite: bool,
    ) -> Tuple[str, str]:
        default = self._path_for(
            entity_id, entity_type=entity_type, faction_path=faction_path
        )
        if not os.path.exists(default) or overwrite:
            return default, _rel_posix(default, self.world_dir)
        stored_id = _read_frontmatter(default)
        stored_entity = None
        if isinstance(stored_id, Mapping):
            stored_entity = _db_entity_id(str(stored_id.get("entity_id") or ""))
        if stored_entity == entity_id:
            raise WorldArchiveError(
                f"Markdown 档案已存在: {os.path.basename(default)}；"
                "如需覆盖请加 ?overwrite=true",
                409,
            )
        stem, suffix = os.path.splitext(default)
        for index in range(2, 100):
            candidate = f"{stem}_{index}{suffix}"
            if not os.path.exists(candidate):
                return candidate, _rel_posix(candidate, self.world_dir)
        raise WorldArchiveError("同名档案过多，无法分配文件名", 409)

    def _file_metadata(
        self,
        path: str,
        rel_path: str,
        text: str,
        faction_path: Any = None,
    ) -> Dict[str, Any]:
        return self._file_metadata_bytes(
            path, rel_path, text.encode("utf-8"), faction_path=faction_path
        )

    def _file_metadata_bytes(
        self,
        path: str,
        rel_path: str,
        raw: bytes,
        faction_path: Any = None,
    ) -> Dict[str, Any]:
        stat = os.stat(path)
        return {
            "world_file": rel_path,
            "world_root": self._world_dir_display,
            "world_mtime": stat.st_mtime_ns,
            "world_size": stat.st_size,
            "world_hash": hashlib.sha256(raw).hexdigest(),
            "source_missing": False,
            "faction_path": str(faction_path or ""),
        }

    def _faction_path_for(self, entity_id: str, rel_path: str) -> str:
        view = self._entities.public_view(entity_id)
        entity_type = str(view.get("entity_type") or "character")
        parent = os.path.dirname(rel_path).replace("\\", "/")
        return "" if parent == TYPE_DIRS.get(entity_type, "characters") else parent

    def _find_by_world_file(self, rel_path: str) -> Optional[Dict[str, Any]]:
        for view in self._entities.public_views():
            entity_id = str(view["entity_id"])
            metadata = self._entities.metadata_view(entity_id)
            if str(metadata.get("world_file") or "") != rel_path:
                continue
            if str(metadata.get("world_root") or "") != self._world_dir_display:
                continue
            return {"entity_id": entity_id, "metadata": metadata}
        return None

    def _find_by_name(self, entity_type: str, name: str) -> Optional[Dict[str, Any]]:
        candidates = [
            view for view in self._entities.public_views()
            if view.get("entity_type") == entity_type and str(view.get("name") or "") == name
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda item: str(item.get("entity_id") or ""))
        return candidates[0]

    def _find_by_filename(self, rel_path: str) -> Optional[Dict[str, Any]]:
        stem = os.path.splitext(os.path.basename(rel_path))[0]
        entity_id = _db_entity_id(stem)
        if entity_id and self._entities.has_entity(entity_id):
            return self._entities.public_view(entity_id)
        return None

    def _next_entity_id(self, entity_type: str, name: str) -> str:
        base = f"{entity_type}:{self._slugify(name)}"
        if not self._entities.has_entity(base):
            return base
        for index in range(2, 100):
            candidate = f"{base}_{index}"
            if not self._entities.has_entity(candidate):
                return candidate
        raise WorldArchiveError("实体 ID 冲突过多，无法分配", 409)

    @staticmethod
    def _normalize_rel(path: Any) -> str:
        value = str(path or "").strip()
        if not value:
            raise WorldArchiveError("path 不能为空", 400)
        if "\x00" in value or "\n" in value or "\r" in value:
            raise WorldArchiveError("path 含非法字符", 400)
        if value.startswith("/") or re.match(r"^[A-Za-z]:", value):
            raise WorldArchiveError("path 必须是相对 world_dir 的路径", 400)
        parts = value.replace("\\", "/").split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise WorldArchiveError("path 不允许空段、. 或 ..", 400)
        return "/".join(parts)

    def _resolve_rel(self, rel_path: str) -> str:
        root = self._world_dir_display
        candidate = os.path.abspath(os.path.join(root, *rel_path.split("/"))) if rel_path else root
        if not _is_within(self.world_dir, candidate):
            raise WorldArchiveError("路径越界：必须位于 world_dir 内", 400)
        return candidate

    @staticmethod
    def _validate_attributes(public_attributes: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
        if public_attributes is None:
            return {}
        if not isinstance(public_attributes, Mapping):
            raise WorldArchiveError("public_attributes 必须是对象", 400)
        attrs = copy.deepcopy(dict(public_attributes))
        _reject_sensitive(attrs, "")
        _reject_unsafe_strings(attrs, "")
        _validate_types(attrs)
        return attrs

    @staticmethod
    def _atomic_write(path: str, text: str) -> None:
        directory = os.path.dirname(path) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".md_tmp_", suffix=".md", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    @staticmethod
    def _remove_quietly(path: str) -> None:
        try:
            os.unlink(path)
        except OSError:
            pass
