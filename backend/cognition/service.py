"""认知与推演模块服务。

认知只接收 orchestrator 传入的公开观测事实，绝不会 import entities。
任何包含 secrets / identity_core 的观测数据都会被拒绝。
"""
from __future__ import annotations

import re
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .errors import CognitionAnchorError, CognitionIsolationViolation
from .models import Belief, EvidenceAnchor, PrivateNote, utcnow_iso
from .repository import JsonCognitionRepository

# 认知层禁止出现的字段（递归检查）。
FORBIDDEN_OBSERVATION_KEYS = frozenset({
    "secrets",
    "secret",
    "hidden_secrets",
    "identity_core",
    "real_name",
    "real_identity",
    "verified_facts",
})

_IDENTITY_PATTERNS = (
    re.compile(r"(?:我叫|我的名字(?:是|叫))\s*([\u4e00-\u9fa5A-Za-z0-9·]{1,10})"),
    re.compile(r"(?:^|[。！？!?，,；;\s])我(?:其实|真的|确实)?是\s*([\u4e00-\u9fa5A-Za-z0-9·]{2,10})"),
)

_IMPLAUSIBLE_NAMES = frozenset({
    "来找你的", "来玩", "新来的", "一个", "这里", "这样", "那样",
    "你的", "他的", "谁", "什么", "真的", "不知道", "想问", "想说",
})


class CognitionService:
    def __init__(self, repository: JsonCognitionRepository):
        self._repository = repository
        self._lock = threading.RLock()
        self._state = self._load_state()

    # ---- 观测与证据 ----

    def observe(
        self,
        *,
        subject_id: str,
        utterance: str,
        observable_facts: Mapping[str, Any],
        anchor: Mapping[str, Any] | EvidenceAnchor,
    ) -> Dict[str, Any]:
        """把一句用户输入转成主观认知。observable_facts 必须是公开视图。"""
        utterance = str(utterance or "").strip()
        subject_id = str(subject_id or "").strip()
        if not subject_id:
            raise ValueError("subject_id 不能为空")
        if not utterance:
            raise ValueError("utterance 不能为空")
        if not isinstance(observable_facts, Mapping):
            raise TypeError("observable_facts 必须是公开事实字典")
        self._assert_public_facts(observable_facts)
        anchor_obj = self._coerce_anchor(anchor)
        now = datetime.now(timezone.utc)

        with self._lock:
            self._decay_locked(now)
            claims = self._extract_claims(utterance, observable_facts)
            for predicate, value, confidence, half_life in claims:
                self._upsert_belief(
                    subject_id=subject_id,
                    predicate=predicate,
                    value=value,
                    anchor=anchor_obj,
                    confidence=confidence,
                    half_life_hours=half_life,
                    now=now,
                )
            self._rebalance(subject_id)
            self._save()
            return self._snapshot_locked(subject_id)

    def apply_evidence(
        self,
        *,
        subject_id: str,
        predicate: str,
        value: str,
        anchor: Mapping[str, Any] | EvidenceAnchor,
        confidence: float = 0.35,
        half_life_hours: float = 24.0,
    ) -> Dict[str, Any]:
        """显式写入一条证据，供 orchestrator 在需要时做结构化推理。"""
        anchor_obj = self._coerce_anchor(anchor)
        now = datetime.now(timezone.utc)
        with self._lock:
            self._upsert_belief(
                subject_id=subject_id,
                predicate=predicate,
                value=value,
                anchor=anchor_obj,
                confidence=confidence,
                half_life_hours=half_life_hours,
                now=now,
            )
            self._rebalance(subject_id)
            self._save()
            return self._snapshot_locked(subject_id)

    def decay(
        self,
        *,
        now: Optional[datetime] = None,
        subject_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """按半衰期衰减置信度；认知允许变淡，但不会凭空消失。"""
        now_dt = self._normalize_now(now)
        with self._lock:
            changed = self._decay_locked(now_dt, subject_id)
            if subject_id:
                self._rebalance(subject_id)
            else:
                for sid, predicate in {(b.subject_id, b.predicate) for b in self._state["beliefs"]}:
                    self._rebalance(sid, predicate)
            if changed:
                self._save()
            return self._snapshot_locked(subject_id)

    # ---- 秘密容器 ----

    def add_private_note(
        self,
        *,
        content: str,
        anchor: Mapping[str, Any] | EvidenceAnchor,
        subject_id: str = "self",
    ) -> Dict[str, Any]:
        content = str(content or "").strip()
        if not content:
            raise ValueError("私有认知内容不能为空")
        anchor_obj = self._coerce_anchor(anchor)
        note = PrivateNote(
            note_id=f"note_{uuid.uuid4().hex[:12]}",
            subject_id=subject_id,
            content=content,
            anchor=anchor_obj,
        )
        with self._lock:
            self._state["private_notes"].append(note)
            self._save()
        return note.to_dict()

    def private_note_count(self) -> int:
        with self._lock:
            return len(self._state["private_notes"])

    def reveal_private_note(self, note_id: str) -> Dict[str, Any]:
        """标记一条私有认知为已揭示；不删除，也不进入默认快照内容。"""
        with self._lock:
            for note in self._state["private_notes"]:
                if note.note_id == note_id:
                    note.revealed = True
                    self._save()
                    return note.to_dict()
        raise KeyError(f"私有认知不存在: {note_id}")

    # ---- 快照 ----

    def snapshot(self, subject_id: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            return self._snapshot_locked(subject_id)

    def list_misconceptions(self, subject_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.snapshot(subject_id)["misconceptions"]

    def _snapshot_locked(self, subject_id: Optional[str] = None) -> Dict[str, Any]:
        beliefs = [
            belief for belief in self._state["beliefs"]
            if subject_id is None or belief.subject_id == subject_id
        ]
        active = sorted(
            [belief for belief in beliefs if not belief.is_misconception],
            key=lambda item: (-item.confidence, item.updated_at),
        )
        misconceptions = sorted(
            [belief for belief in beliefs if belief.is_misconception],
            key=lambda item: (-item.confidence, item.updated_at),
        )
        note_count = sum(
            1 for note in self._state["private_notes"]
            if subject_id is None or note.subject_id == subject_id
        )
        return {
            "subject_id": subject_id,
            "active_beliefs": [item.to_dict() for item in active],
            "misconceptions": [item.to_dict() for item in misconceptions],
            "private_note_count": note_count,
            "generated_at": utcnow_iso(),
        }

    # ---- 内部实现 ----

    def _load_state(self) -> Dict[str, Any]:
        raw = self._repository.load()
        beliefs = [Belief.from_dict(item) for item in raw.get("beliefs", [])]
        notes = [PrivateNote.from_dict(item) for item in raw.get("private_notes", [])]
        return {"beliefs": beliefs, "private_notes": notes}

    def _save(self) -> None:
        self._repository.save({
            "version": 1,
            "beliefs": [belief.to_dict() for belief in self._state["beliefs"]],
            "private_notes": [note.to_dict() for note in self._state["private_notes"]],
        })

    def _extract_claims(
        self,
        utterance: str,
        observable_facts: Mapping[str, Any],
    ) -> List[Tuple[str, str, float, float]]:
        claims: List[Tuple[str, str, float, float]] = []
        public_name = str(observable_facts.get("name") or "").strip()
        claimed_name = self._extract_identity_claim(utterance)
        if claimed_name:
            confidence = 0.55 if claimed_name == public_name else 0.32
            claims.append(("identity_claim", claimed_name, confidence, 72.0))

        positive = any(word in utterance for word in ("喜欢你", "相信你", "谢谢你", "关心你", "保护你"))
        negative = any(word in utterance for word in ("讨厌你", "滚开", "骗子", "不信你", "怀疑你"))
        if positive and not negative:
            claims.append(("attitude", "亲近", 0.35, 8.0))
        elif negative and not positive:
            claims.append(("attitude", "疏远", 0.35, 8.0))
        return claims

    def _extract_identity_claim(self, utterance: str) -> Optional[str]:
        for pattern in _IDENTITY_PATTERNS:
            match = pattern.search(utterance)
            if not match:
                continue
            value = match.group(1).strip("，。！？,.; ")
            if not value or value in _IMPLAUSIBLE_NAMES:
                continue
            if len(value) > 8:
                continue
            return value
        return None

    def _upsert_belief(
        self,
        *,
        subject_id: str,
        predicate: str,
        value: str,
        anchor: EvidenceAnchor,
        confidence: float,
        half_life_hours: float,
        now: datetime,
    ) -> Belief:
        confidence = max(0.0, min(0.95, float(confidence)))
        for belief in self._state["beliefs"]:
            if (
                belief.subject_id == subject_id
                and belief.predicate == predicate
                and belief.value == value
            ):
                already_recorded = any(
                    evidence.event_id == anchor.event_id for evidence in belief.evidence
                )
                if not already_recorded:
                    belief.evidence.append(anchor)
                    # 新证据不是简单覆盖，而是降低原有不确定性。
                    belief.confidence = max(0.0, min(0.95, 1.0 - (1.0 - belief.confidence) * (1.0 - confidence)))
                belief.half_life_hours = max(0.1, float(half_life_hours))
                belief.updated_at = self._iso(now)
                belief.last_decayed_at = self._iso(now)
                return belief

        belief = Belief(
            belief_id=f"belief_{uuid.uuid4().hex[:12]}",
            subject_id=subject_id,
            predicate=predicate,
            value=value,
            confidence=confidence,
            evidence=[anchor],
            half_life_hours=half_life_hours,
            created_at=self._iso(now),
            updated_at=self._iso(now),
            last_decayed_at=self._iso(now),
        )
        self._state["beliefs"].append(belief)
        return belief

    def _rebalance(self, subject_id: str, predicate: Optional[str] = None) -> None:
        groups: Dict[str, List[Belief]] = {}
        for belief in self._state["beliefs"]:
            if belief.subject_id != subject_id:
                continue
            if predicate is not None and belief.predicate != predicate:
                continue
            groups.setdefault(belief.predicate, []).append(belief)

        for items in groups.values():
            ordered = sorted(items, key=lambda item: (item.confidence, item.updated_at), reverse=True)
            winner = ordered[0]
            for belief in items:
                belief.is_misconception = belief is not winner
                belief.status = "misconception" if belief.is_misconception else "active"
                belief.superseded_by = None if belief is winner else winner.belief_id

    def _decay_locked(self, now: datetime, subject_id: Optional[str] = None) -> int:
        changed = 0
        for belief in self._state["beliefs"]:
            if subject_id is not None and belief.subject_id != subject_id:
                continue
            try:
                last = datetime.fromisoformat(belief.last_decayed_at)
                last = self._ensure_tz(last)
            except ValueError:
                last = now
            hours = max(0.0, (now - last).total_seconds() / 3600.0)
            if hours <= 0:
                continue
            old = belief.confidence
            belief.confidence = max(0.0, old * (0.5 ** (hours / belief.half_life_hours)))
            belief.last_decayed_at = self._iso(now)
            if belief.confidence != old:
                changed += 1
        return changed

    def _assert_public_facts(self, value: Any, path: str = "") -> None:
        if isinstance(value, Mapping):
            bad = set()
            for key, child in value.items():
                key_name = str(key).strip().lower()
                if key_name in FORBIDDEN_OBSERVATION_KEYS:
                    bad.add(str(key))
                self._assert_public_facts(child, f"{path}.{key}" if path else str(key))
            if bad:
                raise CognitionIsolationViolation(bad)
        elif isinstance(value, (list, tuple)):
            for child in value:
                self._assert_public_facts(child, path)

    def _coerce_anchor(self, anchor: Mapping[str, Any] | EvidenceAnchor) -> EvidenceAnchor:
        if isinstance(anchor, EvidenceAnchor):
            return anchor
        if not isinstance(anchor, Mapping):
            raise CognitionAnchorError("anchor 必须是 EvidenceAnchor 或 dict")
        data = dict(anchor)
        event_id = str(data.get("event_id") or "").strip()
        if not event_id:
            raise CognitionAnchorError("认知更新缺少 event_id 来源锚点")
        return EvidenceAnchor(
            anchor_id=str(data.get("anchor_id") or f"anchor:{event_id}"),
            event_id=event_id,
            quote=str(data.get("quote", ""))[:120],
            speaker=str(data.get("speaker", "")),
            origin=str(data.get("origin", "unknown")),
        )

    @staticmethod
    def _iso(moment: datetime) -> str:
        return moment.isoformat(timespec="seconds")

    @staticmethod
    def _ensure_tz(moment: datetime) -> datetime:
        if moment.tzinfo is None:
            return moment.replace(tzinfo=timezone.utc)
        return moment

    def _normalize_now(self, now: Optional[datetime]) -> datetime:
        if now is None:
            return datetime.now(timezone.utc)
        return self._ensure_tz(now)
