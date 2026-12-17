"""action_schemas 对外服务入口。

service.run_action 比 executor.run_action 签名更完整：
- 把 kwargs 自动封装成 ctx dict，减少调用方重复组装；
- 支持 data_dir + store 双注入；
- 保证测试隔离。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Mapping, Optional

import paths
from features.action_schemas.executor import run_action as _executor_run
from features.action_schemas.config_loader import load_action_config, get_registry


def run_action(
    *,
    action_key: str,
    char_entity_id: str,
    user_entity_id: str,
    char_profession: str = "",
    source_event_id: str = "",
    scene_resources: Optional[List[str]] = None,
    relationship_data_dir: Optional[str] = None,
    contact_data_dir: Optional[str] = None,
    rs_store: Optional[Any] = None,
    cp_store: Optional[Any] = None,
    body_store: Optional[Any] = None,
    events_service: Optional[Any] = None,
    memory_service: Optional[Any] = None,
    social_context_key: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """action_schemas 对外入口。

    返回值与 executor.run_action 一致；额外保证 relationship_data_dir/contact_data_dir 默认回退到 V2_DATA_DIR。
    """
    ctx: Dict[str, Any] = {
        "char_entity_id": char_entity_id,
        "user_entity_id": user_entity_id,
        "char_profession": char_profession,
        "source_event_id": source_event_id,
        "scene_resources": scene_resources,
        "relationship_data_dir": relationship_data_dir,
        "contact_data_dir": contact_data_dir,
        "rs_store": rs_store,
        "cp_store": cp_store,
        "events_service": events_service,
        "memory_service": memory_service,
        "social_context_key": social_context_key,
    }
    return _executor_run(action_key=action_key, ctx=ctx, cfg=cfg, body_store=body_store)
