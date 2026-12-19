"""QYC 初始关系 / 镜像反派参考库的配置加载（只读，不写运行时数据）。"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_logger = logging.getLogger(__name__)

_INITIAL_RELATIONS_CACHE: Optional[Dict[str, Any]] = None
_MIRROR_RELATIONS_CACHE: Optional[Dict[str, Any]] = None


def _initial_relations_path() -> str:
    return os.path.join(CONFIG_DIR, "qyc_initial_relations.json")


def _mirror_relations_path() -> str:
    return os.path.join(CONFIG_DIR, "qyc_mirror_relations.json")


def _load_json_dict(resolved: str) -> Dict[str, Any]:
    try:
        with open(resolved, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        _logger.warning("[qyc_seed] 配置文件缺失：%s", resolved)
        return {}
    except (OSError, json.JSONDecodeError) as exc:
        _logger.warning("[qyc_seed] 配置文件损坏：%s (%s)", resolved, exc)
        return {}
    return data if isinstance(data, dict) else {}


def load_qyc_initial_relations(config_path: Optional[str] = None) -> Dict[str, Any]:
    """加载曲像艺偶初始关系配置（team_members / soft_pairs / onboarding_user）。"""
    global _INITIAL_RELATIONS_CACHE
    if config_path is None and _INITIAL_RELATIONS_CACHE is not None:
        return _INITIAL_RELATIONS_CACHE
    data = _load_json_dict(config_path or _initial_relations_path())
    if config_path is None:
        _INITIAL_RELATIONS_CACHE = data
    return data


def load_qyc_mirror_relations(config_path: Optional[str] = None) -> Dict[str, Any]:
    """加载镜像反派参考库（M-001~M-008）。仅供调用方显式读取，seed 不激活。"""
    global _MIRROR_RELATIONS_CACHE
    if config_path is None and _MIRROR_RELATIONS_CACHE is not None:
        return _MIRROR_RELATIONS_CACHE
    data = _load_json_dict(config_path or _mirror_relations_path())
    if config_path is None:
        _MIRROR_RELATIONS_CACHE = data
    return data


def reset_cache() -> None:
    global _INITIAL_RELATIONS_CACHE, _MIRROR_RELATIONS_CACHE
    _INITIAL_RELATIONS_CACHE = None
    _MIRROR_RELATIONS_CACHE = None
