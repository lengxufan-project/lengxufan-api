"""meta_cognition 配置加载。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Mapping, Optional

import paths


CONFIG_FILENAME = "meta_cognition.json"


def load_meta_config(cfg_path: Optional[str] = None) -> Dict[str, Any]:
    p = cfg_path or os.path.join(paths.CONFIG_DIR, CONFIG_FILENAME)
    if not os.path.isfile(p):
        return _DEFAULT()
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return _DEFAULT()
    if not isinstance(data, dict):
        return _DEFAULT()
    # 边界裁剪
    data.setdefault("enabled", True)
    data["trace_limit"] = max(1, min(50, int(data.get("trace_limit") or 8)))
    data["goal_stack_max"] = max(1, min(20, int(data.get("goal_stack_max") or 5)))
    return data


def get_char_identity(char_id: str, cfg: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """返回该实体的 narrative_identity（不读 secrets，只基于公开属性 + 配置模板）。"""
    cfg = cfg or load_meta_config()
    templates = cfg.get("narrative_identity_templates") or {}
    key = str(char_id or "").split(":")[-1]  # 取 id 后缀，如 "lengxufan"
    tpl = templates.get(key) or templates.get("_default") or {
        "values_keywords": ["正直", "冷静"],
        "speech_self_description": "你有自己的做事方式。",
        "render_template": "你{speech_self_description}你看重：{values_keywords_joined}。",
    }
    # 尝试从 entities 公开属性取 speech_style（不读 secrets）
    speech_extra = ""
    try:
        from entities import EntityService, JsonEntityRepository  # type: ignore
        # 这里只取公开属性，EntityService 内部有隔离
    except Exception:
        pass
    values = list(tpl.get("values_keywords") or [])
    return {
        "char_id": char_id,
        "values_keywords": values,
        "speech_self_description": str(tpl.get("speech_self_description") or ""),
        "render_template": str(tpl.get("render_template") or ""),
    }


def _DEFAULT() -> Dict[str, Any]:
    return {
        "enabled": False,
        "trace_limit": 8,
        "drift_check": {"enabled": True, "negation_keywords": [], "conflict_keywords_map": {}},
        "goal_stack_max": 5,
        "narrative_identity_templates": {},
        "emotion_labels": {},
        "trace_render_template": "你上一轮的行动与意图",
        "drift_render_template": "",
        "goal_render_prefix": "",
        "goal_render_item": "",
        "identity_render_prefix": "",
    }
