"""world_tick 配置加载器。

默认路径 backend/config/world_tick.json；文件缺失/损坏时返回内置默认。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "max_per_turn": 1,
    "categories": [
        "ambient",
        "personnel",
        "environment",
    ],
    "templates": {
        "ambient": "{location}里传来{detail}声。",
        "personnel": "{person}走过来，{action}。",
        "environment": "{location}的{detail}有些异样。",
    },
    "sample_details": {
        "ambient": ["翻书", "脚步", "水开", "铃声"],
        "person": ["宿管阿姨", "保洁大爷", "一个穿校服的女生", "外卖员"],
        "action": ["扫了一眼", "放下东西就走", "和旁边的人说", "哼着歌"],
        "detail": ["灯光", "空调", "风扇", "窗帘"],
    },
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    return os.path.join(CONFIG_DIR, "world_tick.json")


def load_world_tick_config(
    config_path: Optional[str] = None,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """加载 world_tick 配置。文件不存在/损坏时返回内置默认 dict。"""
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

    # 补全顶层缺省字段
    for key in _DEFAULT_CONFIG:
        data.setdefault(key, _DEFAULT_CONFIG[key])

    # 强制关键类型
    try:
        data["max_per_turn"] = max(0, int(data.get("max_per_turn", 1)))
    except (TypeError, ValueError):
        data["max_per_turn"] = 1

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None
