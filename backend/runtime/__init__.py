"""runtime 包：从 orchestrator.py 拆出的子模块。"""
from .hostility import (
    DEFAULT_HOSTILITY,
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
from .reply_fallback import default_reply_engine, _normalize_identity_tags
from .context import ChatContext
from .factory import (
    _default_v2_data_dir,
    build_orchestrator,
    get_orchestrator,
    reset_orchestrator,
)
from .chat_pipeline import (
    FeatureRegistry,
    FeatureStage,
    run_chat_pipeline,
)
from .orchestrator import VirtualBeingOrchestrator

__all__ = [
    "DEFAULT_HOSTILITY",
    "HOSTILITY_COERCIVE_PATTERNS",
    "HOSTILITY_DANGER_WORDS",
    "HOSTILITY_HOSTILE_WORDS",
    "HOSTILITY_MAX",
    "HOSTILITY_MIN",
    "HOSTILITY_SCORES",
    "HOSTILITY_TURN_DOWN_CAP",
    "HOSTILITY_TURN_UP_CAP",
    "VirtualBeingOrchestrator",
    "ChatContext",
    "FeatureRegistry",
    "FeatureStage",
    "build_orchestrator",
    "default_reply_engine",
    "get_orchestrator",
    "hostility_delta",
    "hostility_view",
    "reset_orchestrator",
    "run_chat_pipeline",
]
