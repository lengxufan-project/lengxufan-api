"""虚拟生命体中控流水线（唯一编排层）—— 薄兼容门面。

v2 物理拆分：核心逻辑已迁移到 backend/runtime/ 子包。
本文件只做符号重导出，保证所有既有 import 路径继续可用：
    from orchestrator import (
        VirtualBeingOrchestrator, get_orchestrator, build_orchestrator,
        reset_orchestrator, hostility_delta, hostility_view,
        default_reply_engine, OrchestrationError, _default_v2_data_dir,
    )
"""
from __future__ import annotations

# ---- runtime 子包 ----
from runtime.context import ChatContext
from runtime.factory import (
    _default_v2_data_dir,
    build_orchestrator,
    get_orchestrator,
    reset_orchestrator,
)
from runtime.hostility import (
    DEFAULT_HOSTILITY,
    HOSTILITY_CALM_WORDS,
    HOSTILITY_COERCIVE_PATTERNS,
    HOSTILITY_DANGER_WORDS,
    HOSTILITY_HOSTILE_WORDS,
    HOSTILITY_MAX,
    HOSTILITY_MIN,
    HOSTILITY_SCORES,
    HOSTILITY_TURN_DOWN_CAP,
    HOSTILITY_TURN_UP_CAP,
    _clamp_hostility,
    hostility_delta,
    hostility_view,
)
from runtime.orchestrator import (
    MAX_OUTLINE_EVENTS,
    MAX_ENTITY_LIST_LIMIT,
    ENTITY_LIST_TYPES,
    OrchestrationError,
    VirtualBeingOrchestrator,
)
from runtime.reply_fallback import (
    ReplyEngine,
    _normalize_identity_tags,
    default_reply_engine,
)

__all__ = [
    "ChatContext",
    "DEFAULT_HOSTILITY",
    "ENTITY_LIST_TYPES",
    "HOSTILITY_CALM_WORDS",
    "HOSTILITY_COERCIVE_PATTERNS",
    "HOSTILITY_DANGER_WORDS",
    "HOSTILITY_HOSTILE_WORDS",
    "HOSTILITY_MAX",
    "HOSTILITY_MIN",
    "HOSTILITY_SCORES",
    "HOSTILITY_TURN_DOWN_CAP",
    "HOSTILITY_TURN_UP_CAP",
    "MAX_ENTITY_LIST_LIMIT",
    "MAX_OUTLINE_EVENTS",
    "OrchestrationError",
    "ReplyEngine",
    "VirtualBeingOrchestrator",
    "_clamp_hostility",
    "_default_v2_data_dir",
    "_normalize_identity_tags",
    "build_orchestrator",
    "default_reply_engine",
    "get_orchestrator",
    "hostility_delta",
    "hostility_view",
    "reset_orchestrator",
]
