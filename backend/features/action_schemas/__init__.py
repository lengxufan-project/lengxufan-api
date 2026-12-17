"""action_schemas：通用行为容器 Action Schema Container。

职责：
1) 从 action_schemas.json 加载 schemas；
2) ActionSchema dataclass + registry；
3) executor.run_action：按 preconditions 检查 → 应用 effects；
4) service.run_action 对外入口（带 store 注入，保证测试隔离）。

不读 secrets；不直接改 entities.json/relations.jsonl；effects 仅通过下游 feature 的公共 API 推进。
"""
from features.action_schemas.schemas import ActionSchema, SchemaRegistry
from features.action_schemas.executor import run_action
from features.action_schemas.service import run_action as run_action_service

__all__ = [
    "ActionSchema",
    "SchemaRegistry",
    "run_action",
    "run_action_service",
]
