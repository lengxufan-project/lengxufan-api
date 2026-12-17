"""旧数据静默迁移脚本。

用法：
    python migrate_old_data.py                 # 真实迁移
    python migrate_old_data.py --dry-run       # 只统计，不写任何文件
    python migrate_old_data.py --limit-files 50 --max-total-mb 10

安全边界：
- 源目录只读：不修改、不移动、不删除任何源文件；
- 写入仅限 world_dir/_Old_Draft/（含子目录）、实体库与迁移台账；
- 草稿实体统一打 old_data_draft / draft_layer 标记，不参与聊天 Prompt 组装。

去重以文件内容 SHA-256 为键，重复运行只处理新增/变更文件。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import yaml

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA_DIR = os.path.join(BACKEND_DIR, "data", "runtime", "virtual_being_v2")
DRAFT_LAYER = "_Old_Draft"
# 新批次统一使用「旧数据_原稿」；旧批次（已入库文件）保持原「旧数据_过渡」不回填，
# 避免为了改标签重写几百个已迁移文件、破坏台账里已记录的写入语义。
DRAFT_TAGS = ["旧数据_原稿", "old_data_draft"]

TEXT_SUFFIXES = (".md", ".txt")
MAX_FILE_CHARS = 20000
TRUNCATE_KEEP_CHARS = 5000
MAX_NAME_CHARS = 40

# ---- 自动分类：正文 / 设定 / 草稿 ----
# 规则（按优先级）：
# 1. 先看文件名（最具体），再看所在目录（由深到浅），最后才看源目录标签；
# 2. 目录/文件名命中「设定」类关键词 -> 设定；命中「草稿」类 -> 草稿；命中「正文」类 -> 正文；
# 3. 全都不命中时保守归为「草稿」，避免把未知内容误标成正稿。
CATEGORY_RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("设定", (
        "设定", "設定", "世界观", "背景", "人物卡", "卡片", "体系", "规则",
        "资料", "百科", "引擎", "档案", "设定集",
    )),
    ("草稿", (
        "草稿", "废稿", "思路", "梳理", "笔记", "备忘", "待定", "临时",
        "片段", "碎片", "灵感", "draft", "tmp", "todo",
    )),
    ("正文", (
        "正文", "章节", "第一卷", "卷", "章", "回", "篇小说", "小说",
        "故事", "剧情", "内容版", "正文版",
    )),
)
DEFAULT_CATEGORY = "草稿"

# 标签 -> 实体类型；未映射的标签只保留草稿文件，不造实体。
TAG_MAP = {
    "角色": "character",
    "势力": "faction",
    "组织": "faction",
    "物品": "item",
}
TAG_WORDS = tuple(TAG_MAP.keys()) + ("地点", "种族", "事件")

DEFAULT_SOURCES: Tuple[str, ...] = (
    r"C:\Users\25497\Desktop\世界引擎",
    r"C:\Users\25497\Desktop\小说创作",
    r"C:\Users\25497\Desktop\zl(jxj)\小说",
    r"C:\Users\25497\Desktop\Self",
    r"C:\Users\25497\Desktop\沉渊系列内容版",
    r"C:\Users\25497\Desktop\沉渊系列卡片版",
    r"C:\Users\25497\Desktop\【个人综合背景深度评估档案】.md",
    r"C:\Users\25497\Desktop\knowledge-base",
    r"C:\Users\25497\Desktop\思路梳理卡【持续更进版】.md",
)

_ILLEGAL_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _decode(raw: bytes) -> Tuple[Optional[str], Optional[str]]:
    """UTF-8 / UTF-8-BOM / GBK 依次尝试；返回 (text, encoding)。"""
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-bom"
        except UnicodeDecodeError:
            pass
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return None, None


def _sanitize_component(value: str) -> str:
    cleaned = _ILLEGAL_NAME.sub("_", str(value)).strip().strip(".")
    return cleaned or "unnamed"


def _slugify(name: str) -> str:
    chars = [ch if (ch.isalnum() or ch in {"_", "-"}) else "_" for ch in name.strip()]
    slug = re.sub(r"_+", "_", "".join(chars)).strip("_-")
    if not slug:
        slug = "entity_" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:10]
    return slug[:MAX_NAME_CHARS]


def _first_heading(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return ""


def _filename_tag(stem: str) -> Optional[str]:
    """文件名中的标签必须是独立片段，避免把「角色生成公式」误判为角色。"""
    segments = [seg for seg in re.split(r"[\[\]【】（）()\-_·\s]+", stem) if seg]
    for segment in segments:
        if segment in TAG_MAP:
            return TAG_MAP[segment]
    return None


def _display_name(filename: str, text: str) -> str:
    stem = os.path.splitext(os.path.basename(filename))[0]
    cleaned = re.sub(
        rf"[【\[（(]\s*({'|'.join(TAG_WORDS)})\s*[】\]）)]", "", stem
    )
    segments = [seg for seg in re.split(r"[_\-·\s]+", cleaned) if seg]
    segments = [seg for seg in segments if seg not in TAG_WORDS]
    cleaned = "_".join(segments).strip(" -_·.") if segments else ""
    return (cleaned or _first_heading(text) or stem)[:MAX_NAME_CHARS]


def _detect_tag(filename: str, text: str) -> Optional[str]:
    """文件名或正文前 5 个非空行命中独立的 `# 角色` / `# 势力` 等标签。"""
    stem = os.path.splitext(os.path.basename(filename))[0]
    hit = _filename_tag(stem)
    if hit:
        return hit

    seen = 0
    for line in text.splitlines():
        stripped = line.strip().lstrip("#").strip()
        if not stripped:
            continue
        seen += 1
        if stripped in TAG_MAP:
            return TAG_MAP[stripped]
        if seen >= 5:
            break
    return None


def _atomic_replace(src: str, dst: str, *, attempts: int = 6) -> None:
    """Windows 上文件可能被杀软/同步盘短暂占用，os.replace 需要重试。"""
    last_error: Optional[Exception] = None
    for index in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:  # pragma: no cover - 依赖运行环境
            last_error = exc
            time.sleep(0.2 * (index + 1))
    raise last_error  # type: ignore[misc]


def _atomic_write_text(path: str, text: str) -> None:
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".md_tmp_", suffix=".md", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        _atomic_replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _save_json(path: str, payload: Mapping[str, Any]) -> None:
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    _atomic_replace(tmp_path, path)


def _load_json(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        return payload if isinstance(payload, dict) else {}
    except (OSError, ValueError):
        return {}


# --------------------------------------------------------------------------
# 扫描
# --------------------------------------------------------------------------


def _source_label(source: str, used: set) -> str:
    base = os.path.basename(source.rstrip("\\/"))
    if os.path.isfile(source):
        base = os.path.splitext(base)[0]
    label = _sanitize_component(base)
    if label in used:
        parent = _sanitize_component(os.path.basename(os.path.dirname(source.rstrip("\\/")))
                                     or "root")
        label = f"{parent}_{label}"
    used.add(label)
    return label


def _iter_files(source: str, label: str) -> Iterable[Tuple[str, str]]:
    """产出 (绝对文件路径, 相对目标目录)；目录按名称稳定排序。"""
    if os.path.isfile(source):
        yield source, ""
        return
    root_label = label
    for root, dirs, files in os.walk(source):
        dirs.sort()
        rel_root = os.path.relpath(root, source).replace("\\", "/")
        sub = "" if rel_root == "." else rel_root
        for name in sorted(files):
            yield os.path.join(root, name), f"{root_label}/{sub}" if sub else root_label


def _target_rel(source_rel: str, filename: str) -> str:
    name = os.path.splitext(os.path.basename(filename))[0] + ".md"
    flat = source_rel.replace("\\", "/")
    parts = [DRAFT_LAYER] + [_sanitize_component(part) for part in flat.split("/") if part]
    parts.append(_sanitize_component(name))
    return "/".join(parts)


def _shorten_component(part: str, limit: int = 60) -> str:
    """把超长目录/文件名压到 limit 个字符，并追加内容哈希保证唯一。"""
    if len(part) <= limit:
        return part
    stem, suffix = os.path.splitext(part)
    keep = max(8, limit - len(suffix) - 9)
    digest = hashlib.sha1(part.encode("utf-8")).hexdigest()[:8]
    return f"{stem[:keep]}_{digest}{suffix}"


def _fit_target_rel(rel: str, world_dir: str, max_abs: int = 250) -> str:
    """Windows 默认 MAX_PATH=260：目标绝对路径过长时压缩各段，避免写入失败。

    只有确实超长的路径才会被改写，已成功写入的旧文件路径保持稳定，
    不会因为压缩规则变化而被重复导入。
    """
    parts = rel.split("/")
    if len(os.path.join(world_dir, *parts)) <= max_abs:
        return rel
    parts = [_shorten_component(part, 60) for part in parts]
    if len(os.path.join(world_dir, *parts)) > max_abs:
        parts = [_shorten_component(part, 36) for part in parts]
    return "/".join(parts)


def _category_from_name(text: str) -> Optional[str]:
    lowered = str(text or "").lower()
    for category, words in CATEGORY_RULES:
        if any(word.lower() in lowered for word in words):
            return category
    return None


def _categorize(source_rel: str, filename: str) -> str:
    """正文 / 设定 / 草稿 自动分类，规则见 CATEGORY_RULES 注释。"""
    stem = os.path.splitext(os.path.basename(filename))[0]
    hit = _category_from_name(stem)
    if hit:
        return hit
    parts = [part for part in source_rel.replace("\\", "/").split("/") if part]
    for part in reversed(parts):  # 由深到浅：子目录比源目录更具体
        hit = _category_from_name(part)
        if hit:
            return hit
    return DEFAULT_CATEGORY


# --------------------------------------------------------------------------
# 台账
# --------------------------------------------------------------------------


class MigrationLedger:
    """以内容 SHA-256 为键的迁移台账。"""

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        payload = _load_json(self.file_path)
        entries = payload.get("entries") if isinstance(payload, dict) else None
        self.entries: Dict[str, Dict[str, Any]] = entries if isinstance(entries, dict) else {}
        self.version = int(payload.get("version", 1)) if isinstance(payload, dict) else 1

    def get(self, digest: str) -> Optional[Dict[str, Any]]:
        entry = self.entries.get(digest)
        return entry if isinstance(entry, dict) else None

    def record(self, digest: str, *, source: str, target: str, chars: int,
               truncated: bool, entity_id: Optional[str]) -> None:
        entry = self.entries.get(digest) or {
            "source_paths": [],
            "target": target,
            "imported_at": utcnow_iso(),
            "chars": chars,
            "truncated": truncated,
            "entity_id": entity_id,
        }
        sources = list(entry.get("source_paths") or [])
        if source not in sources:
            sources.append(source)
        entry["source_paths"] = sources
        entry["target"] = target
        entry["chars"] = chars
        entry["truncated"] = truncated
        entry["entity_id"] = entity_id
        self.entries[digest] = entry

    def save(self) -> None:
        _save_json(self.file_path, {"version": self.version, "entries": self.entries})


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------


class OldDataMigrator:
    def __init__(
        self,
        *,
        data_dir: str,
        world_dir: str,
        ledger_path: str,
        sources: Sequence[str],
        dry_run: bool = False,
        limit_files: int = 0,
        max_total_mb: float = 0.0,
        max_scan_files: int = 200000,
        entity_service: Optional[Any] = None,
    ):
        self.data_dir = os.path.abspath(data_dir)
        self.world_dir = os.path.abspath(os.path.normpath(world_dir))
        self.ledger_path = os.path.abspath(ledger_path)
        self.sources = [str(item) for item in sources]
        self.dry_run = bool(dry_run)
        # 0 表示不设上限：全量导入优先，避免 200 文件闸把旧数据挡在门外。
        self.limit_files = max(0, int(limit_files))
        self.max_scan_files = max(1, int(max_scan_files))
        self.max_total_bytes = max(0, int(max_total_mb * 1024 * 1024))
        self.ledger = MigrationLedger(self.ledger_path)
        self._used_targets: Dict[str, str] = {}
        # 路由内调用时复用 orchestrator 的实体服务，避免两个进程内缓存互相覆盖。
        self._entity_service = entity_service
        self._used_labels: set = set()
        self.report: Dict[str, Any] = {}

    # ---- 实体库 ----

    def _entities(self):
        if self._entity_service is None:
            from entities import EntityService, JsonEntityRepository

            self._entity_service = EntityService(
                JsonEntityRepository(os.path.join(self.data_dir, "entities.json"))
            )
        return self._entity_service

    # ---- 目标路径 ----

    def _allocate_target(self, rel: str, digest: str) -> str:
        candidate = rel
        if candidate in self._used_targets and self._used_targets[candidate] != digest:
            stem, suffix = os.path.splitext(candidate)
            for index in range(2, 100):
                alt = f"{stem}_{index}{suffix}"
                if alt not in self._used_targets:
                    candidate = alt
                    break
        self._used_targets[candidate] = digest
        return candidate

    # ---- 单文件 ----

    def _process_file(self, path: str, source_rel: str, stats: Dict[str, Any]) -> None:
        name = os.path.basename(path)

        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as exc:
            stats["errors"].append({"path": path, "reason": f"读取失败: {exc}"})
            return

        digest = _sha256(raw)
        text, encoding = _decode(raw)
        if text is None:
            stats["undecodable"].append({"path": path, "reason": "UTF-8/UTF-8-BOM/GBK 均解码失败"})
            return

        stats["encodings"][encoding] = stats["encodings"].get(encoding, 0) + 1

        rel = _fit_target_rel(_target_rel(source_rel, name), self.world_dir)
        target_rel = self._allocate_target(rel, digest)
        absolute_target = os.path.join(self.world_dir, *target_rel.split("/"))

        existing = self.ledger.get(digest)
        if existing is not None and os.path.exists(absolute_target):
            stats["unchanged"] += 1
            return

        original_chars = len(text)
        truncated = original_chars > MAX_FILE_CHARS
        body = text[:TRUNCATE_KEEP_CHARS] if truncated else text

        entity_type = _detect_tag(name, text)
        display_name = _display_name(name, text)
        entity_id = None
        if entity_type:
            entity_id = self._ensure_draft_entity(
                entity_type=entity_type,
                name=display_name,
                source=path,
                digest=digest,
                target_rel=target_rel if not self.dry_run else rel,
                stats=stats,
            )

        category = _categorize(source_rel, name)
        stats["category_counts"][category] = stats["category_counts"].get(category, 0) + 1

        frontmatter: Dict[str, Any] = {
            "entity_type": "draft",
            "name": display_name,
            "category": category,
            "tags": list(DRAFT_TAGS),
            "old_data_draft": True,
            "draft_layer": DRAFT_LAYER,
            "source_path": path,
            "source_hash": digest,
            "source_chars": original_chars,
            "truncated": truncated,
            "imported_at": utcnow_iso(),
        }
        if entity_id:
            frontmatter["entity_id"] = entity_id.replace(":", "_")

        header = "---\n" + yaml.safe_dump(
            frontmatter, allow_unicode=True, sort_keys=False, width=10000
        ) + "---\n"

        note = ""
        if truncated:
            note = (
                f"<!-- 已截断：原文 {original_chars} 字，"
                f"仅保留前 {TRUNCATE_KEEP_CHARS} 字 -->\n\n"
            )
            stats["truncated_files"].append({
                "path": path,
                "target": target_rel,
                "original_chars": original_chars,
                "kept_chars": TRUNCATE_KEEP_CHARS,
            })

        if not body.lstrip().startswith("#"):
            body = f"# {display_name}\n\n{body}"
        content = header + "\n" + note + body

        if self.dry_run:
            stats["imported"] += 1
            stats["would_write"].append(target_rel)
            return

        _atomic_write_text(absolute_target, content)
        if entity_id:
            self._sync_entity_metadata(entity_id, target_rel, absolute_target)
        self.ledger.record(
            digest,
            source=path,
            target=target_rel,
            chars=original_chars,
            truncated=truncated,
            entity_id=entity_id,
        )
        self.ledger.save()
        stats["imported"] += 1
        stats["written"].append(target_rel)

    # ---- 草稿实体 ----

    def _ensure_draft_entity(
        self,
        *,
        entity_type: str,
        name: str,
        source: str,
        digest: str,
        target_rel: str,
        stats: Dict[str, Any],
    ) -> Optional[str]:
        entity_id = f"{entity_type}:{_slugify(name)}"
        entities = self._entities()

        if entities.has_entity(entity_id):
            view = entities.public_view(entity_id)
            attrs = view.get("public_attributes") or {}
            if attrs.get("old_data_draft"):
                stats["reused_entities"] += 1
                return entity_id
            stats["entity_conflicts"].append({
                "entity_id": entity_id,
                "reason": "同名实体已存在且不是旧数据草稿，跳过创建",
                "source": source,
            })
            return None

        if self.dry_run:
            stats["created_entities"] += 1
            stats["would_entities"].append(entity_id)
            return entity_id

        from entities import IdentityCore

        entities.create_entity(
            entity_id=entity_id,
            entity_type=entity_type,
            name=name,
            gender="未知",
            identity_core=IdentityCore(
                real_name=name,
                real_identity="旧数据草稿占位身份，未经权威登记。",
                verified=False,
                source="old_data_migration",
            ),
            secrets={},
            public_attributes={
                "old_data_draft": True,
                "draft_layer": DRAFT_LAYER,
                "tags": list(DRAFT_TAGS),
                "source_path": source,
                "source_hash": digest,
            },
            metadata={
                "world_file": target_rel,
                "world_root": self.world_dir,
                "source_missing": False,
                "faction_path": os.path.dirname(target_rel).replace("\\", "/"),
            },
        )
        stats["created_entities"] += 1
        return entity_id

    def _sync_entity_metadata(self, entity_id: str, target_rel: str, absolute: str) -> None:
        """草稿文件写盘后，用真实文件的 mtime/size/hash 回填实体元数据。"""
        stat = os.stat(absolute)
        with open(absolute, "rb") as f:
            digest = _sha256(f.read())
        self._entities().update_profile(
            entity_id,
            metadata={
                "world_file": target_rel,
                "world_root": self.world_dir,
                "world_mtime": stat.st_mtime_ns,
                "world_size": stat.st_size,
                "world_hash": digest,
                "source_missing": False,
                "faction_path": os.path.dirname(target_rel).replace("\\", "/"),
            },
        )

    # ---- 入口 ----

    def run(self) -> Dict[str, Any]:
        started = time.perf_counter()
        started_at = utcnow_iso()
        stats: Dict[str, Any] = {
            "scanned_files": 0,
            "text_files": 0,
            "imported": 0,
            "unchanged": 0,
            "skipped_non_text": 0,
            "undecodable": [],
            "truncated_files": [],
            "created_entities": 0,
            "reused_entities": 0,
            "entity_conflicts": [],
            "errors": [],
            "encodings": {},
            "written": [],
            "would_write": [],
            "would_entities": [],
            "category_counts": {},
        }
        missing: List[str] = []
        source_reports: List[Dict[str, Any]] = []
        total_bytes = 0
        stop_reason = ""

        # 先逐个确认路径存在性：即使后续文件数触达上限，也不能漏报缺失路径。
        available: List[str] = []
        for source in self.sources:
            exists = os.path.exists(source)
            source_reports.append({
                "path": source,
                "exists": exists,
                "kind": "dir" if os.path.isdir(source) else ("file" if exists else "missing"),
            })
            if exists:
                available.append(source)
            else:
                missing.append(source)

        for source in available:
            if self.limit_files > 0 and stats["text_files"] >= self.limit_files:
                stop_reason = stop_reason or f"达到 --limit-files={self.limit_files} 上限"
                break
            label = _source_label(source, self._used_labels)
            for path, source_rel in _iter_files(source, label):
                if stats["scanned_files"] >= self.max_scan_files:
                    stop_reason = stop_reason or f"达到扫描保护上限 {self.max_scan_files} 个文件"
                    break
                stats["scanned_files"] += 1
                name = os.path.basename(path)
                if not name.lower().endswith(TEXT_SUFFIXES):
                    stats["skipped_non_text"] += 1
                    continue
                if self.limit_files > 0 and stats["text_files"] >= self.limit_files:
                    stop_reason = stop_reason or f"达到 --limit-files={self.limit_files} 上限"
                    break
                try:
                    size = os.path.getsize(path)
                except OSError:
                    size = 0
                if self.max_total_bytes > 0 and total_bytes + size > self.max_total_bytes:
                    stop_reason = stop_reason or (
                        f"达到 --max-total-mb={self.max_total_bytes / 1024 / 1024:.1f} 上限"
                    )
                    break
                total_bytes += size
                stats["text_files"] += 1
                try:
                    self._process_file(path, source_rel, stats)
                except Exception as exc:  # 单文件失败不能中断整批
                    stats["errors"].append({"path": path, "reason": str(exc)})
            if stop_reason:
                break

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        samples = {
            "targets": (stats["written"] or stats["would_write"])[:5],
            "entities": (stats["would_entities"])[:5],
        }
        report = {
            "dry_run": self.dry_run,
            "persisted": not self.dry_run,
            "started_at": started_at,
            "elapsed_ms": elapsed_ms,
            "limits": {
                "limit_files": self.limit_files,
                "limit_files_unlimited": self.limit_files == 0,
                "max_total_mb": round(self.max_total_bytes / 1024 / 1024, 2),
                "max_total_unlimited": self.max_total_bytes == 0,
                "max_scan_files": self.max_scan_files,
                "stop_reason": stop_reason or "未触达上限",
                "scanned_bytes": total_bytes,
            },
            "data_dir": self.data_dir,
            "world_dir": self.world_dir,
            "ledger": self.ledger_path,
            "sources": source_reports,
            "missing_paths": missing,
            "scanned_files": stats["scanned_files"],
            "text_files": stats["text_files"],
            "imported": stats["imported"],
            "unchanged": stats["unchanged"],
            "skipped_non_text": stats["skipped_non_text"],
            "undecodable": stats["undecodable"],
            "truncated_files": stats["truncated_files"],
            "category_counts": dict(stats["category_counts"]),
            "created_entities": stats["created_entities"],
            "reused_entities": stats["reused_entities"],
            "entity_conflicts": stats["entity_conflicts"],
            "errors": stats["errors"],
            "encodings": stats["encodings"],
            "written": stats["written"],
            "would_write": stats["would_write"],
            "samples": samples,
        }
        self.report = report
        return report


def migrate(
    *,
    sources: Optional[Sequence[str]] = None,
    data_dir: Optional[str] = None,
    world_dir: Optional[str] = None,
    ledger_path: Optional[str] = None,
    dry_run: bool = False,
    limit_files: int = 0,
    max_total_mb: float = 0.0,
    max_scan_files: int = 200000,
) -> Dict[str, Any]:
    base = os.path.abspath(
        data_dir or os.environ.get("VB_V2_DATA_DIR") or DEFAULT_DATA_DIR
    )
    world = os.path.abspath(
        world_dir or os.environ.get("VB_WORLD_DIR") or os.path.join(base, "world")
    )
    migrator = OldDataMigrator(
        data_dir=base,
        world_dir=world,
        ledger_path=ledger_path or os.path.join(base, "migration_ledger.json"),
        sources=sources if sources is not None else DEFAULT_SOURCES,
        dry_run=dry_run,
        limit_files=limit_files,
        max_total_mb=max_total_mb,
        max_scan_files=max_scan_files,
    )
    return migrator.run()


def _print_summary(report: Mapping[str, Any]) -> None:
    mode = "DRY-RUN（不写盘）" if report.get("dry_run") else "真实迁移"
    print(f"[migrate_old_data] 模式: {mode}")
    print(
        "[migrate_old_data] 扫描 {scanned} 个文件（文本 {text}）｜导入 {imported}｜"
        "未变更 {unchanged}｜跳过非文本 {nontext}｜无法解码 {bad}｜"
        "截断 {trunc}｜新建实体 {ents}｜缺失路径 {missing}｜耗时 {ms}ms".format(
            scanned=report.get("scanned_files", 0),
            text=report.get("text_files", 0),
            imported=report.get("imported", 0),
            unchanged=report.get("unchanged", 0),
            nontext=report.get("skipped_non_text", 0),
            bad=len(report.get("undecodable") or []),
            trunc=len(report.get("truncated_files") or []),
            ents=report.get("created_entities", 0),
            missing=len(report.get("missing_paths") or []),
            ms=report.get("elapsed_ms", 0),
        )
    )
    print(f"[migrate_old_data] 分类: {json.dumps(report.get('category_counts'), ensure_ascii=False)}")
    print(f"[migrate_old_data] 上限: {json.dumps(report.get('limits'), ensure_ascii=False)}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="旧数据静默迁移（只读源目录）")
    parser.add_argument("--dry-run", action="store_true", help="只统计，不写任何文件")
    parser.add_argument("--limit-files", type=int, default=0, help="最多处理的文本文件数；0=不设上限（默认 0）")
    parser.add_argument("--max-total-mb", type=float, default=0.0, help="最多读取的文本总大小（MB）；0=不设上限（默认 0）")
    parser.add_argument("--max-scan-files", type=int, default=200000, help="遍历文件数的硬保护上限（默认 200000）")
    parser.add_argument("--data-dir", default=None, help="数据目录（默认 VB_V2_DATA_DIR 或 backend/data/runtime/virtual_being_v2）")
    parser.add_argument("--world-dir", default=None, help="世界目录（默认 VB_WORLD_DIR 或 <data-dir>/world）")
    parser.add_argument("--ledger", default=None, help="迁移台账路径（默认 <data-dir>/migration_ledger.json）")
    parser.add_argument("--source", action="append", default=None, help="覆盖默认源路径，可重复传")
    parser.add_argument("--report", default=None, help="把完整 JSON 报告写入指定路径")
    args = parser.parse_args(argv)

    report = migrate(
        sources=args.source,
        data_dir=args.data_dir,
        world_dir=args.world_dir,
        ledger_path=args.ledger,
        dry_run=args.dry_run,
        limit_files=args.limit_files,
        max_total_mb=args.max_total_mb,
        max_scan_files=args.max_scan_files,
    )
    _print_summary(report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.report:
        _save_json(os.path.abspath(args.report), report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
