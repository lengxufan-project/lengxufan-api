"""LLM 解析 + 规则解析 + 锚点 + 辅助函数。"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from entities import SENSITIVE_KEYS

from .validators import FACTION_KEYWORDS, RULE_CONFIDENCE


def _extract_json(raw: str) -> Optional[Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None


def _normalize_payload(payload: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(payload, Mapping):
        return None
    raw_entities = payload.get("entities")
    raw_relations = payload.get("relations")
    if not isinstance(raw_entities, list) or not isinstance(raw_relations, list):
        return None
    entities: List[Dict[str, Any]] = []
    for item in raw_entities:
        if not isinstance(item, Mapping):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        attributes = item.get("attributes")
        entities.append({
            "name": name,
            "type": _infer_type(name, str(item.get("type") or "")),
            "race": str(item.get("race") or "").strip(),
            "moral_spectrum": str(item.get("moral_spectrum") or "").strip(),
            "faction": str(item.get("faction") or "").strip(),
            "attributes": dict(attributes) if isinstance(attributes, Mapping) else {},
            "confidence": _clamp_confidence(item.get("confidence")),
        })
    relations: List[Dict[str, Any]] = []
    for item in raw_relations:
        if not isinstance(item, Mapping):
            continue
        source = str(item.get("source") or "").strip()
        target = str(item.get("target") or "").strip()
        if not source or not target:
            continue
        relations.append({
            "source": source,
            "target": target,
            "type": str(item.get("type") or "related").strip() or "related",
            "reason": str(item.get("reason") or "").strip(),
            "confidence": _clamp_confidence(item.get("confidence")),
        })
    if not entities and not relations:
        return None
    return {"entities": entities, "relations": relations}


def _incoming_attributes(entity: Mapping[str, Any]) -> Dict[str, Any]:
    attrs: Dict[str, Any] = {}
    for key in ("race", "moral_spectrum", "faction"):
        value = entity.get("key")
        if not _is_empty(value):
            attrs[key] = value
    for key in ("race", "moral_spectrum", "faction"):
        value = entity.get(key)
        if not _is_empty(value):
            attrs[key] = value
    extra = entity.get("attributes")
    if isinstance(extra, Mapping):
        for key, value in extra.items():
            if _is_empty(value):
                continue
            attrs[str(key)] = value
    return attrs


def _infer_type(name: str, explicit: str) -> str:
    value = str(explicit or "").strip().lower()
    if value in {"faction", "势力", "组织"}:
        return "faction"
    if value in {"character", "角色", "人物"}:
        return "character"
    if any(keyword in str(name) for keyword in FACTION_KEYWORDS):
        return "faction"
    return "character"


def _clamp_confidence(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return RULE_CONFIDENCE
    return max(0.0, min(1.0, number))


def _slugify(name: str) -> str:
    chars = [
        ch if (ch.isalnum() or ch in {"_", "-"}) else "_"
        for ch in str(name).strip()
    ]
    slug = re.sub(r"_+", "_", "".join(chars)).strip("_-")
    return (slug or "entity_" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:10])[:40]


def _relation_id(source_id: str, target_name: str, rel_type: str, reason: str) -> str:
    raw = f"{source_id}|{target_name}|{rel_type}|{reason}".encode("utf-8")
    return "rel_" + hashlib.sha1(raw).hexdigest()[:16]


def _anchor_for_text(
    file_name: str,
    content: str,
    needle: str,
    fallback: str = "",
    limit: int = 200,
) -> Dict[str, str]:
    lines = content.splitlines()
    target_index = None
    if needle:
        target_index = next(
            (index for index, line in enumerate(lines) if needle in line),
            None,
        )
    if target_index is None and fallback:
        target_index = next(
            (index for index, line in enumerate(lines) if fallback in line),
            None,
        )
    if target_index is None:
        heading = next((line.strip() for line in lines if line.strip().startswith("#")), "")
        quote = next((line.strip() for line in lines if line.strip()), "")
    else:
        heading = ""
        for index in range(target_index, -1, -1):
            if lines[index].strip().startswith("#"):
                heading = lines[index].strip()
                break
        quote = lines[target_index].strip()
    return {
        "file": file_name,
        "heading": heading[:limit],
        "quote": quote[:limit],
    }


def _parse_key_value(line: str) -> Tuple[str, str]:
    cleaned = re.sub(r"^[-*]\s*", "", line.strip())
    match = re.match(r"^([^:：]+)[:：]\s*(.+)$", cleaned)
    if not match:
        return "", ""
    return match.group(1).strip(), match.group(2).strip()


def _parse_relation_line(line: str, source_name: str) -> Optional[Dict[str, Any]]:
    cleaned = re.sub(r"^[-*]\s*", "", line.strip())
    if not cleaned:
        return None

    key_value = {
        key.strip(): value.strip()
        for key, value in re.findall(r"(目标|类型|原因)\s*[:：]\s*([^；;|]+)", cleaned)
    }
    if key_value.get("目标"):
        return {
            "source": source_name,
            "target": key_value["目标"],
            "type": key_value.get("类型") or "related",
            "reason": key_value.get("原因") or "",
            "confidence": RULE_CONFIDENCE,
        }

    if "|" in cleaned:
        parts = [part.strip() for part in cleaned.split("|")]
        if len(parts) >= 2 and parts[0] and parts[1]:
            return {
                "source": source_name,
                "target": parts[0],
                "type": parts[1],
                "reason": parts[2] if len(parts) > 2 else "",
                "confidence": RULE_CONFIDENCE,
            }

    match = re.match(
        r"^([^:：（(]+)[:：]\s*([^（(]+)(?:[（(](.+)[)）])?$",
        cleaned,
    )
    if match:
        return {
            "source": source_name,
            "target": match.group(1).strip(),
            "type": match.group(2).strip(),
            "reason": (match.group(3) or "").strip(),
            "confidence": RULE_CONFIDENCE,
        }
    return None


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict)):
        return len(value) == 0
    return False


def _has_sensitive_key(value: Any) -> bool:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if str(key).strip().lower() in SENSITIVE_KEYS:
                return True
            if _has_sensitive_key(child):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_has_sensitive_key(child) for child in value)
    return False
