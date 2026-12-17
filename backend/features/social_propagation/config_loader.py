"""social_propagation 配置加载（paths.CONFIG_DIR，介绍/推荐句式外置）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict

import paths

_CONFIG_PATH = os.path.join(paths.CONFIG_DIR, "social_propagation.json")
_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "intro_patterns": [
        "我把{name}介绍给你",
        "让我介绍{name}",
        "让你认识一下{name}",
        "我让{name}联系你",
        "推荐你找{name}",
        "以后有事找{name}",
    ],
    "relation_keywords": [
        "朋友", "室友", "同学", "同事",
        "哥哥", "姐姐", "弟弟", "妹妹",
        "家人", "亲戚", "邻居",
    ],
    "name_min_length": 2,
    "name_max_length": 10,
    "forbidden_pronouns": [
        "我们", "你们", "他们", "她们",
        "认识", "介绍", "推荐",
        "你好", "好的", "是的", "是吗",
    ],
}

_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def load_social_propagation_config(force_reload: bool = False) -> Dict[str, Any]:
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

        # 类型校验
        if not isinstance(cfg.get("intro_patterns"), list):
            cfg["intro_patterns"] = list(_DEFAULT_CONFIG["intro_patterns"])
        else:
            cfg["intro_patterns"] = [str(p).strip() for p in cfg["intro_patterns"] if str(p).strip()] or list(_DEFAULT_CONFIG["intro_patterns"])

        if not isinstance(cfg.get("relation_keywords"), list):
            cfg["relation_keywords"] = list(_DEFAULT_CONFIG["relation_keywords"])
        else:
            cfg["relation_keywords"] = [str(k).strip() for k in cfg["relation_keywords"] if str(k).strip()]

        try:
            cfg["name_min_length"] = max(1, min(5, int(cfg.get("name_min_length", 2))))
        except (TypeError, ValueError):
            cfg["name_min_length"] = 2
        try:
            cfg["name_max_length"] = max(3, min(20, int(cfg.get("name_max_length", 10))))
        except (TypeError, ValueError):
            cfg["name_max_length"] = 10

        fp = cfg.get("forbidden_pronouns")
        if isinstance(fp, list):
            cfg["forbidden_pronouns"] = [str(p).strip() for p in fp if str(p).strip()]
        else:
            cfg["forbidden_pronouns"] = list(_DEFAULT_CONFIG["forbidden_pronouns"])

        _cache.clear()
        _cache.update(cfg)
        return dict(cfg)


def _reset_cache() -> None:
    with _cache_lock:
        _cache.clear()
