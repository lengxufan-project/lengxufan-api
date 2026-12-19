"""environment_sense —— 角色对当前场景环境的感知（最小 MVP）。

公开接口：
- advance_environment / get_environment / render_environment_notes
- EnvironmentStore
- load_environment_config / reload_environment_config
"""
from features.environment_sense.config_loader import (
    load_environment_config,
    reload_environment_config,
)
from features.environment_sense.service import (
    advance_environment,
    get_environment,
    render_environment_notes,
)
from features.environment_sense.store import EnvironmentStore

__all__ = [
    "EnvironmentStore",
    "advance_environment",
    "get_environment",
    "render_environment_notes",
    "load_environment_config",
    "reload_environment_config",
]
