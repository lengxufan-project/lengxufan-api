"""规则交叉推演引擎。

边界：
- 只读取实体的 public_view（public_attributes），绝不读取 secrets / identity_core。
- 规则事件写入独立的 rules_events.jsonl，绝不写入 v2 事件哈希链 events.jsonl。
- evaluate 是只读推演：不推进场景钟、不写认知/记忆/事件链。
- 条件比较只允许受限操作符，不使用 eval。
"""
from __future__ import annotations

import copy
import itertools
import json
import os
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from entities import EntityNotFound, EntityService

ALLOWED_OPS = frozenset({"eq", "ne", "gt", "gte", "lt", "lte", "contains", "in"})
RULE_KINDS = frozenset({"moral_conflict", "resource_competition", "belief_clash"})
SEVERITIES = frozenset({"low", "medium", "high"})
RULES_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules_config.json")
MAX_RULE_EVENTS_LIMIT = 200


class RulesEngineError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Rule:
    """一条交叉推演规则。条件只允许受限字段比较。"""

    rule_id: str
    name: str
    kind: str
    condition_a: Mapping[str, Any]
    condition_b: Mapping[str, Any]
    same_scope: Mapping[str, Any]
    causes: Tuple[str, ...]
    severity: str
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Rule":
        data = dict(data or {})
        rule_id = str(data.get("rule_id") or "").strip()
        name = str(data.get("name") or "").strip()
        kind = str(data.get("kind") or "").strip()
        if not rule_id:
            raise ValueError("rule_id 不能为空")
        if not name:
            raise ValueError(f"规则 {rule_id} 的 name 不能为空")
        if kind not in RULE_KINDS:
            raise ValueError(f"规则 {rule_id} 的 kind 不支持: {kind}")
        severity = str(data.get("severity") or "medium").strip().lower()
        if severity not in SEVERITIES:
            raise ValueError(f"规则 {rule_id} 的 severity 不支持: {severity}")

        condition_a = _validate_condition(data.get("condition_a"), f"{rule_id}.condition_a")
        condition_b = _validate_condition(data.get("condition_b"), f"{rule_id}.condition_b")
        same_scope = _validate_scope(data.get("same_scope"), f"{rule_id}.same_scope")
        causes = data.get("causes") or []
        if not isinstance(causes, (list, tuple)) or not causes:
            raise ValueError(f"规则 {rule_id} 的 causes 必须是非空列表")
        causes = tuple(str(item) for item in causes if str(item).strip())
        if not causes:
            raise ValueError(f"规则 {rule_id} 的 causes 必须是非空列表")

        return cls(
            rule_id=rule_id,
            name=name,
            kind=kind,
            condition_a=condition_a,
            condition_b=condition_b,
            same_scope=same_scope,
            causes=causes,
            severity=severity,
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "kind": self.kind,
            "condition_a": copy.deepcopy(dict(self.condition_a)),
            "condition_b": copy.deepcopy(dict(self.condition_b)),
            "same_scope": copy.deepcopy(dict(self.same_scope)),
            "causes": list(self.causes),
            "severity": self.severity,
            "enabled": bool(self.enabled),
        }


@dataclass(frozen=True)
class ConflictEvent:
    """规则生成的合成冲突事件。它不属于 v2 真实对话事件链。"""

    event_id: str
    rule_id: str
    participants: Tuple[Mapping[str, Any], ...]
    causes: Tuple[str, ...]
    narrative: str
    tick: int
    created_at: str
    evidence: Tuple[Mapping[str, Any], ...]
    kind: str = ""
    rule_name: str = ""
    severity: str = "medium"
    idempotency_key: str = ""
    source: str = "rules_engine"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "rule_id": self.rule_id,
            "participants": [copy.deepcopy(dict(item)) for item in self.participants],
            "causes": list(self.causes),
            "narrative": self.narrative,
            "tick": int(self.tick),
            "created_at": self.created_at,
            "evidence": [copy.deepcopy(dict(item)) for item in self.evidence],
            "kind": self.kind,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "idempotency_key": self.idempotency_key,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ConflictEvent":
        data = dict(data or {})
        return cls(
            event_id=str(data.get("event_id") or ""),
            rule_id=str(data.get("rule_id") or ""),
            participants=tuple(dict(item) for item in (data.get("participants") or [])),
            causes=tuple(str(item) for item in (data.get("causes") or [])),
            narrative=str(data.get("narrative") or ""),
            tick=int(data.get("tick") or 0),
            created_at=str(data.get("created_at") or utcnow_iso()),
            evidence=tuple(dict(item) for item in (data.get("evidence") or [])),
            kind=str(data.get("kind") or ""),
            rule_name=str(data.get("rule_name") or ""),
            severity=str(data.get("severity") or "medium"),
            idempotency_key=str(data.get("idempotency_key") or ""),
            source=str(data.get("source") or "rules_engine"),
        )


def _validate_condition(node: Any, where: str) -> Dict[str, Any]:
    if not isinstance(node, Mapping):
        raise ValueError(f"{where} 必须是对象")
    node = dict(node)
    if "all" in node or "any" in node:
        if set(node.keys()) != {"all"} and set(node.keys()) != {"any"}:
            raise ValueError(f"{where} 的 all/any 不能与其它字段混用")
        key = "all" if "all" in node else "any"
        children = node.get(key)
        if not isinstance(children, list) or not children:
            raise ValueError(f"{where}.{key} 必须是非空数组")
        return {key: [_validate_condition(child, f"{where}.{key}") for child in children]}

    field = str(node.get("field") or "").strip()
    op = str(node.get("op") or "").strip()
    if not field:
        raise ValueError(f"{where}.field 不能为空")
    if op not in ALLOWED_OPS:
        raise ValueError(f"{where}.op 不支持: {op}")
    if "value" not in node:
        raise ValueError(f"{where}.value 不能缺失")
    allowed_keys = {"field", "op", "value"}
    if set(node.keys()) - allowed_keys:
        raise ValueError(f"{where} 包含未支持字段: {sorted(set(node.keys()) - allowed_keys)}")
    return {"field": field, "op": op, "value": copy.deepcopy(node["value"])}


def _validate_scope(node: Any, where: str) -> Dict[str, Any]:
    if not isinstance(node, Mapping):
        raise ValueError(f"{where} 必须是对象")
    node = dict(node)
    field = str(node.get("field") or "").strip()
    if not field:
        raise ValueError(f"{where}.field 不能为空")
    if set(node.keys()) != {"field"}:
        raise ValueError(f"{where} 只支持 field")
    return {"field": field}


def _condition_fields(node: Mapping[str, Any]) -> List[str]:
    if "all" in node or "any" in node:
        fields: List[str] = []
        for child in node.get("all") or node.get("any") or []:
            fields.extend(_condition_fields(child))
        return fields
    return [str(node.get("field"))]


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _matches(attrs: Mapping[str, Any], condition: Mapping[str, Any]) -> bool:
    """受限字段比较；字段缺失返回 False，绝不默认填充。"""
    if "all" in condition or "any" in condition:
        children = condition.get("all") or condition.get("any") or []
        if "all" in condition:
            return all(_matches(attrs, child) for child in children)
        return any(_matches(attrs, child) for child in children)

    field = condition["field"]
    op = condition["op"]
    expected = condition.get("value")
    if field not in attrs or _is_missing(attrs.get(field)):
        return False
    actual = attrs.get(field)

    if op == "eq":
        return actual == expected
    if op == "ne":
        return actual != expected
    if op in {"gt", "gte", "lt", "lte"}:
        try:
            left = float(actual)
            right = float(expected)
        except (TypeError, ValueError):
            return False
        if op == "gt":
            return left > right
        if op == "gte":
            return left >= right
        if op == "lt":
            return left < right
        return left <= right
    if op == "contains":
        if isinstance(actual, (list, tuple, set)):
            return expected in actual
        return str(expected) in str(actual)
    if op == "in":
        return expected in actual if isinstance(expected, (list, tuple, set)) else False
    return False


def load_rules(path: Optional[str] = None) -> List[Rule]:
    config_path = os.path.abspath(path or RULES_CONFIG_PATH)
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception as exc:
        raise ValueError(f"规则配置读取失败: {config_path}: {exc}") from exc

    raw_rules = payload.get("rules") if isinstance(payload, Mapping) else None
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ValueError("规则配置缺少非空 rules 数组")

    rules: List[Rule] = []
    seen = set()
    for raw in raw_rules:
        rule = Rule.from_dict(raw)
        if rule.rule_id in seen:
            raise ValueError(f"rule_id 重复: {rule.rule_id}")
        seen.add(rule.rule_id)
        rules.append(rule)
    return rules


class JsonlRulesEventRepository:
    """规则事件独立存储，与真实事件哈希链完全隔离。"""

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._loaded = False
        self._records: List[ConflictEvent] = []
        self._by_key: Dict[str, ConflictEvent] = {}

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
                        record = ConflictEvent.from_dict(json.loads(line))
                    except Exception as exc:
                        raise RulesEngineError(
                            f"规则事件文件第 {line_number} 行损坏: {exc}", 500
                        ) from exc
                    self._records.append(record)
                    key = record.idempotency_key or record.event_id
                    self._by_key[key] = record
        self._loaded = True

    def all(self) -> List[ConflictEvent]:
        with self._lock:
            self._ensure_loaded()
            return list(self._records)

    def append_if_absent(self, record: ConflictEvent) -> Tuple[ConflictEvent, bool]:
        with self._lock:
            self._ensure_loaded()
            key = record.idempotency_key or record.event_id
            existing = self._by_key.get(key)
            if existing is not None:
                return existing, False
            if any(item.event_id == record.event_id for item in self._records):
                raise RulesEngineError(f"规则事件 ID 重复: {record.event_id}", 500)

            directory = os.path.dirname(self.file_path) or "."
            os.makedirs(directory, exist_ok=True)
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        record.to_dict(),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ) + "\n"
                )
                f.flush()
                os.fsync(f.fileno())
            self._records.append(record)
            self._by_key[key] = record
            return record, True


class RulesEngine:
    def __init__(
        self,
        *,
        entities: EntityService,
        events: Any,
        rules_path: Optional[str] = None,
        events_file: Optional[str] = None,
    ):
        self._entities = entities
        self._events = events
        self._rules = load_rules(rules_path)
        if events_file is None:
            raise ValueError("events_file 不能为空")
        self._repository = JsonlRulesEventRepository(events_file)

    @property
    def repository(self) -> JsonlRulesEventRepository:
        return self._repository

    def evaluate(self, *, char_id: Optional[str] = None) -> Dict[str, Any]:
        """只读推演；返回本轮新增事件、已存在事件与被跳过规则。"""
        scene = self._events.scene_snapshot()
        tick = int(scene.get("tick") or 0)

        views = [
            view for view in self._entities.public_views()
            if view.get("entity_type") == "character"
        ]
        views.sort(key=lambda item: str(item.get("entity_id") or ""))

        target_id: Optional[str] = None
        if char_id:
            raw = str(char_id).strip()
            if not raw:
                raise RulesEngineError("char_id 不能为空", 400)
            target_id = raw if raw.startswith("character:") else f"character:{raw}"
            if not any(view.get("entity_id") == target_id for view in views):
                raise RulesEngineError(f"角色实体不存在: {char_id}", 404)

        new_events: List[Dict[str, Any]] = []
        duplicate_events: List[Dict[str, Any]] = []
        skipped: List[Dict[str, Any]] = []

        for rule in self._rules:
            if not rule.enabled:
                skipped.append({
                    "rule_id": rule.rule_id,
                    "name": rule.name,
                    "reason": "规则已禁用",
                })
                continue

            required_fields = _condition_fields(rule.condition_a)
            required_fields.extend(_condition_fields(rule.condition_b))
            required_fields.append(str(rule.same_scope["field"]))
            required_fields = list(dict.fromkeys(required_fields))

            missing = []
            for view in views:
                attrs = view.get("public_attributes") or {}
                for field in required_fields:
                    if field not in attrs or _is_missing(attrs.get(field)):
                        missing.append({
                            "entity_id": view.get("entity_id"),
                            "field": field,
                        })
            if missing:
                detail = "，".join(
                    f"{item['entity_id']} 缺少 {item['field']}"
                    for item in missing[:6]
                )
                if len(missing) > 6:
                    detail += f" 等 {len(missing)} 处"
                skipped.append({
                    "rule_id": rule.rule_id,
                    "name": rule.name,
                    "reason": f"字段缺失，跳过规则：{detail}",
                })
                continue

            pairs = itertools.combinations(views, 2)
            matched = 0
            for left, right in pairs:
                if target_id and target_id not in {
                    left.get("entity_id"), right.get("entity_id")
                }:
                    continue
                if not self._same_scope(rule, left, right):
                    continue
                attrs_left = left.get("public_attributes") or {}
                attrs_right = right.get("public_attributes") or {}
                if not (
                    (_matches(attrs_left, rule.condition_a)
                     and _matches(attrs_right, rule.condition_b))
                    or (_matches(attrs_left, rule.condition_b)
                        and _matches(attrs_right, rule.condition_a))
                ):
                    continue
                matched += 1
                record = self._build_event(
                    rule=rule,
                    left=left,
                    right=right,
                    required_fields=required_fields,
                    tick=tick,
                )
                stored, created = self._repository.append_if_absent(record)
                if created:
                    new_events.append(stored.to_dict())
                else:
                    duplicate_events.append(stored.to_dict())

            if matched == 0:
                skipped.append({
                    "rule_id": rule.rule_id,
                    "name": rule.name,
                    "reason": "无满足条件的同域参与者组合",
                })

        return {
            "version": "v2",
            "tick": tick,
            "char_id": char_id,
            "rules_evaluated": sum(1 for rule in self._rules if rule.enabled),
            "events": new_events,
            "duplicates": duplicate_events,
            "skipped": skipped,
        }

    def list_events(
        self,
        *,
        rule_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        if limit < 1 or limit > MAX_RULE_EVENTS_LIMIT:
            raise RulesEngineError(
                f"limit 必须在 1-{MAX_RULE_EVENTS_LIMIT} 之间", 400
            )
        if offset < 0:
            raise RulesEngineError("offset 必须 >= 0", 400)
        records = self._repository.all()
        if rule_id:
            records = [item for item in records if item.rule_id == rule_id]
        total = len(records)
        page = records[offset:offset + limit]
        return {
            "version": "v2",
            "rule_id": rule_id,
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": [item.to_dict() for item in page],
        }

    @staticmethod
    def _same_scope(rule: Rule, left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
        field = str(rule.same_scope["field"])
        left_attrs = left.get("public_attributes") or {}
        right_attrs = right.get("public_attributes") or {}
        if field not in left_attrs or field not in right_attrs:
            return False
        left_value = left_attrs.get(field)
        right_value = right_attrs.get(field)
        if _is_missing(left_value) or _is_missing(right_value):
            return False
        return left_value == right_value

    @staticmethod
    def _build_event(
        *,
        rule: Rule,
        left: Mapping[str, Any],
        right: Mapping[str, Any],
        required_fields: Sequence[str],
        tick: int,
    ) -> ConflictEvent:
        first, second = sorted(
            (left, right), key=lambda item: str(item.get("entity_id") or "")
        )
        scope_field = str(rule.same_scope["field"])
        scope_value = (first.get("public_attributes") or {}).get(scope_field)
        participants = [
            {
                "entity_id": item.get("entity_id"),
                "name": item.get("name"),
            }
            for item in (first, second)
        ]
        evidence: List[Dict[str, Any]] = []
        for item in (first, second):
            attrs = item.get("public_attributes") or {}
            for field in required_fields:
                value = attrs.get(field)
                if _is_missing(value):
                    continue
                evidence.append({
                    "entity_id": item.get("entity_id"),
                    "field": field,
                    "value": copy.deepcopy(value),
                    "source": "public_attributes",
                })
        evidence.sort(key=lambda item: (str(item["entity_id"]), str(item["field"])))

        idempotency_key = (
            f"{rule.rule_id}|{first.get('entity_id')}|{second.get('entity_id')}"
            f"|{scope_field}={scope_value}"
        )
        kind_phrase = {
            "moral_conflict": "因道德立场相斥",
            "resource_competition": "因争夺同一资源点",
            "belief_clash": "因核心信念冲突",
        }.get(rule.kind, "因规则命中")
        narrative = (
            f"{first.get('name')}与{second.get('name')}在"
            f"{scope_field}={scope_value}上{kind_phrase}，触发「{rule.name}」。"
        )

        return ConflictEvent(
            event_id=f"rule_evt_{uuid.uuid4().hex[:16]}",
            rule_id=rule.rule_id,
            participants=tuple(participants),
            causes=tuple(rule.causes),
            narrative=narrative,
            tick=int(tick),
            created_at=utcnow_iso(),
            evidence=tuple(evidence),
            kind=rule.kind,
            rule_name=rule.name,
            severity=rule.severity,
            idempotency_key=idempotency_key,
        )
