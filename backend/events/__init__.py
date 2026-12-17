"""事件与状态模块（Interaction / Scene / Mainline / Time）。"""
from .errors import (
    AppendOnlyViolation,
    EventError,
    EventIntegrityError,
    EventNotFound,
    OwnershipLockViolation,
)
from .models import EventRecord, InitiatorKind, SceneState, GENESIS_HASH
from .repository import JsonlEventRepository
from .service import EventService

__all__ = [
    "EventService",
    "JsonlEventRepository",
    "EventRecord",
    "InitiatorKind",
    "SceneState",
    "GENESIS_HASH",
    "AppendOnlyViolation",
    "EventError",
    "EventIntegrityError",
    "EventNotFound",
    "OwnershipLockViolation",
]
