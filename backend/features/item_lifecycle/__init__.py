"""物品生命周期模块（MVP）。

只在 features/item_lifecycle/ 暴露 advance_scene_items + advance_item_age，
状态判定/默认值/公开描述均在 state.py。
"""
from .advance import advance_item_age, advance_scene_items
from .config_loader import load_config, reset_cache
from .state import (
    default_lifecycle_meta,
    merge_lifecycle_meta,
    state_from_durability,
    condition_desc_for,
)

__all__ = [
    "advance_item_age",
    "advance_scene_items",
    "load_config",
    "reset_cache",
    "default_lifecycle_meta",
    "merge_lifecycle_meta",
    "state_from_durability",
    "condition_desc_for",
]
