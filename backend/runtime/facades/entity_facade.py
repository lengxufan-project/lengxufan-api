"""实体门面 —— list_entities / facets / seed_defaults。"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from features.seed_entities.loader import load_seed_entities
from entities import EntityRecord


MAX_ENTITY_LIST_LIMIT = 200


def list_entities_impl(
    orch: Any,
    *,
    entity_type: str,
    q: str,
    limit: int,
    offset: int,
    entity_list_types: frozenset,
) -> Dict[str, Any]:
    from runtime.orchestrator import OrchestrationError

    normalized_type = str(entity_type or "all").strip().lower() or "all"
    if normalized_type not in entity_list_types:
        raise OrchestrationError("type 只支持 character、faction、all", 400)
    if limit < 1 or limit > MAX_ENTITY_LIST_LIMIT:
        raise OrchestrationError(f"limit 必须在 1-{MAX_ENTITY_LIST_LIMIT} 之间", 400)
    if offset < 0:
        raise OrchestrationError("offset 必须 >= 0", 400)

    items = orch._entities.public_views()
    if normalized_type != "all":
        items = [item for item in items if item.get("entity_type") == normalized_type]

    needle = str(q or "").strip().casefold()
    if needle:
        items = [
            item for item in items
            if needle in _entity_search_text(item)
        ]

    items.sort(key=lambda item: (
        str(item.get("entity_type") or ""),
        str(item.get("name") or ""),
    ))
    total = len(items)
    page = items[offset:offset + limit]
    return {
        "version": "v2",
        "type": normalized_type,
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": page,
        "facets": _entity_facets(items),
    }


def seed_defaults_impl(orch: Any) -> int:
    dicts = load_seed_entities()
    records = [EntityRecord.from_dict(item) for item in dicts]
    count = orch._entities.ensure_seed(records)
    # Phase 11A：种子实体落库后，按配置初始化曲像艺偶 8 人内部关系 + 第9人入场关系。
    # 不写 events.jsonl；幂等（已存在的 pair 不覆盖）；失败不阻断 seed。
    try:
        from features.qyc_seed.relation_init import apply_qyc_initial_relations
        apply_qyc_initial_relations(getattr(orch, "_data_dir", None))
    except Exception:
        import logging
        logging.getLogger(__name__).exception("[qyc_seed] 初始关系初始化失败（已忽略，不阻断 seed）")
    return count


def _entity_facets(items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    type_counts: Dict[str, int] = {}
    attribute_keys: Dict[str, int] = {}
    for item in items:
        etype = str(item.get("entity_type") or "unknown")
        type_counts[etype] = type_counts.get(etype, 0) + 1
        attrs = item.get("public_attributes") or {}
        if isinstance(attrs, Mapping):
            for key in attrs.keys():
                attribute_keys[str(key)] = attribute_keys.get(str(key), 0) + 1

    characters = [item for item in items if str(item.get("entity_type") or "") == "character"]
    factions = [item for item in items if str(item.get("entity_type") or "") == "faction"]
    member_counts: Dict[str, int] = {}
    unaffiliated = 0
    for character in characters:
        attrs = character.get("public_attributes") or {}
        faction = attrs.get("faction") if isinstance(attrs, Mapping) else None
        text = str(faction or "").strip()
        if not text:
            unaffiliated += 1
            continue
        member_counts[text] = member_counts.get(text, 0) + 1

    faction_nodes = [
        {
            "entity_id": str(item.get("entity_id") or ""),
            "name": str(item.get("name") or ""),
            "member_count": int(member_counts.get(str(item.get("name") or ""), 0)),
        }
        for item in factions
    ]
    faction_nodes.sort(key=lambda node: (-node["member_count"], node["name"]))
    return {
        "type_counts": type_counts,
        "attribute_keys": attribute_keys,
        "factions": faction_nodes,
        "unaffiliated_characters": unaffiliated,
    }


def _entity_search_text(item: Mapping[str, Any]) -> str:
    parts = [str(item.get("name") or "")]
    attrs = item.get("public_attributes") or {}
    if isinstance(attrs, Mapping):
        parts.extend(str(value) for value in attrs.values())
    return " ".join(parts).casefold()
