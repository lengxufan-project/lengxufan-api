"""认知容器、误解容器、秘密容器的数据结构。

认知是主观的：confidence 永远不是客观事实，且会随时间衰减。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class EvidenceAnchor:
    """认知证据锚：没有来源的认知不允许写入。"""

    anchor_id: str
    event_id: str
    quote: str
    speaker: str = ""
    origin: str = "user_message"
    recorded_at: str = field(default_factory=utcnow_iso)

    def __post_init__(self):
        if not str(self.event_id or "").strip():
            raise ValueError("证据锚必须包含 event_id")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "anchor_id": self.anchor_id,
            "event_id": self.event_id,
            "quote": self.quote,
            "speaker": self.speaker,
            "origin": self.origin,
            "recorded_at": self.recorded_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EvidenceAnchor":
        data = dict(data or {})
        return cls(
            anchor_id=str(data.get("anchor_id", "")),
            event_id=str(data.get("event_id", "")),
            quote=str(data.get("quote", "")),
            speaker=str(data.get("speaker", "")),
            origin=str(data.get("origin", "unknown")),
            recorded_at=str(data.get("recorded_at", utcnow_iso())),
        )


@dataclass
class Belief:
    """一条主观认知。confidence ∈ [0, 1]，允许多次证据更新和衰减。"""

    belief_id: str
    subject_id: str
    predicate: str
    value: str
    confidence: float
    evidence: List[EvidenceAnchor] = field(default_factory=list)
    status: str = "active"
    is_misconception: bool = False
    superseded_by: Optional[str] = None
    half_life_hours: float = 24.0
    created_at: str = field(default_factory=utcnow_iso)
    updated_at: str = field(default_factory=utcnow_iso)
    last_decayed_at: str = field(default_factory=utcnow_iso)

    def __post_init__(self):
        from .errors import CognitionAnchorError

        if not str(self.subject_id or "").strip():
            raise ValueError("subject_id 不能为空")
        if not str(self.predicate or "").strip():
            raise ValueError("predicate 不能为空")
        if not self.evidence:
            raise CognitionAnchorError("认知缺少来源锚点")
        self.confidence = max(0.0, min(0.95, float(self.confidence)))
        self.half_life_hours = max(0.1, float(self.half_life_hours))

    def to_dict(self, include_evidence: bool = True) -> Dict[str, Any]:
        data = {
            "belief_id": self.belief_id,
            "subject_id": self.subject_id,
            "predicate": self.predicate,
            "value": self.value,
            "confidence": round(float(self.confidence), 4),
            "status": self.status,
            "is_misconception": bool(self.is_misconception),
            "superseded_by": self.superseded_by,
            "half_life_hours": self.half_life_hours,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_decayed_at": self.last_decayed_at,
        }
        if include_evidence:
            data["evidence"] = [item.to_dict() for item in self.evidence]
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Belief":
        data = dict(data or {})
        return cls(
            belief_id=str(data.get("belief_id", "")),
            subject_id=str(data.get("subject_id", "")),
            predicate=str(data.get("predicate", "")),
            value=str(data.get("value", "")),
            confidence=float(data.get("confidence", 0.0)),
            evidence=[
                EvidenceAnchor.from_dict(item) for item in data.get("evidence", [])
            ],
            status=str(data.get("status", "active")),
            is_misconception=bool(data.get("is_misconception", False)),
            superseded_by=data.get("superseded_by"),
            half_life_hours=float(data.get("half_life_hours", 24.0)),
            created_at=str(data.get("created_at", utcnow_iso())),
            updated_at=str(data.get("updated_at", utcnow_iso())),
            last_decayed_at=str(data.get("last_decayed_at", utcnow_iso())),
        )


@dataclass
class PrivateNote:
    """秘密容器：NPC 内部知道、但不进入公开回复上下文的私有认知。"""

    note_id: str
    subject_id: str
    content: str
    anchor: EvidenceAnchor
    revealed: bool = False
    created_at: str = field(default_factory=utcnow_iso)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "note_id": self.note_id,
            "subject_id": self.subject_id,
            "content": self.content,
            "anchor": self.anchor.to_dict(),
            "revealed": bool(self.revealed),
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PrivateNote":
        data = dict(data or {})
        return cls(
            note_id=str(data.get("note_id", "")),
            subject_id=str(data.get("subject_id", "self")),
            content=str(data.get("content", "")),
            anchor=EvidenceAnchor.from_dict(data.get("anchor") or {}),
            revealed=bool(data.get("revealed", False)),
            created_at=str(data.get("created_at", utcnow_iso())),
        )
