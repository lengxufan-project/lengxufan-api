"""memory_cognition 配置加载器。

默认路径 backend/config/memory_cognition.json；文件缺失时返回内置默认值，
保证系统在配置文件被误删时仍可运行。配置在进程内缓存，避免每轮 degrade() 读磁盘。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 2,
    "arousal_policy": {
        "decay_half_life_hours": 12.0,
        "salience_weight": 0.4,
        "arousal_weight": 0.35,
        "access_weight": 0.15,
        "importance_weight": 0.1,
        "min_effective_importance": 0.05,
    },
    "consistency_gate": {
        "enabled": True,
        "belief_conflict_threshold": 0.65,
        "salience_contradiction_threshold": 0.7,
        "max_trace_entries": 20,
    },
    "write_policy": {
        "arousal_weights": {
            "hostility_weight": 0.5,
            "belief_intensity_weight": 0.25,
            "length_punctuation_weight": 0.15,
            "generic_floor_weight": 0.1,
        },
        "salience_weights": {
            "mainline_active_weight": 0.4,
            "identity_touched_weight": 0.3,
            "location_relevance_weight": 0.2,
            "generic_floor_weight": 0.1,
        },
        "hostility_delta_saturation": 6,
        "hostility_signals_saturation": 3,
        "belief_confidence_threshold": 0.8,
    },
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    """优先走项目根 paths.CONFIG_DIR；导入失败时回退向上翻目录。"""
    import sys as _sys
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if root not in _sys.path:
        _sys.path.insert(0, root)
    try:
        from paths import CONFIG_DIR  # type: ignore
        return os.path.join(CONFIG_DIR, "memory_cognition.json")
    except ImportError:
        here = os.path.dirname(os.path.abspath(__file__))
        features_dir = os.path.dirname(here)
        backend_dir = os.path.dirname(features_dir)
        return os.path.join(backend_dir, "config", "memory_cognition.json")


def load_config(
    config_path: Optional[str] = None,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """加载并返回 memory_cognition 配置。

    - config_path 为 None 时走默认路径
    - 文件不存在时返回内置默认 dict（不抛异常）
    - force_reload=True 时忽略缓存重新读盘
    """
    global _cache
    if _cache is not None and not force_reload:
        return _cache

    resolved_path = config_path or _resolve_default_path()
    try:
        with open(resolved_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        data = dict(_DEFAULT_CONFIG)

    if not isinstance(data, dict):
        data = dict(_DEFAULT_CONFIG)

    _cache = data
    return data


def reset_cache() -> None:
    """测试用：清空缓存。"""
    global _cache
    _cache = None
