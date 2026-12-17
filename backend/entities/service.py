"""实体与身份模块服务。

这个模块只向外提供：
- public_view: 不含秘密/身份核心的公开视图；
- update_profile: 仅允许白名单公开属性的受限写入；
- identity_seal: 身份核心的哈希封印，用于审计，不泄露原文；
- secret_values: 仅供中控做输出硬拦截的只读出口（不得写入事件/记忆/认知）。

任何子系统都无法通过本服务改写 IdentityCore 或 secrets。
"""
from __future__ import annotations

import copy
import hashlib
import json
import threading
from dataclasses import replace
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .errors import EntityAlreadyExists, EntityNotFound, ProtectedFieldViolation
from .models import (
    ENTITY_TYPES,
    SENSITIVE_KEYS,
    EntityRecord,
    IdentityCore,
    utcnow_iso,
)
from .repository import JsonEntityRepository


class EntityService:
    def __init__(self, repository: JsonEntityRepository):
        self._repository = repository
        self._lock = threading.RLock()

    # ---- 创建/读取 ----

    def has_entity(self, entity_id: str) -> bool:
        return self._repository.get(entity_id) is not None

    def create_entity(
        self,
        *,
        entity_id: str,
        entity_type: str,
        name: str,
        gender: str,
        identity_core: IdentityCore,
        secrets: Optional[Mapping[str, str]] = None,
        public_attributes: Optional[Mapping[str, Any]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """只应在系统引导/权威数据导入时调用。"""
        if entity_type not in ENTITY_TYPES:
            raise ValueError(f"不支持的实体类型: {entity_type}")
        with self._lock:
            if self._repository.get(entity_id) is not None:
                raise EntityAlreadyExists(entity_id)
            record = EntityRecord(
                entity_id=entity_id,
                entity_type=entity_type,
                name=name,
                gender=gender,
                identity_core=identity_core,
                secrets=secrets or {},
                public_attributes=public_attributes or {},
                metadata=metadata or {},
            )
            self._repository.upsert(record)
            return record.public_view()

    def ensure_seed(self, records: Iterable[EntityRecord]) -> int:
        """幂等引导：已存在的实体绝不覆盖，避免重启篡改身份。"""
        created = 0
        with self._lock:
            for record in records:
                if self._repository.get(record.entity_id) is None:
                    self._repository.upsert(record)
                    created += 1
        return created

    def public_view(self, entity_id: str) -> Dict[str, Any]:
        """高频只读入口；绝不返回 secrets / identity_core。"""
        record = self._repository.get(entity_id)
        if record is None:
            raise EntityNotFound(entity_id)
        return record.public_view()

    def public_views(self) -> List[Dict[str, Any]]:
        """只读列表入口：逐条走 public_view，绝不带出秘密字段。"""
        return [record.public_view() for record in self._repository.all()]

    def metadata_view(self, entity_id: str) -> Dict[str, Any]:
        """供导入合并锚点等非秘密元数据；绝不返回 secrets / identity_core。"""
        record = self._repository.get(entity_id)
        if record is None:
            raise EntityNotFound(entity_id)
        return copy.deepcopy(dict(record.metadata))

    def identity_seal(self, entity_id: str) -> Dict[str, Any]:
        """返回身份核心的不可逆摘要与封印元数据，供审计比对。"""
        record = self._repository.get(entity_id)
        if record is None:
            raise EntityNotFound(entity_id)
        core = record.identity_core
        raw = json.dumps(
            [core.real_name, core.real_identity, core.source],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return {
            "entity_id": entity_id,
            "digest": hashlib.sha256(raw).hexdigest()[:32],
            "verified": bool(core.verified),
            "source": core.source,
            "sealed_at": core.sealed_at,
        }

    def secret_values(self, entity_id: str) -> Dict[str, str]:
        """仅供中控做输出硬拦截：返回 字段名 -> 明文。

        这是 secrets 唯一的读取出口，调用方只能是 orchestrator 的拦截逻辑。
        返回值禁止写入事件、记忆、认知或任何公开视图。
        """
        record = self._repository.get(entity_id)
        if record is None:
            raise EntityNotFound(entity_id)
        values: Dict[str, str] = {}
        core = record.identity_core
        # 与公开名相同的 real_name 已属于公开信息，不作为秘密拦截。
        if str(core.real_name or "").strip() and core.real_name != record.name:
            values["identity_core.real_name"] = core.real_name
        if str(core.real_identity or "").strip():
            values["identity_core.real_identity"] = core.real_identity
        for key, value in record.secrets.items():
            values[f"secrets.{key}"] = str(value)
        return values

    def apply_user_identity(
        self,
        entity_id: str,
        *,
        name: Optional[str] = None,
        public_attributes: Optional[Mapping[str, Any]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """幂等写入玩家公开身份（仅限 user 实体）。

        只改公开名/public_attributes/metadata；IdentityCore 与 secrets 保持冻结，
        因此不会绕过“身份核心创建后不可改写”的约束。
        """
        with self._lock:
            record = self._repository.get(entity_id)
            if record is None:
                raise EntityNotFound(entity_id)
            if record.entity_type != "user":
                raise ValueError("仅允许更新用户实体的公开身份")
            if public_attributes is not None:
                self._assert_no_sensitive_keys(public_attributes, entity_id)
            if metadata is not None:
                self._assert_no_sensitive_keys(metadata, entity_id)

            merged_public = copy.deepcopy(dict(record.public_attributes))
            if public_attributes is not None:
                merged_public.update(copy.deepcopy(dict(public_attributes)))
            merged_metadata = copy.deepcopy(dict(record.metadata))
            if metadata is not None:
                merged_metadata.update(copy.deepcopy(dict(metadata)))

            next_name = str(record.name if name is None else name).strip() or record.name
            updated = replace(
                record,
                name=next_name,
                public_attributes=merged_public,
                metadata=merged_metadata,
                revision=record.revision + 1,
                updated_at=utcnow_iso(),
            )
            self._repository.upsert(updated)
            return updated.public_view()

    # ---- 受限写入 ----

    def update_profile(
        self,
        entity_id: str,
        *,
        public_attributes: Optional[Mapping[str, Any]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """仅允许扩展公开属性/元数据，不存在修改身份或秘密的入参。"""
        if public_attributes is None and metadata is None:
            raise ValueError("没有可更新的字段")
        with self._lock:
            record = self._repository.get(entity_id)
            if record is None:
                raise EntityNotFound(entity_id)

            if public_attributes is not None:
                self._assert_no_sensitive_keys(public_attributes, entity_id)
            if metadata is not None:
                self._assert_no_sensitive_keys(metadata, entity_id)

            merged_public = copy.deepcopy(dict(record.public_attributes))
            if public_attributes is not None:
                merged_public.update(copy.deepcopy(dict(public_attributes)))
            merged_metadata = copy.deepcopy(dict(record.metadata))
            if metadata is not None:
                merged_metadata.update(copy.deepcopy(dict(metadata)))

            updated = replace(
                record,
                public_attributes=merged_public,
                metadata=merged_metadata,
                revision=record.revision + 1,
                updated_at=utcnow_iso(),
            )
            self._repository.upsert(updated)
            return updated.public_view()

    def _assert_no_sensitive_keys(self, value: Any, entity_id: str, path: str = "") -> None:
        if isinstance(value, Mapping):
            for key, child in value.items():
                key_name = str(key).strip().lower()
                if key_name in SENSITIVE_KEYS:
                    raise ProtectedFieldViolation(
                        entity_id,
                        {f"{path}.{key}" if path else str(key)},
                    )
                self._assert_no_sensitive_keys(child, entity_id, f"{path}.{key}" if path else str(key))
        elif isinstance(value, (list, tuple)):
            for index, child in enumerate(value):
                self._assert_no_sensitive_keys(child, entity_id, f"{path}[{index}]")
