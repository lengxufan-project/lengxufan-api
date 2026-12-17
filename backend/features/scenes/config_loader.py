"""scenes.json 配置加载器。

默认路径 backend/config/scenes.json；文件缺失时返回内置最小字典，
保证系统在配置文件被误删时仍可运行（回退到旧的 LOCATION_INTENTS 硬编码）。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from paths import CONFIG_DIR

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "locations": {
        "307室": {
            "keywords": ["307", "307室", "宿舍", "回宿舍", "回寝室"],
            "visible_items": [],
            "forbidden_items": [],
            "environment": "",
            "info_channels": ["307室室友在场，可以询问室友", "宿舍走廊有公告栏"],
            "danger_words": [],
            "danger_level": 1,
        },
    },
    "location_defaults": {
        "keywords": [],
        "visible_items": [],
        "forbidden_items": [],
        "environment": "",
        "info_channels": [],
        "danger_words": [],
        "danger_level": 1,
    },
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_default_path() -> str:
    return os.path.join(CONFIG_DIR, "scenes.json")


def load_scenes_config(
    config_path: Optional[str] = None,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """加载 scenes.json 配置。文件不存在/损坏时返回内置默认 dict。"""
    global _cache
    if _cache is not None and not force_reload:
        return _cache

    resolved_path = config_path or _resolve_default_path()
    try:
        with open(resolved_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        data = json.loads(json.dumps(_DEFAULT_CONFIG, ensure_ascii=False))

    if not isinstance(data, dict):
        data = json.loads(json.dumps(_DEFAULT_CONFIG, ensure_ascii=False))

    # 补全缺失的顶层字段
    data.setdefault("locations", {})
    defaults = data.setdefault("location_defaults", _DEFAULT_CONFIG["location_defaults"])
    if not isinstance(data["locations"], dict):
        data["locations"] = {}

    # 对每个 location 补全缺省字段，防止下游访问 KeyError
    for loc_name, loc_data in list(data["locations"].items()):
        if not isinstance(loc_data, dict):
            data["locations"][loc_name] = dict(defaults)
            continue
        merged = dict(defaults)
        merged.update(loc_data)
        data["locations"][loc_name] = merged

    # 默认 location 也补全，保证任何未知 location 都有返回值
    if "__default__" not in data["locations"]:
        data["locations"]["__default__"] = dict(defaults)

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None


def get_location_data(location: str, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """获取某个 location 的配置数据；位置不存在时返回默认配置副本（不抛错）。"""
    cfg = config or load_scenes_config()
    locations = cfg.get("locations") or {}
    defaults = cfg.get("location_defaults") or {}
    loc = str(location or "").strip()
    data = locations.get(loc) or locations.get("__default__") or defaults
    result = dict(defaults) if isinstance(defaults, dict) else {}
    if isinstance(data, dict):
        result.update(data)
    return result


def build_location_intent_list(config: Optional[Dict[str, Any]] = None) -> List[tuple]:
    """构建 detect_location_intent 用的 (location, keywords) 列表。"""
    cfg = config or load_scenes_config()
    locations = cfg.get("locations") or {}
    result: List[tuple] = []
    seen_default = False
    for name, data in locations.items():
        if name == "__default__":
            seen_default = True
            continue
        if not isinstance(data, dict):
            continue
        keywords = data.get("keywords") or []
        if keywords:
            result.append((str(name), tuple(str(k) for k in keywords)))
    return result


def build_info_channels_map(config: Optional[Dict[str, Any]] = None) -> Dict[str, List[str]]:
    """构建 info_channels_for 用的 location -> info_channels 映射。"""
    cfg = config or load_scenes_config()
    locations = cfg.get("locations") or {}
    result: Dict[str, List[str]] = {}
    for name, data in locations.items():
        if name == "__default__" or not isinstance(data, dict):
            continue
        channels = data.get("info_channels") or []
        result[str(name)] = [str(c) for c in channels]
    return result
