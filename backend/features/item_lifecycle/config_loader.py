"""item_lifecycle 配置加载器。

默认路径 backend/config/item_lifecycle.json；文件缺失时返回内置默认值；
进程内缓存，支持 ILC_STEP_MINUTES 环境变量覆盖 degradation_minutes_step。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "global_multiplier": 1.0,
    "state_thresholds": {"worn_at": 30, "broken_at": 10, "depleted_at": 0},
    "per_type_defaults": {
        "weapon": {"durability": 100, "multiplier": 1.0},
        "consumable": {"durability": 240, "multiplier": 2.0},
        "tool": {"durability": 150, "multiplier": 0.8},
        "clothing": {"durability": 200, "multiplier": 0.5},
    },
    "degradation_minutes_step": 60,
    "condition_desc_map": {
        "intact": ["完好", "崭新"],
        "worn": ["表面已经磨损", "出现划痕"],
        "broken": ["已经坏掉了", "无法使用"],
        "depleted": ["被耗尽了", "剩余无几"],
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
        return os.path.join(CONFIG_DIR, "item_lifecycle.json")
    except ImportError:
        here = os.path.dirname(os.path.abspath(__file__))
        features_dir = os.path.dirname(here)
        backend_dir = os.path.dirname(features_dir)
        return os.path.join(backend_dir, "config", "item_lifecycle.json")


def load_config(
    config_path: Optional[str] = None,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    global _cache
    if _cache is not None and not force_reload:
        return _cache

    resolved_path = config_path or _resolve_default_path()
    try:
        with open(resolved_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        data = json.loads(json.dumps(_DEFAULT_CONFIG))

    if not isinstance(data, dict):
        data = json.loads(json.dumps(_DEFAULT_CONFIG))

    # 环境变量覆盖 step（便于测试快速触发衰减）
    env_step = os.environ.get("ILC_STEP_MINUTES")
    if env_step is not None:
        try:
            data["degradation_minutes_step"] = max(1, int(env_step))
        except ValueError:
            pass

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None
