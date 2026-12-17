"""实体关系存储（独立 JSONL，不进入聊天事件哈希链）。"""
from __future__ import annotations

import copy
import json
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from entities import EntityService


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class RelationRecord:
    relation_id: str
    source_entity_id: str
    target_entity_id: Optional[str]
    target_name: str
    type: str
    reason: str = ""
    source_type: str = ""
    target_type: Optional[str] = None
    source_anchor: Mapping[str, Any] = field(default_factory=dict)
    confidence: float = 0.5
    created_at: str = field(default_factory=utcnow_iso)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "relation_id": self.relation_id,
            "source_entity_id": self.source_entity_id,
            "target_entity_id": self.target_entity_id,
            "target_name": self.target_name,
            "type": self.type,
            "reason": self.reason,
            "source_type": self.source_type,
            "target_type": self.target_type,
            "source_anchor": copy.deepcopy(dict(self.source_anchor or {})),
            "confidence": float(self.confidence),
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RelationRecord":
        data = dict(data or {})
        return cls(
            relation_id=str(data.get("relation_id") or ""),
            source_entity_id=str(data.get("source_entity_id") or ""),
            target_entity_id=(
                str(data["target_entity_id"])
                if data.get("target_entity_id") is not None
                else None
            ),
            target_name=str(data.get("target_name") or ""),
            type=str(data.get("type") or ""),
            reason=str(data.get("reason") or ""),
            source_type=str(data.get("source_type") or ""),
            target_type=(
                str(data["target_type"])
                if data.get("target_type") is not None
                else None
            ),
            source_anchor=dict(data.get("source_anchor") or {}),
            confidence=float(data.get("confidence", 0.5)),
            created_at=str(data.get("created_at") or utcnow_iso()),
        )


class JsonlRelationRepository:
    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._loaded = False
        self._records: List[RelationRecord] = []
        self._ids: set = set()

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if os.path.exists(self.file_path):
            with open(self.file_path, "r", encoding="utf-8-sig") as f:
                for line_number, raw_line in enumerate(f, start=1):
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        record = RelationRecord.from_dict(json.loads(line))
                    except Exception as exc:
                        raise ValueError(
                            f"关系文件第 {line_number} 行损坏: {exc}"
                        ) from exc
                    self._records.append(record)
                    self._ids.add(record.relation_id)
        self._loaded = True

    def all(self) -> List[RelationRecord]:
        with self._lock:
            self._ensure_loaded()
            return list(self._records)

    def exists(self, relation_id: str) -> bool:
        with self._lock:
            self._ensure_loaded()
            return relation_id in self._ids

    def append_if_absent(self, record: RelationRecord) -> Tuple[RelationRecord, bool]:
        with self._lock:
            self._ensure_loaded()
            if record.relation_id in self._ids:
                for item in self._records:
                    if item.relation_id == record.relation_id:
                        return item, False
            directory = os.path.dirname(self.file_path) or "."
            os.makedirs(directory, exist_ok=True)
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(record.to_dict(), ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )
                f.flush()
                os.fsync(f.fileno())
            self._records.append(record)
            self._ids.add(record.relation_id)
            return record, True


class RelationService:
    def __init__(self, repository: JsonlRelationRepository, entities: EntityService):
        self._repository = repository
        self._entities = entities

    def add_if_absent(self, record: RelationRecord) -> Tuple[RelationRecord, bool]:
        return self._repository.append_if_absent(record)

    def has_relation(self, relation_id: str) -> bool:
        """只读存在性判断；dry-run 预览用，不触发写盘。"""
        return self._repository.exists(relation_id)

    def list_relations(
        self,
        *,
        source: Optional[str] = None,
        relation_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        if limit < 1 or limit > 200:
            raise ValueError("limit 必须在 1-200 之间")
        if offset < 0:
            raise ValueError("offset 必须 >= 0")

        records = self._repository.all()
        source_id = self._resolve_source(source) if source else None
        if source_id:
            records = [item for item in records if item.source_entity_id == source_id]
        if relation_type:
            records = [item for item in records if item.type == relation_type]

        records.sort(key=lambda item: (item.created_at, item.relation_id))
        total = len(records)
        serialized = [self._serialize(item) for item in records]
        page = serialized[offset:offset + limit]
        facets = self._facets(serialized)
        return {
            "version": "v2",
            "total": total,
            "items": page,
            "facets": facets,
        }

    def all_serialized(self) -> List[Dict[str, Any]]:
        """整库导出用：返回全部关系（无分页），按 relation_id 稳定排序。"""
        records = self._repository.all()
        records.sort(key=lambda item: item.relation_id)
        return [self._serialize(item) for item in records]

    @staticmethod
    def _facets(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """关系图所需聚合：边类型、两端节点类型、未挂载目标、阵营关系数。"""
        relation_types: Dict[str, int] = {}
        source_types: Dict[str, int] = {}
        target_types: Dict[str, int] = {}
        unresolved: Dict[str, int] = {}
        resolved = 0
        for item in items:
            rtype = str(item.get("type") or "related")
            relation_types[rtype] = relation_types.get(rtype, 0) + 1
            stype = str(item.get("source_type") or "unknown")
            source_types[stype] = source_types.get(stype, 0) + 1
            if item.get("target_entity_id"):
                resolved += 1
                ttype = str(item.get("target_type") or "unknown")
                target_types[ttype] = target_types.get(ttype, 0) + 1
            else:
                target_types["unresolved"] = target_types.get("unresolved", 0) + 1
                name = str(item.get("target_name") or "")
                if name:
                    unresolved[name] = unresolved.get(name, 0) + 1
        return {
            "relation_types": relation_types,
            "source_types": source_types,
            "target_types": target_types,
            "resolved_count": resolved,
            "unresolved_count": len(items) - resolved,
            "unresolved_targets": [
                {"target_name": name, "count": count}
                for name, count in sorted(unresolved.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
        }

    def resolve_target(self, target_name: str) -> Optional[Dict[str, Any]]:
        views = [
            view for view in self._entities.public_views()
            if str(view.get("name") or "") == str(target_name or "")
        ]
        if not views:
            return None
        priority = {"character": 0, "faction": 1, "item": 2, "user": 3}
        views.sort(key=lambda item: (
            priority.get(str(item.get("entity_type") or ""), 9),
            str(item.get("entity_id") or ""),
        ))
        return views[0]

    def _resolve_source(self, source: Optional[str]) -> Optional[str]:
        raw = str(source or "").strip()
        if not raw:
            return None
        if ":" in raw:
            return raw
        views = [
            view for view in self._entities.public_views()
            if str(view.get("name") or "") == raw
        ]
        if not views:
            return raw
        priority = {"character": 0, "faction": 1, "item": 2, "user": 3}
        views.sort(key=lambda item: (
            priority.get(str(item.get("entity_type") or ""), 9),
            str(item.get("entity_id") or ""),
        ))
        return str(views[0].get("entity_id"))

    def _serialize(self, record: RelationRecord) -> Dict[str, Any]:
        item = record.to_dict()
        if item.get("target_entity_id") is None and item.get("target_name"):
            resolved = self.resolve_target(str(item["target_name"]))
            if resolved is not None:
                item["target_entity_id"] = resolved.get("entity_id")
                item["target_type"] = resolved.get("entity_type")
        item["target_resolved"] = item.get("target_entity_id") is not None
        source_view = self._entity_view(str(item.get("source_entity_id") or ""))
        if source_view:
            item["source_name"] = str(source_view.get("name") or "")
            if not item.get("source_type"):
                item["source_type"] = str(source_view.get("entity_type") or "")
        else:
            item.setdefault("source_name", "")
        return item

    def _entity_view(self, entity_id: str) -> Optional[Dict[str, Any]]:
        if not entity_id:
            return None
        return next(
            (view for view in self._entities.public_views()
             if str(view.get("entity_id") or "") == entity_id),
            None,
        )
