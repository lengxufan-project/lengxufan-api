"""事件与状态模块服务。

写入只走 append_event；AI 事件在 EventRecord 构造时即被锁定。
读取可过滤 thread / initiator_kind，场景时间推进器独立可测。
"""
from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from typing import Any, Dict, List, Mapping, Optional, Union

from .models import EventRecord, InitiatorKind, SceneState, utcnow_iso
from .repository import JsonlEventRepository

KindLike = Union[InitiatorKind, str]

_logger = logging.getLogger(__name__)

# ---- action_type 白名单（文件缺失时回退空集合，不阻断写入）----
_ACTION_TYPES_CACHE: Optional[set] = None


def _load_action_types_whitelist() -> set:
    """加载 action_type 白名单；文件缺失/损坏时返回空集合（→ 所有类型都打 warning）。"""
    global _ACTION_TYPES_CACHE
    if _ACTION_TYPES_CACHE is not None:
        return _ACTION_TYPES_CACHE
    try:
        from paths import CONFIG_DIR  # type: ignore
    except Exception:
        CONFIG_DIR = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config",
        )
    resolved = os.path.join(CONFIG_DIR, "event_action_types.json")
    try:
        with open(resolved, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        _logger.info("[EventService] event_action_types.json 缺失或损坏，action_type 白名单禁用")
        _ACTION_TYPES_CACHE = set()
        return _ACTION_TYPES_CACHE
    known = data.get("known_action_types", []) if isinstance(data, dict) else []
    if not isinstance(known, list):
        known = []
    _ACTION_TYPES_CACHE = {str(item) for item in known if str(item).strip()}
    return _ACTION_TYPES_CACHE


class EventService:
    def __init__(self, repository: JsonlEventRepository):
        self._repository = repository
        self._lock = threading.RLock()

    # ---- 时间与场景 ----

    def advance_time(self, minutes: int = 1, location: Optional[str] = None) -> SceneState:
        with self._lock:
            scene = self._repository.load_scene()
            scene.advance(minutes)
            if location:
                scene.location = str(location)
            self._repository.save_scene(scene)
            return scene

    def scene(self) -> SceneState:
        return self._repository.load_scene()

    def save_scene(self, scene: SceneState) -> None:
        """持久化 SceneState（供 world_clock 等模块修改 world_started/world_sleeping 等字段后保存）。"""
        self._repository.save_scene(scene)

    def scene_snapshot(self) -> Dict[str, Any]:
        return self.scene().to_dict()

    def move_scene(
        self,
        location: str,
        *,
        present_entities: Optional[List[Any]] = None,
        info_channels: Optional[List[str]] = None,
    ) -> SceneState:
        """迁移/同步场景状态：更新地点，可附带在场者与信息渠道。

        只改场景状态，不推进叙事时间；传 None 表示保留旧值。
        """
        if not str(location or "").strip():
            raise ValueError("location 不能为空")
        with self._lock:
            scene = self._repository.load_scene()
            scene.location = str(location).strip()
            if present_entities is not None:
                scene.present_entities = list(present_entities)
            if info_channels is not None:
                scene.info_channels = [str(item) for item in info_channels]
            self._repository.save_scene(scene)
            return scene

    def update_mainline(
        self,
        *,
        thread_id: Optional[str] = None,
        goal: Optional[str] = None,
        status: Optional[str] = None,
        turns: Optional[int] = None,
    ) -> SceneState:
        """写入主线状态；None 表示保留原值。不推进叙事时间。"""
        with self._lock:
            scene = self._repository.load_scene()
            if thread_id is not None:
                scene.mainline_thread = str(thread_id)
            if goal is not None:
                scene.mainline_goal = str(goal)
            if status is not None:
                scene.mainline_status = str(status)
            if turns is not None:
                scene.mainline_turns = int(turns)
            self._repository.save_scene(scene)
            return scene

    # ---- 追加事件 ----

    def append_event(
        self,
        *,
        initiator: str,
        initiator_kind: KindLike,
        action: str,
        action_type: str = "speak",
        thread_id: str = "main",
        scene_id: Optional[str] = None,
        causal_parent: Optional[str] = None,
        payload: Optional[Mapping[str, Any]] = None,
    ) -> EventRecord:
        kind = self._kind_value(initiator_kind)
        action_type_str = str(action_type or "speak")
        # action_type 白名单警告（不阻断写入）
        whitelist = _load_action_types_whitelist()
        if whitelist and action_type_str not in whitelist:
            _logger.warning(
                "[EventService] 未知 action_type=%s event_thread=%s initiator=%s",
                action_type_str, thread_id, initiator,
            )
        with self._lock:
            scene = self._repository.load_scene()
            record = EventRecord(
                event_id=f"evt_{uuid.uuid4().hex[:16]}",
                thread_id=str(thread_id or "main"),
                sequence=self._repository.count() + 1,
                event_time=scene.narrative_time,
                record_time=utcnow_iso(),
                initiator=str(initiator),
                initiator_kind=kind,
                action=str(action),
                action_type=str(action_type or "speak"),
                scene_id=str(scene_id or scene.scene_id),
                causal_parent=causal_parent,
                payload=payload or {},
            )
            stored = self._repository.append(record)
            scene.event_count = stored.sequence
            scene.last_event_id = stored.event_id
            self._repository.save_scene(scene)
            return stored

    def append_user_message(
        self,
        *,
        initiator: str,
        action: str,
        thread_id: str = "main",
        causal_parent: Optional[str] = None,
        payload: Optional[Mapping[str, Any]] = None,
    ) -> EventRecord:
        return self.append_event(
            initiator=initiator,
            initiator_kind=InitiatorKind.USER,
            action=action,
            action_type="say",
            thread_id=thread_id,
            causal_parent=causal_parent,
            payload=payload,
        )

    def append_ai_reply(
        self,
        *,
        initiator: str,
        action: str,
        thread_id: str = "main",
        causal_parent: Optional[str] = None,
        payload: Optional[Mapping[str, Any]] = None,
    ) -> EventRecord:
        return self.append_event(
            initiator=initiator,
            initiator_kind=InitiatorKind.AI,
            action=action,
            action_type="reply",
            thread_id=thread_id,
            causal_parent=causal_parent,
            payload=payload,
        )

    # ---- 读取/校验 ----

    def get(self, event_id: str) -> EventRecord:
        return self._repository.get(event_id)

    def list_events(
        self,
        *,
        thread_id: Optional[str] = None,
        initiator_kind: Optional[KindLike] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        kind = self._kind_value(initiator_kind) if initiator_kind else None
        records = self._repository.all()
        if thread_id is not None:
            records = [record for record in records if record.thread_id == thread_id]
        if kind is not None:
            records = [record for record in records if record.initiator_kind == kind]
        if limit > 0:
            records = records[-limit:]
        return [record.to_dict() for record in records]

    def mainline(self, limit: int = 20) -> List[Dict[str, Any]]:
        thread_id = self.scene().mainline_thread
        return self.list_events(thread_id=thread_id, limit=limit)

    def verify_integrity(self) -> bool:
        return self._repository.verify_integrity()

    def amend_event(self, event_id: str, *, actor: str, action: Optional[str] = None) -> None:
        """唯一“修改”入口：AI 事件硬拒绝，其它事件也拒绝原地改写。

        这是归属锁的代码级落点；正确做法是调用 append_event 追加补偿事件。
        """
        record = self._repository.get(event_id)
        record.assert_writable(actor)

    def append_correction(
        self,
        *,
        original_event_id: str,
        initiator: str,
        action: str,
        thread_id: str = "main",
    ) -> EventRecord:
        """以追加新事件的方式修正旧事件，不改动原记录。"""
        original = self._repository.get(original_event_id)
        return self.append_event(
            initiator=initiator,
            initiator_kind=InitiatorKind.SYSTEM,
            action=action,
            action_type="correction",
            thread_id=thread_id,
            causal_parent=original.event_id,
            payload={"corrects_event_id": original.event_id},
        )

    # ---- 辅助 ----

    @staticmethod
    def _kind_value(kind: KindLike) -> str:
        if isinstance(kind, InitiatorKind):
            return kind.value
        value = str(kind or "").strip().lower()
        if value not in {item.value for item in InitiatorKind}:
            raise ValueError(f"不支持的 initiator_kind: {kind}")
        return value
