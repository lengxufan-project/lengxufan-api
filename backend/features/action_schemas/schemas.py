"""ActionSchema dataclass 和 SchemaRegistry 的简洁重导出。

config_loader.py 里已有完整实现，这里只是给 __init__.py 的 import 提供独立路径。
"""
from features.action_schemas.config_loader import (
    ActionSchema,
    SchemaRegistry,
    load_action_config,
    get_registry,
)

__all__ = [
    "ActionSchema",
    "SchemaRegistry",
    "load_action_config",
    "get_registry",
]
