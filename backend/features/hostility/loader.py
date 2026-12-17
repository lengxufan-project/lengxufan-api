"""Hostility 词表加载器。

默认从 backend/config/hostility_words.json 读取，路径统一走 paths.CONFIG_DIR。
文件缺失或损坏时返回内置默认（与原来硬编码在 orchestrator.py 顶部的常量完全一致），
保证服务在配置文件被误删时仍可运行。进程内缓存。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

_DEFAULT: Dict[str, Any] = {
    "version": 1,
    "hostile_words": [
        "杀", "砍", "捅", "揍", "打死", "弄死", "威胁", "攻击", "毁", "滚",
        "闭嘴", "废物", "炸",
    ],
    "calm_words": [
        "谢谢", "抱歉", "对不起", "合作", "相信", "帮", "和平", "冷静",
        "解释", "朋友", "喜欢",
    ],
    "coercive_patterns": ["否则", "必须", "立刻", "马上", "交出", "不然"],
    "danger_words": ["战场", "废墟", "地下", "牢", "血", "危险", "险", "夜"],
    "turn_down_cap": 12,
    "scores": {
        "hostile_hit": 4,
        "coercive_hit": 3,
        "calm_hit": -3,
        "danger_hit": 2,
    },
}

_cache: Optional[Dict[str, Any]] = None


def _resolve_path() -> str:
    """从项目根 paths.py 统一取 CONFIG_DIR，避免业务代码硬编码相对路径。"""
    import sys as _sys
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if root not in _sys.path:
        _sys.path.insert(0, root)
    try:
        from paths import CONFIG_DIR  # type: ignore
        return os.path.join(CONFIG_DIR, "hostility_words.json")
    except ImportError:
        # 兜底：从当前文件向上翻
        here = os.path.dirname(os.path.abspath(__file__))
        features_dir = os.path.dirname(here)
        backend_dir = os.path.dirname(features_dir)
        return os.path.join(backend_dir, "config", "hostility_words.json")


def load_hostility(
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """返回 hostility 配置 dict，字段与 _DEFAULT 对齐。"""
    global _cache
    if _cache is not None and not force_reload:
        return _cache

    path = _resolve_path()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        data = json.loads(json.dumps(_DEFAULT))

    if not isinstance(data, dict):
        data = json.loads(json.dumps(_DEFAULT))

    _cache = data
    return data


def reset_cache() -> None:
    global _cache
    _cache = None


def get_constants() -> Dict[str, Any]:
    """面向 orchestrator 的便捷接口：直接返回各字段 tuple/list，可赋给模块级常量。"""
    cfg = load_hostility()
    return {
        "HOSTILITY_HOSTILE_WORDS": tuple(cfg.get("hostile_words", _DEFAULT["hostile_words"])),
        "HOSTILITY_CALM_WORDS": tuple(cfg.get("calm_words", _DEFAULT["calm_words"])),
        "HOSTILITY_COERCIVE_PATTERNS": tuple(cfg.get("coercive_patterns", _DEFAULT["coercive_patterns"])),
        "HOSTILITY_DANGER_WORDS": tuple(cfg.get("danger_words", _DEFAULT["danger_words"])),
        "HOSTILITY_TURN_DOWN_CAP": int(cfg.get("turn_down_cap", _DEFAULT["turn_down_cap"])),
        "HOSTILITY_SCORES": dict(cfg.get("scores", _DEFAULT["scores"])),
    }
