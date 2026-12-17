"""单例工厂 —— 从 orchestrator.py 拆出。

_ ORCHESTRATOR_LOCK + build_orchestrator + get_orchestrator + reset_orchestrator
保持对外签名与原 orchestrator.py 完全一致。
"""
from __future__ import annotations

import os
import threading
from typing import Optional

from cognition import CognitionService, JsonCognitionRepository
from engine import RulesEngine
from entities import EntityService, JsonEntityRepository
from events import EventService, JsonlEventRepository
from memory import JsonMemoryRepository, MemoryService
from matrix import MatrixService
from relations import JsonlRelationRepository, RelationService
from services.entity_markdown import EntityMarkdownService
from services.text_import import TextImportService
from services.world_decompose import WorldDecomposeService

from .orchestrator import VirtualBeingOrchestrator
from .reply_fallback import ReplyEngine

_ORCHESTRATOR_LOCK = threading.Lock()
_ORCHESTRATOR: Optional[VirtualBeingOrchestrator] = None


def _default_v2_data_dir() -> str:
    """v2 数据默认根目录。

    历史坑：这里曾拼成 `<项目根>/data/runtime/virtual_being_v2`（8 实体、0 篇 MD），
    而迁移与 seed 实际写入 `<项目根>/backend/data/runtime/virtual_being_v2`
    （30 实体、31 关系、225 篇 MD）。统一到有数据的那一棵，避免前端读到空世界。
    """
    try:
        from paths import V2_DATA_DIR

        return V2_DATA_DIR
    except Exception:
        backend_dir = os.path.dirname(os.path.abspath(__file__))
        # runtime/ → backend/
        backend_dir = os.path.dirname(backend_dir)
        return os.path.join(backend_dir, "data", "runtime", "virtual_being_v2")


def build_orchestrator(
    data_dir: Optional[str] = None,
    *,
    reply_engine: Optional[ReplyEngine] = None,
) -> VirtualBeingOrchestrator:
    base = os.path.abspath(data_dir or os.environ.get("VB_V2_DATA_DIR") or _default_v2_data_dir())
    os.makedirs(base, exist_ok=True)
    entities = EntityService(JsonEntityRepository(os.path.join(base, "entities.json")))
    events = EventService(
        JsonlEventRepository(
            os.path.join(base, "events.jsonl"),
            os.path.join(base, "scene.json"),
        )
    )
    world_dir = os.environ.get("VB_WORLD_DIR") or os.path.join(base, "world")
    relations = RelationService(
        JsonlRelationRepository(os.path.join(base, "relations.jsonl")),
        entities,
    )
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(os.path.join(base, "cognition.json"))),
        events=events,
        memory=MemoryService(JsonMemoryRepository(os.path.join(base, "memories.json"))),
        reply_engine=reply_engine,
        rules_engine=RulesEngine(
            entities=entities,
            events=events,
            events_file=os.path.join(base, "rules_events.jsonl"),
        ),
        world_archive=EntityMarkdownService(
            entities=entities,
            world_dir=world_dir,
            db_path=os.path.join(base, "entities.json"),
            relations_service=relations,
            sync_ledger_path=os.path.join(base, "world_sync_ledger.json"),
        ),
        relations=relations,
        text_import=TextImportService(
            entities=entities,
            relations=relations,
            ledger_file=os.path.join(base, "import_ledger.jsonl"),
        ),
        matrix=MatrixService(
            entities=entities,
            relations=relations,
            stories_file=os.path.join(base, "matrix_stories.json"),
        ),
        decompose=WorldDecomposeService(),
        data_dir=base,
    )
    orchestrator.seed_defaults()
    return orchestrator


def get_orchestrator() -> VirtualBeingOrchestrator:
    global _ORCHESTRATOR
    if _ORCHESTRATOR is None:
        with _ORCHESTRATOR_LOCK:
            if _ORCHESTRATOR is None:
                _ORCHESTRATOR = build_orchestrator()
    return _ORCHESTRATOR


def reset_orchestrator() -> None:
    """测试用：丢弃进程内单例，下次 get_orchestrator 重新加载磁盘。"""
    global _ORCHESTRATOR
    with _ORCHESTRATOR_LOCK:
        _ORCHESTRATOR = None
