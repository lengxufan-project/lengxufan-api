"""dialogue_context 配置 loader。

默认 recent_turns=6；配置文件只放 limit 与开关，不含长文案。
文件缺失 / 损坏时回退内置默认，保证对话注入不中断。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

import paths

_DEFAULT: Dict[str, Any] = {
    "recent_turns": 6,
    "max_chars_per_turn": 200,
    "include_ai_reply": True,
    "include_user_message": True,
}


def load_config() -> Dict[str, Any]:
    cfg = dict(_DEFAULT)
    cfg_path = os.path.join(paths.CONFIG_DIR, "dialogue_context.json")
    if not os.path.isfile(cfg_path):
        return cfg
    try:
        with open(cfg_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            cfg.update(data)
    except (OSError, json.JSONDecodeError):
        pass
    try:
        cfg["recent_turns"] = max(1, int(cfg.get("recent_turns", 6)))
    except (TypeError, ValueError):
        cfg["recent_turns"] = 6
    try:
        cfg["max_chars_per_turn"] = max(10, int(cfg.get("max_chars_per_turn", 200)))
    except (TypeError, ValueError):
        cfg["max_chars_per_turn"] = 200
    cfg["include_ai_reply"] = bool(cfg.get("include_ai_reply", True))
    cfg["include_user_message"] = bool(cfg.get("include_user_message", True))
    return cfg
