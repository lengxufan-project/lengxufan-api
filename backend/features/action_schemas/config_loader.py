"""action_schemas 配置加载 + registry。"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional

import paths


CONFIG_FILENAME = "action_schemas.json"


def load_action_config(cfg_path: Optional[str] = None) -> Dict[str, Any]:
    """加载 action_schemas.json。缺文件安全回退为 enabled=False + 空 schemas。"""
    p = cfg_path or os.path.join(paths.CONFIG_DIR, CONFIG_FILENAME)
    if not os.path.isfile(p):
        return {"enabled": False, "schemas": []}
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return {"enabled": False, "schemas": []}

    # 边界裁剪
    if not isinstance(data, dict):
        return {"enabled": False, "schemas": []}
    schemas = data.get("schemas") or []
    if not isinstance(schemas, list):
        schemas = []
    return {
        "enabled": bool(data.get("enabled", True)),
        "schemas": [s for s in schemas if isinstance(s, dict)],
    }


@dataclass
class ActionSchema:
    """单个行为 schema 的类型化视图（与 JSON 字段一一对应）。"""
    action_key: str
    category: str = ""
    label: str = ""
    duration_minutes: int = 1
    required_participants: List[str] = field(default_factory=list)
    required_resources: List[str] = field(default_factory=list)
    location_hints: List[str] = field(default_factory=list)
    preconditions: Dict[str, Any] = field(default_factory=dict)
    effects: Dict[str, Any] = field(default_factory=dict)
    render_allowed_template: str = ""
    render_refused_template: str = ""
    render_missing_resource_template: str = ""

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "ActionSchema":
        try:
            dur = int(d.get("duration_minutes", 1) or 1)
        except (TypeError, ValueError):
            dur = 1
        dur = max(0, dur)
        return cls(
            action_key=str(d.get("action_key") or ""),
            category=str(d.get("category") or ""),
            label=str(d.get("label") or ""),
            duration_minutes=dur,
            required_participants=list(d.get("required_participants") or []),
            required_resources=list(d.get("required_resources") or []),
            location_hints=list(d.get("location_hints") or []),
            preconditions=dict(d.get("preconditions") or {}),
            effects=dict(d.get("effects") or {}),
            render_allowed_template=str(d.get("render_allowed_template") or ""),
            render_refused_template=str(d.get("render_refused_template") or ""),
            render_missing_resource_template=str(d.get("render_missing_resource_template") or ""),
        )


class SchemaRegistry:
    """action_key → ActionSchema 的注册中心。"""

    def __init__(self, schemas: Optional[List[ActionSchema]] = None) -> None:
        self._schemas: Dict[str, ActionSchema] = {}
        for s in schemas or []:
            self.register(s)

    @classmethod
    def from_config(cls, cfg: Optional[Mapping[str, Any]] = None) -> "SchemaRegistry":
        cfg = cfg or load_action_config()
        out: List[ActionSchema] = []
        for raw in cfg.get("schemas") or []:
            try:
                out.append(ActionSchema.from_dict(raw))
            except Exception:
                continue
        return cls(out)

    def register(self, schema: ActionSchema) -> None:
        if schema and schema.action_key:
            self._schemas[schema.action_key] = schema

    def get(self, action_key: str) -> Optional[ActionSchema]:
        return self._schemas.get(str(action_key or ""))

    def has(self, action_key: str) -> bool:
        return str(action_key or "") in self._schemas

    def all(self) -> List[ActionSchema]:
        return list(self._schemas.values())


_REGISTRY: Optional[SchemaRegistry] = None


def get_registry(cfg: Optional[Mapping[str, Any]] = None, *, refresh: bool = False) -> SchemaRegistry:
    """全局 registry（带缓存）。refresh=True 强制重建。"""
    global _REGISTRY
    if _REGISTRY is None or refresh:
        _REGISTRY = SchemaRegistry.from_config(cfg)
    return _REGISTRY
