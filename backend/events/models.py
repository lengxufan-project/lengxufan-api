"""事件与状态模块的数据结构。

事件是不可变的。AI 发起的事件在构造时就被打上 ai_locked 归属锁，
不存在“先创建、后解锁”的路径。
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional

GENESIS_HASH = "GENESIS"


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class InitiatorKind(str, Enum):
    USER = "user"
    AI = "ai"
    SYSTEM = "system"
    WORLD = "world"


@dataclass(frozen=True)
class EventRecord:
    """一条追加式事件。

    event_time  = 叙事时间（由场景时间推进器产生）
    record_time = 真实落库时间
    initiator   = 发起者名称/ID
    action      = 行为文本
    """

    event_id: str
    thread_id: str
    sequence: int
    event_time: str
    record_time: str
    initiator: str
    initiator_kind: str
    action: str
    action_type: str = "speak"
    scene_id: str = "default"
    causal_parent: Optional[str] = None
    payload: Mapping[str, Any] = field(default_factory=dict)
    ownership: str = "append_only"
    sealed: bool = False
    prev_hash: str = GENESIS_HASH
    record_hash: str = ""

    def __post_init__(self):
        if not str(self.event_id or "").strip():
            raise ValueError("event_id 不能为空")
        if not str(self.event_time or "").strip():
            raise ValueError("event_time 不能为空")
        if not str(self.record_time or "").strip():
            raise ValueError("record_time 不能为空")
        if not str(self.initiator or "").strip():
            raise ValueError("initiator 不能为空")
        if not str(self.action or "").strip():
            raise ValueError("action 不能为空")

        kind = self.initiator_kind.value if isinstance(self.initiator_kind, InitiatorKind) else str(self.initiator_kind)
        kind = kind.strip().lower()
        if kind not in {item.value for item in InitiatorKind}:
            raise ValueError(f"不支持的 initiator_kind: {self.initiator_kind}")

        object.__setattr__(self, "initiator_kind", kind)
        object.__setattr__(self, "payload", MappingProxyType(copy.deepcopy(dict(self.payload or {}))))

        # 归属锁定：AI 发起的事件没有可变状态。
        is_ai = kind == InitiatorKind.AI.value
        object.__setattr__(self, "sealed", is_ai)
        object.__setattr__(self, "ownership", "ai_locked" if is_ai else "append_only")

    @property
    def is_ai_initiated(self) -> bool:
        return self.initiator_kind == InitiatorKind.AI.value

    def assert_writable(self, actor: str) -> None:
        """代码级归属校验。任何模块尝试改写事件都要经过这里。"""
        from .errors import AppendOnlyViolation, OwnershipLockViolation

        if self.is_ai_initiated:
            raise OwnershipLockViolation(self.event_id, actor)
        raise AppendOnlyViolation(
            f"事件 {self.event_id} 为追加式记录，不允许原地修改；请追加补偿事件"
        )

    def compute_hash(self) -> str:
        body = self.to_dict()
        body.pop("record_hash", None)
        raw = json.dumps(
            body, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "thread_id": self.thread_id,
            "sequence": self.sequence,
            "event_time": self.event_time,
            "record_time": self.record_time,
            "initiator": self.initiator,
            "initiator_kind": self.initiator_kind,
            "action": self.action,
            "action_type": self.action_type,
            "scene_id": self.scene_id,
            "causal_parent": self.causal_parent,
            "payload": copy.deepcopy(dict(self.payload)),
            "ownership": self.ownership,
            "sealed": self.sealed,
            "prev_hash": self.prev_hash,
            "record_hash": self.record_hash,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EventRecord":
        data = dict(data or {})
        return cls(
            event_id=str(data.get("event_id", "")),
            thread_id=str(data.get("thread_id", "main")),
            sequence=int(data.get("sequence", 0)),
            event_time=str(data.get("event_time", "")),
            record_time=str(data.get("record_time", "")),
            initiator=str(data.get("initiator", "")),
            initiator_kind=str(data.get("initiator_kind", "")),
            action=str(data.get("action", "")),
            action_type=str(data.get("action_type", "speak")),
            scene_id=str(data.get("scene_id", "default")),
            causal_parent=data.get("causal_parent"),
            payload=data.get("payload") or {},
            prev_hash=str(data.get("prev_hash", GENESIS_HASH)),
            record_hash=str(data.get("record_hash", "")),
        )


@dataclass
class SceneState:
    """场景状态 + 时间推进器。"""

    scene_id: str = "default"
    location: str = "307室"
    narrative_time: str = "2026-09-01T08:00:00"
    tick: int = 0
    event_count: int = 0
    last_event_id: Optional[str] = None
    mainline_thread: str = "main"
    # 主线目标/状态/轮数；旧 scene.json 缺字段时按默认值兼容。
    mainline_goal: str = ""
    mainline_status: str = "idle"
    mainline_turns: int = 0
    # 在场者与可获取信息渠道；旧 scene.json 缺字段时按空列表兼容。
    present_entities: List[Dict[str, Any]] = field(default_factory=list)
    info_channels: List[str] = field(default_factory=list)
    # world_clock 状态标记；旧 scene.json 缺字段时按 False 兼容。
    world_started: bool = False
    world_sleeping: bool = False

    def advance(self, minutes: int = 1) -> "SceneState":
        if minutes < 0:
            raise ValueError("时间只能向前推进")
        try:
            current = datetime.fromisoformat(self.narrative_time)
        except ValueError:
            current = datetime(2026, 9, 1, 8, 0, 0)
        current += timedelta(minutes=minutes)
        self.narrative_time = current.isoformat(timespec="seconds")
        self.tick += 1
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "location": self.location,
            "narrative_time": self.narrative_time,
            "tick": self.tick,
            "event_count": self.event_count,
            "last_event_id": self.last_event_id,
            "mainline_thread": self.mainline_thread,
            "mainline_goal": self.mainline_goal,
            "mainline_status": self.mainline_status,
            "mainline_turns": self.mainline_turns,
            "present_entities": copy.deepcopy(list(self.present_entities)),
            "info_channels": list(self.info_channels),
            "world_started": bool(self.world_started),
            "world_sleeping": bool(self.world_sleeping),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SceneState":
        data = dict(data or {})
        return cls(
            scene_id=str(data.get("scene_id", "default")),
            location=str(data.get("location", "307室")),
            narrative_time=str(data.get("narrative_time", "2026-09-01T08:00:00")),
            tick=int(data.get("tick", 0)),
            event_count=int(data.get("event_count", 0)),
            last_event_id=data.get("last_event_id"),
            mainline_thread=str(data.get("mainline_thread", "main")),
            mainline_goal=str(data.get("mainline_goal", "")),
            mainline_status=str(data.get("mainline_status", "idle")),
            mainline_turns=int(data.get("mainline_turns", 0)),
            present_entities=list(data.get("present_entities") or []),
            info_channels=[str(item) for item in (data.get("info_channels") or [])],
            world_started=bool(data.get("world_started", False)),
            world_sleeping=bool(data.get("world_sleeping", False)),
        )
