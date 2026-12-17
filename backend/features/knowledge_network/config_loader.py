"""knowledge_network 配置加载（paths.CONFIG_DIR，缺失回退默认）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "knowledge_network.json")
_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "enabled": True,
    "edge_types": ["knows", "heard_of", "introduced_by", "recommended_to", "uncertain_claim"],
    "confidence_initial": 0.35,
    "confidence_bump_on_repeat": 0.1,
    "confidence_max": 0.9,
    "max_inject_edges": 8,
    "enable_introduction": True,
    "default_visibility": "character",
    "ttl_turns": 30,
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_knowledge_network_config(force_reload: bool = False) -> Dict[str, Any]:
    """加载 knowledge_network.json；缓存，force_reload=True 时强制重读。"""
    with _cache_lock:
        if not force_reload and _cache:
            return dict(_cache)
        cfg = dict(_DEFAULT_CONFIG)
        if os.path.isfile(_CONFIG_PATH):
            try:
                with open(_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    cfg.update(data)
            except (OSError, json.JSONDecodeError):
                pass

        # 类型校验 + 边界裁剪
        cfg["enabled"] = bool(cfg.get("enabled", True))
        edge_types = cfg.get("edge_types")
        if isinstance(edge_types, list) and edge_types:
            cfg["edge_types"] = [str(t) for t in edge_types if str(t).strip()] or list(_DEFAULT_CONFIG["edge_types"])
        else:
            cfg["edge_types"] = list(_DEFAULT_CONFIG["edge_types"])
        try:
            cfg["confidence_initial"] = max(0.1, min(0.95, float(cfg.get("confidence_initial", 0.35))))
        except (TypeError, ValueError):
            cfg["confidence_initial"] = 0.35
        try:
            cfg["confidence_bump_on_repeat"] = max(0.0, min(0.3, float(cfg.get("confidence_bump_on_repeat", 0.1))))
        except (TypeError, ValueError):
            cfg["confidence_bump_on_repeat"] = 0.1
        try:
            cfg["confidence_max"] = max(0.5, min(0.99, float(cfg.get("confidence_max", 0.9))))
        except (TypeError, ValueError):
            cfg["confidence_max"] = 0.9
        try:
            cfg["max_inject_edges"] = max(1, min(30, int(cfg.get("max_inject_edges", 8))))
        except (TypeError, ValueError):
            cfg["max_inject_edges"] = 8
        cfg["enable_introduction"] = bool(cfg.get("enable_introduction", True))
        vis = str(cfg.get("default_visibility", "character")).strip().lower()
        if vis not in ("owner", "public", "character"):
            vis = "character"
        cfg["default_visibility"] = vis
        try:
            cfg["ttl_turns"] = max(1, int(cfg.get("ttl_turns", 30)))
        except (TypeError, ValueError):
            cfg["ttl_turns"] = 30

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def _reset_cache() -> None:
    """测试用：清空缓存。"""
    with _cache_lock:
        _cache.clear()
