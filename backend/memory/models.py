"""记忆流水模块的数据结构。

临时箱 = active；历史归纳盒 = archive。
任何记忆必须带 SourceAnchor，归档也不丢锚点，避免后续编造来源。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Mapping, Sequence, Tuple


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MemoryTier(str, Enum):
    ACTIVE = "active"
    ARCHIVE = "archive"


@dataclass(frozen=True)
class SourceAnchor:
    """来源锚：没有它就不允许产生记忆。"""

    event_id: str
    quote: str
    speaker: str = ""
    origin: str = "event"
    recorded_at: str = field(default_factory=utcnow_iso)

    def __post_init__(self):
        if not str(self.event_id or "").strip():
            raise ValueError("SourceAnchor.event_id 不能为空")
        if not str(self.quote or "").strip():
            raise ValueError("SourceAnchor.quote 不能为空")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "quote": self.quote,
            "speaker": self.speaker,
            "origin": self.origin,
            "recorded_at": self.recorded_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SourceAnchor":
        data = dict(data or {})
        return cls(
            event_id=str(data.get("event_id", "")),
            quote=str(data.get("quote", "")),
            speaker=str(data.get("speaker", "")),
            origin=str(data.get("origin", "unknown")),
            recorded_at=str(data.get("recorded_at", utcnow_iso())),
        )


@dataclass
class MemoryItem:
    memory_id: str
    content: str
    tier: str
    importance: float
    kind: str
    anchor: SourceAnchor
    created_at: str = field(default_factory=utcnow_iso)
    last_accessed: str = field(default_factory=utcnow_iso)
    access_count: int = 0
    tags: Tuple[str, ...] = field(default_factory=tuple)
    summary_of: Tuple[str, ...] = field(default_factory=tuple)
    # 情感调制字段：默认 0.5 保证旧数据可加载
    arousal: float = 0.5
    salience: float = 0.5

    def __post_init__(self):
        if not str(self.memory_id or "").strip():
            raise ValueError("memory_id 不能为空")
        if not str(self.content or "").strip():
            raise ValueError("记忆内容不能为空")
        if not isinstance(self.anchor, SourceAnchor):
            raise TypeError("记忆必须包含 SourceAnchor")
        if self.tier not in {item.value for item in MemoryTier}:
            raise ValueError(f"不支持的记忆层级: {self.tier}")
        self.importance = max(0.0, min(1.0, float(self.importance)))
        self.arousal = max(0.0, min(1.0, float(self.arousal)))
        self.salience = max(0.0, min(1.0, float(self.salience)))
        self.tags = tuple(str(tag) for tag in (self.tags or ()))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "memory_id": self.memory_id,
            "content": self.content,
            "tier": self.tier,
            "importance": round(float(self.importance), 4),
            "kind": self.kind,
            "anchor": self.anchor.to_dict(),
            "created_at": self.created_at,
            "last_accessed": self.last_accessed,
            "access_count": int(self.access_count),
            "tags": list(self.tags),
            "summary_of": list(self.summary_of),
            "arousal": round(float(self.arousal), 4),
            "salience": round(float(self.salience), 4),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "MemoryItem":
        data = dict(data or {})
        return cls(
            memory_id=str(data.get("memory_id", "")),
            content=str(data.get("content", "")),
            tier=str(data.get("tier", MemoryTier.ACTIVE.value)),
            importance=float(data.get("importance", 0.5)),
            kind=str(data.get("kind", "episodic")),
            anchor=SourceAnchor.from_dict(data.get("anchor") or {}),
            created_at=str(data.get("created_at", utcnow_iso())),
            last_accessed=str(data.get("last_accessed", utcnow_iso())),
            access_count=int(data.get("access_count", 0)),
            tags=tuple(data.get("tags", [])),
            summary_of=tuple(data.get("summary_of", [])),
            arousal=float(data.get("arousal", 0.5)),
            salience=float(data.get("salience", 0.5)),
        )
