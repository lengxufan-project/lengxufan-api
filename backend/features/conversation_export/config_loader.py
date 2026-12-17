"""conversation_export 配置 loader。

默认值只放开关与 limit，不含任何长文案或角色片段。
文件缺失 / 损坏时回退到内置默认，保证导出不中断。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_DEFAULT: Dict[str, Any] = {
    "include_memories": True,
    "include_cognition": True,
    "default_event_limit": 500,
}


def load_config() -> Dict[str, Any]:
    """返回合并后的配置；文件不存在或损坏时返回默认值副本。"""
    merged = dict(_DEFAULT)
    config_path = os.path.join(paths.CONFIG_DIR, "conversation_export.json")
    if not os.path.isfile(config_path):
        return merged
    try:
        with open(config_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            merged.update(data)
    except (OSError, json.JSONDecodeError):
        # 损坏配置一律回退默认，让 export 不被阻断
        pass
    # 类型安全兜底
    merged["include_memories"] = bool(merged.get("include_memories", True))
    merged["include_cognition"] = bool(merged.get("include_cognition", True))
    try:
        merged["default_event_limit"] = max(1, int(merged.get("default_event_limit", 500)))
    except (TypeError, ValueError):
        merged["default_event_limit"] = 500
    return merged
