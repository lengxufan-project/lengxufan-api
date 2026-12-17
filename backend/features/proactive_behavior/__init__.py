"""features.proactive_behavior —— 角色缺席期间的自主行为（最小 MVP）。"""
from features.proactive_behavior.config_loader import (
    load_proactive_config,
    reload_proactive_config,
)
from features.proactive_behavior.service import (
    get_recent_proactive_actions,
    simulate_absence,
)
from features.proactive_behavior.store import ProactiveStore

__all__ = [
    "ProactiveStore",
    "get_recent_proactive_actions",
    "load_proactive_config",
    "reload_proactive_config",
    "simulate_absence",
]
