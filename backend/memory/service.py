"""记忆流水模块服务。

- remember: 写入 active（临时箱），强制要求来源锚点；
- recall: 仅默认读取活跃记忆，返回锚点供中控审计；
- degrade: 低重要/久未访问的记忆降级到 archive（历史归纳盒），但不删除；
  有效重要性已接入 arousal + salience + access + importance 四因子加权，
  权重从 backend/config/memory_cognition.json 读取。
"""
from __future__ import annotations

import re
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from features.memory_cognition.arousal_policy import compute_effective_importance
from features.memory_cognition.config_loader import load_config

from .errors import MissingSourceAnchor
from .models import MemoryItem, MemoryTier, SourceAnchor, utcnow_iso
from .repository import JsonMemoryRepository


class MemoryService:
    def __init__(
        self,
        repository: JsonMemoryRepository,
        *,
        active_ttl_hours: float = 24.0,
        importance_threshold: float = 0.35,
    ):
        self._repository = repository
        self._lock = threading.RLock()
        self._items: List[MemoryItem] = repository.load_all()
        self.active_ttl_hours = float(active_ttl_hours)
        self.importance_threshold = float(importance_threshold)
        # 从配置加载情感调制权重，缓存到实例上避免每轮读磁盘
        cfg = load_config()
        self._arousal_weights: Dict[str, Any] = dict(
            cfg.get("arousal_policy") or {}
        )
        # recall_policy（含 ensure_recent_active / protection_minutes）
        self._recall_policy: Dict[str, Any] = dict(cfg.get("recall_policy") or {})
        # 本轮 handle_chat 里刚写入的 memory_id —— 保证同一次 degrade() 不归档。
        # 由 remember() 自动加入，由 degrade() 在处理完后自动清空。
        self._round_protected_ids: set = set()

    # ---- 写入 ----

    def remember(
        self,
        *,
        content: str,
        anchor: Mapping[str, Any] | SourceAnchor,
        importance: float = 0.5,
        kind: str = "episodic",
        tags: Sequence[str] = (),
        arousal: Optional[float] = None,
        salience: Optional[float] = None,
    ) -> Dict[str, Any]:
        content = str(content or "").strip()
        if not content:
            raise ValueError("记忆内容不能为空")
        anchor_obj = self._coerce_anchor(anchor)
        importance = max(0.0, min(1.0, float(importance)))
        final_arousal = max(0.0, min(1.0, float(arousal))) if arousal is not None else 0.5
        final_salience = max(0.0, min(1.0, float(salience))) if salience is not None else 0.5
        now = utcnow_iso()

        with self._lock:
            # 同一事件同一内容只保留一份，避免重复写放大。
            # 已知偏差：去重时 arousal/salience 取 max，意味着后续更低的信号不会覆盖
            # 先入为主的高信号。但同一事件同内容的记忆理论上信号应接近，
            # 取 max 更保守地保留「更值得记住」的那一次。
            for item in self._items:
                if item.anchor.event_id == anchor_obj.event_id and item.content == content:
                    item.importance = max(item.importance, importance)
                    item.arousal = max(item.arousal, final_arousal)
                    item.salience = max(item.salience, final_salience)
                    item.last_accessed = now
                    self._repository.save_all(self._items)
                    return item.to_dict()

            item = MemoryItem(
                memory_id=f"mem_{uuid.uuid4().hex[:12]}",
                content=content,
                tier=MemoryTier.ACTIVE.value,
                importance=importance,
                kind=str(kind or "episodic"),
                anchor=anchor_obj,
                created_at=now,
                last_accessed=now,
                tags=tuple(tags or ()),
                arousal=final_arousal,
                salience=final_salience,
            )
            self._items.append(item)
            # 本轮保护标记：下次 degrade() 调用不得归档
            self._round_protected_ids.add(item.memory_id)
            self._repository.save_all(self._items)
            return item.to_dict()

    # ---- 读取 ----

    def recall(
        self,
        query: str = "",
        *,
        limit: int = 5,
        include_archive: bool = False,
        touch: bool = True,
        recall_policy: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        query = str(query or "").strip()
        query_tokens = self._tokens(query)
        now = datetime.now(timezone.utc)
        candidates = [
            item for item in self._items
            if include_archive or item.tier == MemoryTier.ACTIVE.value
        ]

        # recall_policy：优先入参，其次 memory_cognition.json（实例上已缓存）
        policy = recall_policy or dict(self._recall_policy)
        ensure_recent_active = max(0, int(policy.get("ensure_recent_active", 2) or 0))
        min_score = float(policy.get("min_score", 0.0) or 0.0)

        scored = []
        for item in candidates:
            if query_tokens:
                content_tokens = self._tokens(item.content)
                overlap = len(query_tokens & content_tokens) / max(1, len(query_tokens))
                tag_tokens = set(tag.lower() for tag in item.tags)
                tag_hit = 1.0 if query_tokens & tag_tokens else 0.0
                score = overlap * 0.7 + tag_hit * 0.1 + item.importance * 0.1
                score += self._recency_bonus(item.created_at, now) * 0.1
                if overlap <= 0 and not tag_hit:
                    continue
            else:
                score = item.importance * 0.8 + self._recency_bonus(item.created_at, now) * 0.2
            if score < min_score:
                continue
            scored.append((score, item))

        scored.sort(key=lambda pair: (pair[0], pair[1].created_at), reverse=True)
        selected = scored[: max(0, int(limit))]

        # 保底召回链：
        #   1. 优先 ACTIVE 记忆（同 tier 最近写入优先）
        #   2. 若 ACTIVE 为空或不足，从 ARCHIVE 里拉最近 1-2 条同 thread（tag 里找）记忆
        # 保证即使保护期已过、记忆被归档，recalled 也不会永远为 0。
        if len(selected) < ensure_recent_active:
            selected_ids = {s.memory_id for _, s in selected}
            active_only = [item for item in self._items if item.tier == MemoryTier.ACTIVE.value]
            recent_active = sorted(active_only, key=lambda it: it.created_at, reverse=True)[:ensure_recent_active]
            for item in recent_active:
                if item.memory_id not in selected_ids:
                    selected.append((0.0, item))
                    selected_ids.add(item.memory_id)
            # ACTIVE 仍不足时，从 ARCHIVE 拉最近写入的记忆（最多补足 ensure_recent_active）
            if len(selected) < ensure_recent_active:
                archive_only = [item for item in self._items if item.tier == MemoryTier.ARCHIVE.value]
                recent_archive = sorted(archive_only, key=lambda it: it.created_at, reverse=True)
                needed = ensure_recent_active - len(selected)
                for item in recent_archive:
                    if item.memory_id in selected_ids:
                        continue
                    selected.append((0.0, item))
                    selected_ids.add(item.memory_id)
                    needed -= 1
                    if needed <= 0:
                        break

        results = []
        changed = False
        for score, item in selected:
            result = {
                "memory_id": item.memory_id,
                "content": item.content,
                "tier": item.tier,
                "kind": item.kind,
                "importance": item.importance,
                "score": round(float(score), 4),
                "tags": list(item.tags),
                "source_anchor": item.anchor.to_dict(),
            }
            results.append(result)
            if touch and item.tier == MemoryTier.ACTIVE.value:
                item.access_count += 1
                item.last_accessed = utcnow_iso()
                changed = True
        if changed:
            self._repository.save_all(self._items)
        return results

    def recent(self, limit: int = 5) -> List[Dict[str, Any]]:
        return self.recall("", limit=limit, touch=False)

    # ---- 遗忘降级 ----

    def degrade(
        self,
        *,
        now: Optional[datetime] = None,
        active_ttl_hours: Optional[float] = None,
        importance_threshold: Optional[float] = None,
        protection_minutes: Optional[float] = None,
    ) -> int:
        """把低重要/久未访问的活跃记忆移入归档，保留来源锚点。

        有效重要性已接入 arousal + salience + access + importance 四因子加权。

        保护机制（三层，按优先级依次豁免）：
        1. 本轮保护：_round_protected_ids 里的 memory_id（本轮 remember 刚写入，本轮不得归档）。
        2. 时间保护：protection_minutes 从 config/入参读取，写入不足这段时间不归档（防实跑时间差）。
        """
        now_dt = self._normalize_now(now)
        ttl = float(active_ttl_hours if active_ttl_hours is not None else self.active_ttl_hours)
        threshold = float(
            importance_threshold if importance_threshold is not None else self.importance_threshold
        )
        # protection_minutes：入参 > config > 默认 30 分钟
        if protection_minutes is None:
            try:
                protection_minutes = float(self._recall_policy.get("protection_minutes", 30))
            except (TypeError, ValueError):
                protection_minutes = 30.0
        protect_hours = max(0.0, float(protection_minutes)) / 60.0
        protected_ids = self._round_protected_ids

        degraded = 0
        with self._lock:
            for item in self._items:
                if item.tier != MemoryTier.ACTIVE.value:
                    continue
                age_hours = self._age_hours(item.created_at, now_dt)
                # 时间保护（配置化保护期内不归档；保护期外即使 importance 低也可归档）
                if age_hours < protect_hours:
                    continue
                effective_importance = compute_effective_importance(
                    base_importance=item.importance,
                    arousal=item.arousal,
                    salience=item.salience,
                    access_count=item.access_count,
                    age_hours=age_hours,
                    weights=self._arousal_weights,
                )
                # 归档条件：
                #   (a) TTL 到期（age >= ttl 且未被访问）—— 不受本轮保护，强制归档
                #   (b) effective_importance < threshold  且 不是本轮刚写入
                is_round_protected = item.memory_id in protected_ids
                expired_ttl = age_hours >= ttl and item.access_count == 0
                low_imp = effective_importance < threshold
                if expired_ttl or (low_imp and not is_round_protected):
                    item.tier = MemoryTier.ARCHIVE.value
                    degraded += 1
            if degraded:
                self._repository.save_all(self._items)
            # 本轮保护期结束：清空 protected set，下一轮 degrade 重新开始
            self._round_protected_ids.clear()
        return degraded

    # ---- 快照/审计 ----

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            active = sum(1 for item in self._items if item.tier == MemoryTier.ACTIVE.value)
            archived = sum(1 for item in self._items if item.tier == MemoryTier.ARCHIVE.value)
            anchored = sum(1 for item in self._items if item.anchor.event_id)
            return {
                "total": len(self._items),
                "active": active,
                "archive": archived,
                "anchored": anchored,
                "active_ttl_hours": self.active_ttl_hours,
                "importance_threshold": self.importance_threshold,
            }

    def get(self, memory_id: str) -> Dict[str, Any]:
        with self._lock:
            for item in self._items:
                if item.memory_id == memory_id:
                    return item.to_dict()
        raise KeyError(f"记忆不存在: {memory_id}")

    # ---- 内部 ----

    def _coerce_anchor(self, anchor: Mapping[str, Any] | SourceAnchor) -> SourceAnchor:
        if isinstance(anchor, SourceAnchor):
            return anchor
        if not isinstance(anchor, Mapping):
            raise MissingSourceAnchor("anchor 必须是 SourceAnchor 或 dict")
        data = dict(anchor)
        if not str(data.get("event_id") or "").strip():
            raise MissingSourceAnchor("记忆写入缺少 event_id 来源锚点")
        if not str(data.get("quote") or "").strip():
            raise MissingSourceAnchor("记忆写入缺少 quote 来源锚点")
        return SourceAnchor(
            event_id=str(data.get("event_id")),
            quote=str(data.get("quote")),
            speaker=str(data.get("speaker", "")),
            origin=str(data.get("origin", "unknown")),
        )

    @staticmethod
    def _tokens(text: str) -> set:
        normalized = re.sub(r"\s+", "", str(text or "").lower())
        chars = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", normalized)
        tokens = set(chars)
        tokens.update(a + b for a, b in zip(chars, chars[1:]))
        tokens.update(re.findall(r"[a-z0-9]{2,}", normalized))
        return tokens

    @staticmethod
    def _normalize_now(now: Optional[datetime]) -> datetime:
        if now is None:
            return datetime.now(timezone.utc)
        if now.tzinfo is None:
            return now.replace(tzinfo=timezone.utc)
        return now

    def _age_hours(self, created_at: str, now: datetime) -> float:
        try:
            created = datetime.fromisoformat(created_at)
            created = self._normalize_now(created)
            return max(0.0, (now - created).total_seconds() / 3600.0)
        except ValueError:
            return 0.0

    def _recency_bonus(self, created_at: str, now: datetime) -> float:
        hours = self._age_hours(created_at, now)
        if hours <= 1:
            return 1.0
        if hours >= 24 * 7:
            return 0.0
        return max(0.0, 1.0 - (hours / (24 * 7)))
