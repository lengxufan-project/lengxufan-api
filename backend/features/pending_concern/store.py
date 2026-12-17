"""pending_concern 运行时存储（JSON 格式，支持随机访问更新单条 concern）。

存储位置：{data_dir}/pending_concerns.json（UTF-8，ensure_ascii=False）。

硬约束：
- 不读 secrets / identity_core
- 不写入权威 entities.json / relations.jsonl
- 纯 append + in-place 更新 concern status，不重置全量
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from typing import Any, Dict, List, Optional

import paths


class PendingConcernStore:
    """pending_concern JSON 存储。"""

    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "pending_concerns.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {"concerns": []}
        self._load()

    # ---- 底层 IO ----

    def _load(self) -> None:
        with self._lock:
            self._data = {"concerns": []}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict) and isinstance(data.get("concerns"), list):
                    self._data = data
            except (OSError, json.JSONDecodeError):
                pass

    def _atomic_save(self) -> None:
        with self._lock:
            try:
                tmp_path = self._path + ".tmp"
                with open(tmp_path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
                os.replace(tmp_path, self._path)
            except OSError:
                pass

    # ---- 查询 ----

    def find_open(
        self,
        observer_entity_id: str,
        subject_entity_id: str,
        concern_type: str,
    ) -> Optional[Dict[str, Any]]:
        """查找同一 (observer, subject, concern_type) 的 open concern（用于去重合并）。"""
        with self._lock:
            for c in self._data.get("concerns", []):
                if (
                    str(c.get("observer_entity_id") or "") == str(observer_entity_id)
                    and str(c.get("subject_entity_id") or "") == str(subject_entity_id)
                    and str(c.get("concern_type") or "") == str(concern_type)
                    and str(c.get("status") or "") == "open"
                ):
                    return dict(c)
        return None

    def get_open_for_observer(
        self,
        observer_entity_id: str,
    ) -> List[Dict[str, Any]]:
        """返回指定 observer 的所有 open concerns 副本列表。"""
        eid = str(observer_entity_id or "")
        if not eid:
            return []
        with self._lock:
            result = [
                dict(c) for c in self._data.get("concerns", [])
                if str(c.get("observer_entity_id") or "") == eid
                and str(c.get("status") or "") == "open"
            ]
        result.sort(key=lambda d: int(d.get("created_turn") or 0), reverse=True)
        return result

    def get_recent_resolved_for_observer(
        self,
        observer_entity_id: str,
        within_turns: int = 30,
    ) -> List[Dict[str, Any]]:
        """返回指定 observer 在最近 within_turns 轮内 resolved 的 concerns。"""
        eid = str(observer_entity_id or "")
        if not eid:
            return []
        with self._lock:
            result = [
                dict(c) for c in self._data.get("concerns", [])
                if str(c.get("observer_entity_id") or "") == eid
                and str(c.get("status") or "") == "resolved"
            ]
        # 过滤 within_turns
        filtered = []
        for c in result:
            resolved_at = c.get("resolved_at_turn")
            if resolved_at is None:
                continue
            try:
                rat = int(resolved_at)
                if rat >= int(c.get("last_seen_turn") or rat) - within_turns:
                    filtered.append(c)
            except (TypeError, ValueError):
                continue
        filtered.sort(key=lambda d: int(d.get("resolved_at_turn") or 0), reverse=True)
        return filtered

    def count_open(self) -> int:
        with self._lock:
            return sum(
                1 for c in self._data.get("concerns", [])
                if str(c.get("status") or "") == "open"
            )

    def get_by_id(self, concern_id: str) -> Optional[Dict[str, Any]]:
        cid = str(concern_id or "").strip()
        if not cid:
            return None
        with self._lock:
            for c in self._data.get("concerns", []):
                if str(c.get("concern_id") or "") == cid:
                    return dict(c)
        return None

    # ---- 写入 ----

    def upsert_concern(
        self,
        *,
        observer_entity_id: str,
        subject_entity_id: str,
        concern_type: str,
        description: str,
        source_event_id: str,
        current_turn: int,
        max_open: int = 10,
    ) -> Dict[str, Any]:
        """创建或更新一条 concern（同一 observer/subject/concern_type 合并去重）。

        若已存在 open concern：更新 last_seen_turn / description（取更长的）。
        若不存在：新建；但当 open 数已达 max_open 时拒绝新建（返回 None 标识）。
        """
        observer = str(observer_entity_id or "").strip()
        subject = str(subject_entity_id or "").strip()
        ctype = str(concern_type or "").strip()
        if not observer or not subject or not ctype:
            raise ValueError("observer_entity_id / subject_entity_id / concern_type 均不能为空")

        with self._lock:
            # 去重合并
            for c in self._data.get("concerns", []):
                if (
                    str(c.get("observer_entity_id") or "") == observer
                    and str(c.get("subject_entity_id") or "") == subject
                    and str(c.get("concern_type") or "") == ctype
                    and str(c.get("status") or "") == "open"
                ):
                    # 更新
                    c["last_seen_turn"] = int(current_turn)
                    # 取更长的 description
                    old_desc = str(c.get("description") or "")
                    new_desc = str(description or "").strip()
                    if len(new_desc) > len(old_desc):
                        c["description"] = new_desc
                    self._atomic_save()
                    return {"_is_new": False, "concern": dict(c)}

            # 新建 —— 受 max_open 限制（per-observer）
            observer_open_count = sum(
                1 for c in self._data.get("concerns", [])
                if str(c.get("observer_entity_id") or "") == observer
                and str(c.get("status") or "") == "open"
            )
            if observer_open_count >= int(max_open):
                return {"_is_new": False, "concern": None, "_reason": "max_open_reached"}

            new_concern: Dict[str, Any] = {
                "concern_id": f"conc_{uuid.uuid4().hex[:12]}",
                "observer_entity_id": observer,
                "subject_entity_id": subject,
                "concern_type": ctype,
                "description": str(description or "").strip()[:200],
                "source_event_id": str(source_event_id or "").strip(),
                "status": "open",
                "created_turn": int(current_turn),
                "last_seen_turn": int(current_turn),
                "resolved_by_event_id": "",
                "resolved_at_turn": None,
            }
            self._data.setdefault("concerns", []).append(new_concern)
            self._atomic_save()
            return {"_is_new": True, "concern": dict(new_concern)}

    def mark_resolved(
        self,
        concern_id: str,
        resolved_by_event_id: str,
        resolved_at_turn: int,
    ) -> Optional[Dict[str, Any]]:
        """标记 concern 为 resolved，返回更新后的 concern 副本（找不到则返回 None）。"""
        cid = str(concern_id or "").strip()
        with self._lock:
            for c in self._data.get("concerns", []):
                if str(c.get("concern_id") or "") == cid:
                    if str(c.get("status") or "") != "open":
                        return dict(c)
                    c["status"] = "resolved"
                    c["resolved_by_event_id"] = str(resolved_by_event_id or "").strip()
                    c["resolved_at_turn"] = int(resolved_at_turn)
                    self._atomic_save()
                    return dict(c)
        return None

    def expire_overdue(self, current_turn: int, ttl_turns: int) -> int:
        """把 last_seen_turn < (current_turn - ttl) 的 open concern 标 expired。
        返回本次标记的数量。
        """
        ttl = max(1, int(ttl_turns))
        cutoff = int(current_turn) - ttl
        expired = 0
        with self._lock:
            for c in self._data.get("concerns", []):
                if str(c.get("status") or "") != "open":
                    continue
                lst = int(c.get("last_seen_turn") or 0)
                if lst < cutoff:
                    c["status"] = "expired"
                    c["resolved_at_turn"] = int(cutoff)  # 占位
                    expired += 1
            if expired > 0:
                self._atomic_save()
        return expired

    def all(self) -> List[Dict[str, Any]]:
        """返回全量 concerns 副本（调试/测试用）。"""
        with self._lock:
            return [dict(c) for c in self._data.get("concerns", [])]

    def clear(self) -> None:
        """清空所有 concerns（仅供测试 fixture 隔离用）。"""
        with self._lock:
            self._data = {"concerns": []}
            self._atomic_save()
