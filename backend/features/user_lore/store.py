"""user_lore claim 原子存储（线程锁 + 原子写）。

存储路径：paths.V2_DATA_DIR / "user_lore.json"。
数据隔离：claims 列表（owner_user_id 隔离，多用户共存互不干扰）。
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from paths import V2_DATA_DIR


class UserLoreStore:
    """线程安全 + 原子写的 user_lore claim 存储。"""

    def __init__(self, data_dir: Optional[str] = None):
        self._data_dir = data_dir or V2_DATA_DIR
        self._path = os.path.join(self._data_dir, "user_lore.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = self._load()

    # ---- 基础 ----
    def _ensure_dir(self) -> None:
        os.makedirs(self._data_dir, exist_ok=True)

    def _load(self) -> Dict[str, Any]:
        if not os.path.exists(self._path):
            return {"version": 1, "claims": []}
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return {"version": 1, "claims": []}
        if not isinstance(raw, dict):
            return {"version": 1, "claims": []}
        raw.setdefault("version", 1)
        raw.setdefault("claims", [])
        if not isinstance(raw["claims"], list):
            raw["claims"] = []
        return raw

    def _atomic_save(self) -> None:
        """原子写：写临时文件 → 改名。"""
        self._ensure_dir()
        dir_name = os.path.dirname(self._path)
        fd, tmp_path = tempfile.mkstemp(prefix=".user_lore_", suffix=".tmp", dir=dir_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except Exception:
            # 清理临时文件
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    # ---- 读写 API ----
    def all_claims(self) -> List[Dict[str, Any]]:
        """返回所有 claim 副本。"""
        with self._lock:
            return [dict(c) for c in self._data.get("claims", [])]

    def claims_for(self, owner_user_id: str) -> List[Dict[str, Any]]:
        """返回指定用户的 claim 副本（按 owner 隔离）。"""
        with self._lock:
            owner = str(owner_user_id or "")
            return [dict(c) for c in self._data.get("claims", []) if str(c.get("owner_user_id", "")) == owner]

    def upsert_claim(
        self,
        *,
        owner_user_id: str,
        claimed_name: str,
        claimed_entity_type: str = "person",
        claimed_relation_to_user: str = "",
        details: Optional[List[str]] = None,
        mention_bump: int = 1,
        confidence_bump: float = 0.0,
        event_id: str = "",
        provisional_confidence_threshold: float = 0.6,
        source_events: Optional[List[str]] = None,
        provisional_entity_id: Optional[str] = None,
        current_seq: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Upsert 一个 claim，返回 upsert 后的最新 dict。

        - 存在相同 owner + name 的 claim → 更新 mention_count、details、confidence、status
        - 不存在 → 新建（status=draft, mention_count=1, confidence=initial）
        - status 达阈值后自动升级到 provisional
        - expired claim 被重新 mention 时自动复活（恢复 draft/provisional）
        - current_seq（如 world tick）用于 TTL 追踪；未传则 last_mention_seq 不记录
        """
        with self._lock:
            now = self._now_iso()
            existing = None
            for c in self._data["claims"]:
                if (
                    str(c.get("owner_user_id", "")) == str(owner_user_id or "")
                    and str(c.get("claimed_name", "")) == str(claimed_name or "").strip()
                ):
                    existing = c
                    break

            if existing is not None:
                # expired claim 被重新 mention → 复活
                if existing.get("status") == "expired" and int(mention_bump or 0) > 0:
                    existing["status"] = "draft"
                existing["mention_count"] = int(existing.get("mention_count", 0)) + int(mention_bump)
                existing["confidence"] = min(0.95, float(existing.get("confidence", 0.0)) + float(confidence_bump))
                # details 合并去重（只取前 10 条）
                existing_details = existing.get("details") or []
                merged_details = list(existing_details)
                for d in (details or []):
                    ds = str(d).strip()
                    if ds and ds not in merged_details:
                        merged_details.append(ds)
                    if len(merged_details) >= 10:
                        break
                existing["details"] = merged_details
                # source_events 合并去重
                existing_events = existing.get("source_events") or []
                for ev in (source_events or []):
                    evs = str(ev).strip()
                    if evs and evs not in existing_events:
                        existing_events.append(evs)
                    if len(existing_events) >= 50:
                        break
                existing["source_events"] = existing_events
                existing["last_seen"] = now
                if current_seq is not None:
                    existing["last_mention_seq"] = int(current_seq)
                if provisional_entity_id and not existing.get("provisional_entity_id"):
                    existing["provisional_entity_id"] = provisional_entity_id
                # 状态升级（draft → provisional；expired 已在上面复活）
                if existing["confidence"] >= provisional_confidence_threshold:
                    existing["status"] = "provisional"
                self._atomic_save()
                return dict(existing)

            # 新建 claim
            new_claim: Dict[str, Any] = {
                "lore_id": f"lore_{uuid.uuid4().hex[:12]}",
                "owner_user_id": str(owner_user_id or ""),
                "claimed_name": str(claimed_name or "").strip(),
                "claimed_entity_type": str(claimed_entity_type or "person"),
                "claimed_relation_to_user": str(claimed_relation_to_user or ""),
                "details": [str(d).strip() for d in (details or []) if str(d).strip()][:10],
                "mention_count": int(mention_bump),
                "confidence": float(confidence_bump),
                "status": "draft",
                "source_events": [str(ev).strip() for ev in (source_events or []) if str(ev).strip()][:50],
                "first_seen": now,
                "last_seen": now,
                "provisional_entity_id": provisional_entity_id or None,
            }
            if current_seq is not None:
                new_claim["last_mention_seq"] = int(current_seq)
            if new_claim["confidence"] >= provisional_confidence_threshold:
                new_claim["status"] = "provisional"
            self._data["claims"].append(new_claim)
            self._atomic_save()
            return dict(new_claim)

    def delete_claim(self, lore_id: str) -> bool:
        with self._lock:
            old_len = len(self._data["claims"])
            self._data["claims"] = [c for c in self._data["claims"] if c.get("lore_id") != lore_id]
            if len(self._data["claims"]) == old_len:
                return False
            self._atomic_save()
            return True

    # ---- L3 TTL / Gate ----

    def expire_overdue(
        self,
        *,
        current_seq: int,
        ttl_turns: int,
    ) -> List[str]:
        """批量把 draft/provisional 超过 TTL 的 claim 改为 expired，返回过期的 lore_id 列表。

        这是**唯一的 TTL 判定入口**。所有 recall/injection/prompt 过滤都应该走 valid_claims
        或本方法，禁止上层自行遍历 claims 判定过期（ExperienceRecall 契约收敛约束）。
        """
        with self._lock:
            overdue_ids: List[str] = []
            changed = False
            for c in self._data["claims"]:
                if c.get("status") not in ("draft", "provisional"):
                    continue
                try:
                    last_seq = int(c.get("last_mention_seq") or 0)
                except (TypeError, ValueError):
                    # 兼容旧数据：没有 last_mention_seq 的 claim 不自动过期
                    continue
                if current_seq - last_seq > max(1, int(ttl_turns)):
                    c["status"] = "expired"
                    changed = True
                    overdue_ids.append(str(c.get("lore_id") or ""))
            if changed:
                self._atomic_save()
            return overdue_ids

    def valid_claims(
        self,
        owner_user_id: str,
        *,
        current_seq: Optional[int] = None,
        ttl_turns: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """返回指定 owner 的**有效** claim 副本（过滤 expired）。

        如果同时提供了 current_seq 和 ttl_turns，会先就地把过期的 draft/provisional
        标记为 expired 并持久化（保持 store 内部状态一致）。
        这是 recall/injection/prompt 渲染的**唯一入口**，禁止上层自行过滤 status。
        """
        owner = str(owner_user_id or "")
        with self._lock:
            # 先做 TTL 降级（如果提供了序列信息）
            if current_seq is not None and ttl_turns is not None:
                try:
                    self.expire_overdue(
                        current_seq=int(current_seq),
                        ttl_turns=int(ttl_turns),
                    )
                except (TypeError, ValueError):
                    pass
            return [
                dict(c) for c in self._data.get("claims", [])
                if str(c.get("owner_user_id", "")) == owner
                and c.get("status") != "expired"
            ]

    def get_claim(self, lore_id: str) -> Optional[Dict[str, Any]]:
        """按 lore_id 取单条 claim 副本（不做 TTL 过滤，供 approve/delete 等操作入口）。"""
        with self._lock:
            for c in self._data.get("claims", []):
                if str(c.get("lore_id") or "") == str(lore_id or ""):
                    return dict(c)
            return None

    def set_status(self, lore_id: str, status: str) -> Optional[Dict[str, Any]]:
        """强制设置 claim 状态（供 approve_promotion 把 provisional 改成 authoritative 用）。"""
        with self._lock:
            for c in self._data["claims"]:
                if str(c.get("lore_id") or "") == str(lore_id or ""):
                    c["status"] = str(status or "")
                    self._atomic_save()
                    return dict(c)
            return None
