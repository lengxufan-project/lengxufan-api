"""种子实体 JSON loader。

从 paths.CONFIG_DIR/seed_entities.json 读取，返回 dict 列表。
文件缺失/损坏时返回空列表并记录 warning，不抛异常阻断启动。
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

from paths import CONFIG_DIR

_logger = logging.getLogger(__name__)


def _resolve_path() -> str:
    return os.path.join(CONFIG_DIR, "seed_entities.json")


def load_seed_entities(
    config_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """加载种子实体 dict 列表。

    返回的是 dict 形式（非 EntityRecord），由 orchestrator / entities 域
    负责转成 EntityRecord.from_dict。
    """
    resolved = config_path or _resolve_path()
    try:
        with open(resolved, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        _logger.warning("[seed_entities] 配置文件缺失：%s，返回空列表", resolved)
        return []
    except (OSError, json.JSONDecodeError) as exc:
        _logger.warning("[seed_entities] 配置文件损坏：%s (%s)，返回空列表", resolved, exc)
        return []

    if not isinstance(data, list):
        _logger.warning("[seed_entities] 顶层不是 list：%s，返回空列表", resolved)
        return []

    result: List[Dict[str, Any]] = []
    for idx, item in enumerate(data):
        if isinstance(item, dict):
            result.append(item)
        else:
            _logger.warning("[seed_entities] 第 %d 项不是 dict，跳过", idx)
    return result
