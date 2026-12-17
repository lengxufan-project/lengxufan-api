"""YAML frontmatter 解析 / 渲染 / 类型校验 / 敏感键拒绝 —— 纯函数。"""
from __future__ import annotations

import os
import re
import tempfile
from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Tuple

import yaml

from entities import SENSITIVE_KEYS

from .errors import WorldArchiveError


# ---- 常量 ----

META_KEYS = frozenset({"entity_id", "entity_type", "name", "updated_at"})
VISUAL_KEYS = ("scenery_description", "clothing_description", "item_description")
BODY_PLACEHOLDER = "（此处为用户自由书写区，系统不会覆盖。）"


# ---- Frontmatter 拆分 ----

def _split_frontmatter(text: str) -> Tuple[Optional[str], Optional[str]]:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "".join(lines[1:index]), "".join(lines[index + 1:])
    return None, text


def _split_frontmatter_prefix(text: str) -> Tuple[Optional[str], str]:
    """返回 (含首尾 --- 的原始前缀, 正文)；用于字节级保留 frontmatter。"""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "".join(lines[:index + 1]), "".join(lines[index + 1:])
    return None, text


def _read_text_with_bom(path: str) -> Tuple[bytes, bytes, str]:
    with open(path, "rb") as f:
        raw = f.read()
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    payload = raw[len(bom):]
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise WorldArchiveError("档案不是 UTF-8 编码，拒绝写回", 400) from exc
    return raw, bom, text


def _reject_sensitive_body(content: str, entity_id: str) -> None:
    forbidden = set(SENSITIVE_KEYS) | {"entity_id", "entity_type"}
    for line in content.splitlines():
        match = re.match(r"^[ \t]*([A-Za-z_][A-Za-z0-9_]*)\s*[:：]", line)
        if not match:
            continue
        key = match.group(1).lower()
        if key in forbidden:
            raise WorldArchiveError(
                f"正文不允许包含敏感字段键: {key}（{entity_id}）", 400
            )


def _atomic_write_bytes(path: str, raw: bytes) -> None:
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".md_tmp_", suffix=".md", dir=directory)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _render_frontmatter(payload: Mapping[str, Any]) -> str:
    body = yaml.safe_dump(
        dict(payload),
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=None,
        width=10_000,
    )
    return "---\n" + body + "---\n"


def _read_frontmatter(path: str) -> Optional[Mapping[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            frontmatter, _body = _split_frontmatter(f.read())
        if frontmatter is None:
            return None
        loaded = yaml.safe_load(frontmatter)
        return loaded if isinstance(loaded, Mapping) else None
    except (OSError, yaml.YAMLError):
        return None


def _first_heading(text: Optional[str]) -> Optional[str]:
    for line in (text or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return None


# ---- 时间工具 ----

def _now_local_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _iso_from_ns(value: int) -> str:
    return datetime.fromtimestamp(value / 1_000_000_000).astimezone().isoformat(
        timespec="seconds"
    )


def _parse_since(since: Any) -> float:
    if isinstance(since, (int, float)) and not isinstance(since, bool):
        return float(since)
    text = str(since or "").strip()
    if not text:
        raise WorldArchiveError("since 不能为空", 400)
    try:
        return float(text)
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise WorldArchiveError("since 必须是 ISO 时间或秒级时间戳", 400) from exc
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.timestamp()


# ---- 类型校验 ----

def _validate_types(attrs: Mapping[str, Any]) -> None:
    if "tags" in attrs:
        value = attrs["tags"]
        if not isinstance(value, list) or any(
            isinstance(item, (Mapping, list, tuple)) or item is None for item in value
        ):
            raise WorldArchiveError("tags 必须是字符串数组", 400)
    if "moral_spectrum" in attrs:
        value = attrs["moral_spectrum"]
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise WorldArchiveError("moral_spectrum 必须是字符串或数字", 400)
    for key in VISUAL_KEYS:
        if key in attrs and not isinstance(attrs[key], str):
            raise WorldArchiveError(f"{key} 必须是字符串", 400)


def _validate_parsed_types(
    attrs: Mapping[str, Any],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    clean: Dict[str, Any] = {}
    issues: List[Dict[str, Any]] = []
    for key, value in attrs.items():
        if value is None:
            continue
        if key == "tags":
            if isinstance(value, list) and all(
                isinstance(item, (str, int, float)) and not isinstance(item, bool)
                for item in value
            ):
                clean[key] = value
            else:
                issues.append({"field": key, "value": value, "reason": "tags 类型非法"})
            continue
        if key == "moral_spectrum":
            if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                clean[key] = value
            else:
                issues.append({"field": key, "value": value, "reason": "moral_spectrum 类型非法"})
            continue
        if key in VISUAL_KEYS and not isinstance(value, str):
            issues.append({"field": key, "value": value, "reason": f"{key} 必须是字符串"})
            continue
        clean[key] = value
    return clean, issues


# ---- 敏感键拒绝 / 字符串安全 ----

def _reject_sensitive(value: Any, path: str) -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            key_name = str(key).strip().lower()
            child_path = f"{path}.{key}" if path else str(key)
            if key_name in SENSITIVE_KEYS:
                raise WorldArchiveError(f"public_attributes 不允许包含受保护字段: {child_path}", 400)
            _reject_sensitive(child, child_path)
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            _reject_sensitive(child, f"{path}[{index}]")


def _reject_unsafe_strings(value: Any, path: str) -> None:
    if isinstance(value, str):
        if "\n" in value or "\r" in value:
            raise WorldArchiveError(f"public_attributes 的 {path} 不能包含换行", 400)
        if any(ord(ch) < 0x20 for ch in value):
            raise WorldArchiveError(f"public_attributes 的 {path} 不能包含控制字符", 400)
    elif isinstance(value, Mapping):
        for key, child in value.items():
            _reject_unsafe_strings(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            _reject_unsafe_strings(child, f"{path}[{index}]")


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict)):
        return len(value) == 0
    return False
