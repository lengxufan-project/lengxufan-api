"""实体/关系落库与合并。"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Mapping, Optional, Tuple

from entities import EntityService, IdentityCore
from relations import RelationRecord, RelationService

from .parsers import (
    _anchor_for_text,
    _clamp_confidence,
    _has_sensitive_key,
    _incoming_attributes,
    _infer_type,
    _is_empty,
    _relation_id,
    _slugify,
)


def _new_entity_id(
    entity_type: str,
    name: str,
    by_key: Mapping[Tuple[str, str], Mapping[str, Any]],
) -> str:
    slug = _slugify(name)
    candidate = f"{entity_type}:{slug}"
    existing_ids = {str(view.get("entity_id")) for view in by_key.values()}
    if candidate not in existing_ids:
        return candidate
    suffix = hashlib.sha1(name.encode("utf-8")).hexdigest()[:6]
    return f"{entity_type}:{slug}_{suffix}"


@staticmethod
def _resolve_name(
    name: str,
    by_key: Mapping[Tuple[str, str], Mapping[str, Any]],
    by_name: Mapping[str, List[Mapping[str, Any]]],
) -> Optional[Mapping[str, Any]]:
    for entity_type in ("character", "faction", "item", "user"):
        view = by_key.get((entity_type, name))
        if view is not None:
            return view
    candidates = by_name.get(name) or []
    if not candidates:
        return None
    priority = {"character": 0, "faction": 1, "item": 2, "user": 3}
    return sorted(
        candidates,
        key=lambda item: (
            priority.get(str(item.get("entity_type") or ""), 9),
            str(item.get("entity_id") or ""),
        ),
    )[0]


def apply_parsed(
    *,
    entities_service: EntityService,
    relations_service: RelationService,
    file_name: str,
    batch_note: str,
    parsed: Mapping[str, Any],
    entity_items: Dict[str, Dict[str, Any]],
    relation_items: Dict[str, Dict[str, Any]],
    new_relation_ids: set,
    issues: List[Dict[str, Any]],
    persist: bool = True,
) -> Tuple[int, int]:
    """将解析结果落库或 merge。返回 (created_entities, created_relations)。"""
    views = entities_service.public_views()
    by_name: Dict[str, List[Dict[str, Any]]] = {}
    by_key: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for view in views:
        name = str(view.get("name") or "")
        by_name.setdefault(name, []).append(view)
        by_key[(str(view.get("entity_type") or ""), name)] = view

    created_entity_count = 0
    for entity in parsed["entities"]:
        name = str(entity.get("name") or "").strip()
        if not name:
            issues.append({
                "code": "entity_without_name",
                "file": file_name,
                "message": "跳过一条无 name 的实体",
            })
            continue
        entity_type = _infer_type(name, str(entity.get("type") or ""))
        attrs = _incoming_attributes(entity)
        if _has_sensitive_key(attrs):
            issues.append({
                "code": "entity_sensitive_field",
                "file": file_name,
                "message": f"实体 {name} 含受保护字段，已跳过",
            })
            continue
        existing = by_key.get((entity_type, name))
        if existing is None and by_name.get(name):
            existing = sorted(
                by_name[name],
                key=lambda item: 0 if item.get("entity_type") == entity_type else 1,
            )[0]
            entity_type = str(existing.get("entity_type") or entity_type)

        anchor = dict(entity.get("source_anchor") or {})
        confidence = _clamp_confidence(entity.get("confidence"))

        if existing is None:
            entity_id = _new_entity_id(entity_type, name, by_key)
            metadata = {
                "source": "text_import",
                "import_anchors": [anchor],
                "confidence": confidence,
                "import_file": file_name,
                "batch_note": batch_note,
            }
            if persist:
                view = entities_service.create_entity(
                    entity_id=entity_id,
                    entity_type=entity_type,
                    name=name,
                    gender=str(entity.get("gender") or "未知"),
                    identity_core=IdentityCore(
                        real_name=name,
                        real_identity="文本导入占位身份，待权威登记。",
                        verified=False,
                        source="text_import",
                    ),
                    secrets={},
                    public_attributes=attrs,
                    metadata=metadata,
                )
            else:
                view = {
                    "entity_id": entity_id,
                    "entity_type": entity_type,
                    "name": name,
                    "gender": str(entity.get("gender") or "未知"),
                    "has_secrets": False,
                    "public_attributes": dict(attrs),
                }
            existing = view
            by_key[(entity_type, name)] = view
            by_name.setdefault(name, []).append(view)
            created_entity_count += 1
            action = "created"
        else:
            current_attrs = dict(existing.get("public_attributes") or {})
            to_add = {
                key: value for key, value in attrs.items()
                if not _is_empty(value)
                and (key not in current_attrs or _is_empty(current_attrs.get(key)))
            }
            metadata = entities_service.metadata_view(str(existing["entity_id"]))
            anchors = list(metadata.get("import_anchors") or [])
            if anchor and anchor not in anchors:
                anchors.append(anchor)
            metadata.update({
                "source": "text_import",
                "import_anchors": anchors,
                "confidence": max(
                    float(metadata.get("confidence") or 0.0),
                    confidence,
                ),
                "import_file": file_name,
            })
            if persist:
                if to_add:
                    view = entities_service.update_profile(
                        str(existing["entity_id"]),
                        public_attributes=to_add,
                        metadata=metadata,
                    )
                    existing.update(view)
                else:
                    entities_service.update_profile(
                        str(existing["entity_id"]),
                        metadata=metadata,
                    )
            elif to_add:
                preview = dict(existing)
                merged_attrs = dict(current_attrs)
                merged_attrs.update(to_add)
                preview["public_attributes"] = merged_attrs
                existing.update(preview)
            created_entity_count += 1
            action = "merged"

        final_view = (
            entities_service.public_view(str(existing["entity_id"]))
            if persist else dict(existing)
        )
        item = dict(final_view)
        item.update({
            "source_anchor": anchor,
            "confidence": confidence,
            "import_action": action,
            "source_file": file_name,
        })
        entity_items[str(final_view["entity_id"])] = item

    for relation in parsed["relations"]:
        source_name = str(relation.get("source") or "").strip()
        target_name = str(relation.get("target") or "").strip()
        if not source_name or not target_name:
            issues.append({
                "code": "relation_missing_endpoint",
                "file": file_name,
                "message": "跳过 source/target 为空的关系",
            })
            continue
        source_view = _resolve_name(source_name, by_key, by_name)
        if source_view is None:
            issues.append({
                "code": "relation_source_unresolved",
                "file": file_name,
                "message": f"关系源实体未解析: {source_name}，已跳过该边",
            })
            continue
        target_view = _resolve_name(target_name, by_key, by_name)
        if target_view is None:
            issues.append({
                "code": "relation_target_unresolved",
                "file": file_name,
                "message": f"关系目标未解析: {target_name}，保留 target_name 且不丢边",
            })

        relation_type = str(relation.get("type") or "related").strip() or "related"
        reason = str(relation.get("reason") or "").strip()
        relation_id = _relation_id(
            str(source_view["entity_id"]), target_name, relation_type, reason
        )
        record = RelationRecord(
            relation_id=relation_id,
            source_entity_id=str(source_view["entity_id"]),
            target_entity_id=(
                str(target_view["entity_id"]) if target_view is not None else None
            ),
            target_name=target_name,
            type=relation_type,
            reason=reason,
            source_type=str(source_view.get("entity_type") or ""),
            target_type=(
                str(target_view.get("entity_type")) if target_view is not None else None
            ),
            source_anchor=dict(relation.get("source_anchor") or {}),
            confidence=_clamp_confidence(relation.get("confidence")),
        )
        stored, created = (
            relations_service.add_if_absent(record)
            if persist
            else (
                record,
                record.relation_id not in new_relation_ids
                and not relations_service.has_relation(record.relation_id),
            )
        )
        if created:
            new_relation_ids.add(stored.relation_id)
        relation_items[stored.relation_id] = stored.to_dict()

    return created_entity_count, len(new_relation_ids)
