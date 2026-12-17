"""实体与身份模块（Entity / Identity）。"""
from .errors import (
    EntityAlreadyExists,
    EntityError,
    EntityNotFound,
    EntityStoreCorruption,
    ProtectedFieldViolation,
)
from .models import EntityRecord, IdentityCore, SENSITIVE_KEYS, ENTITY_TYPES
from .repository import JsonEntityRepository
from .service import EntityService

__all__ = [
    "EntityService",
    "JsonEntityRepository",
    "EntityRecord",
    "IdentityCore",
    "ENTITY_TYPES",
    "SENSITIVE_KEYS",
    "EntityAlreadyExists",
    "EntityError",
    "EntityNotFound",
    "EntityStoreCorruption",
    "ProtectedFieldViolation",
]
