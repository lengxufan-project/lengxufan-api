"""实体与身份模块的数据结构。

设计约束：
- IdentityCore 是客观事实，创建后冻结，不存在任何更新路径。
- secrets 只用于服务端持久化和权限审计，公共视图永远不包含它。
- EntityRecord 对外只暴露 public_view()，避免子系统读到隐藏事实。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Dict, Mapping, Optional

ENTITY_TYPES = frozenset({"character", "user", "item", "faction"})

# 这些字段属于“客观事实/秘密”边界，任何 profile 更新都必须拒绝。
SENSITIVE_KEYS = frozenset({
    "identity",
    "identity_core",
    "real_name",
    "real_identity",
    "verified_facts",
    "secrets",
    "secret",
    "hidden_secrets",
})


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class IdentityCore:
    """身份核心：客观事实，只允许在实体创建时写入一次。"""

    real_name: str
    real_identity: str
    verified: bool = True
    source: str = "authoritative_registry"
    sealed_at: str = field(default_factory=utcnow_iso)

    def __post_init__(self):
        if not str(self.real_name or "").strip():
            raise ValueError("IdentityCore.real_name 不能为空")
        if not str(self.real_identity or "").strip():
            raise ValueError("IdentityCore.real_identity 不能为空")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "real_name": self.real_name,
            "real_identity": self.real_identity,
            "verified": bool(self.verified),
            "source": self.source,
            "sealed_at": self.sealed_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "IdentityCore":
        data = dict(data or {})
        return cls(
            real_name=str(data.get("real_name", "")),
            real_identity=str(data.get("real_identity", "")),
            verified=bool(data.get("verified", True)),
            source=str(data.get("source", "unknown")),
            sealed_at=str(data.get("sealed_at", utcnow_iso())),
        )


@dataclass(frozen=True)
class EntityRecord:
    """静态实体记录。字段冻结，写入走 repository 的整条替换。"""

    entity_id: str
    entity_type: str
    name: str
    gender: str
    identity_core: IdentityCore
    secrets: Mapping[str, str] = field(default_factory=dict, repr=False)
    public_attributes: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)
    revision: int = 0
    created_at: str = field(default_factory=utcnow_iso)
    updated_at: str = field(default_factory=utcnow_iso)

    def __post_init__(self):
        if not str(self.entity_id or "").strip():
            raise ValueError("entity_id 不能为空")
        if self.entity_type not in ENTITY_TYPES:
            raise ValueError(f"不支持的实体类型: {self.entity_type}")
        if not isinstance(self.identity_core, IdentityCore):
            raise TypeError("identity_core 必须是 IdentityCore")

        # 冻结可变容器的顶层，避免持有者原地修改实体记录。
        object.__setattr__(self, "secrets", MappingProxyType(copy.deepcopy(dict(self.secrets or {}))))
        object.__setattr__(
            self, "public_attributes",
            MappingProxyType(copy.deepcopy(dict(self.public_attributes or {})))
        )
        object.__setattr__(self, "metadata", MappingProxyType(copy.deepcopy(dict(self.metadata or {}))))

    def public_view(self) -> Dict[str, Any]:
        """给认知/事件/记忆/回复引擎的唯一公开视图。"""
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "name": self.name,
            "gender": self.gender,
            "has_secrets": bool(self.secrets),
            "public_attributes": copy.deepcopy(dict(self.public_attributes)),
        }

    def to_dict(self) -> Dict[str, Any]:
        """仅供持久化层使用，包含 secrets，禁止传给其它模块。"""
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "name": self.name,
            "gender": self.gender,
            "identity_core": self.identity_core.to_dict(),
            "secrets": copy.deepcopy(dict(self.secrets)),
            "public_attributes": copy.deepcopy(dict(self.public_attributes)),
            "metadata": copy.deepcopy(dict(self.metadata)),
            "revision": self.revision,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EntityRecord":
        return cls(
            entity_id=str(data.get("entity_id", "")),
            entity_type=str(data.get("entity_type", "")),
            name=str(data.get("name", "")),
            gender=str(data.get("gender", "未知")),
            identity_core=IdentityCore.from_dict(data.get("identity_core") or {}),
            secrets=data.get("secrets") or {},
            public_attributes=data.get("public_attributes") or {},
            metadata=data.get("metadata") or {},
            revision=int(data.get("revision", 0)),
            created_at=str(data.get("created_at", utcnow_iso())),
            updated_at=str(data.get("updated_at", utcnow_iso())),
        )
