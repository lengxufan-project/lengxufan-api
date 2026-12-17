"""计划原子存储（线程锁 + 原子写）。

存储路径：paths.V2_DATA_DIR / "plans.json"。
数据隔离：plans 列表，按 participants 中的 user_id / char_id 隔离。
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


_STATUS_SET = frozenset({"proposed", "confirmed", "completed", "cancelled", "expired"})
_ACTIVE_STATUSES = frozenset({"proposed", "confirmed"})


class PlansStore:
    """线程安全 + 原子写的计划存储。"""

    def __init__(self, data_dir: Optional[str] = None):
        self._data_dir = data_dir or V2_DATA_DIR
        self._path = os.path.join(self._data_dir, "plans.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = self._load()

    # ---- 基础 ----
    def _ensure_dir(self) -> None:
        os.makedirs(self._data_dir, exist_ok=True)

    def _load(self) -> Dict[str, Any]:
        if not os.path.exists(self._path):
            return {"version": 1, "plans": []}
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return {"version": 1, "plans": []}
        if not isinstance(raw, dict):
            return {"version": 1, "plans": []}
        raw.setdefault("version", 1)
        raw.setdefault("plans", [])
        if not isinstance(raw["plans"], list):
            raw["plans"] = []
        return raw

    def _atomic_save(self) -> None:
        self._ensure_dir()
        dir_name = os.path.dirname(self._path)
        fd, tmp_path = tempfile.mkstemp(prefix=".plans_", suffix=".tmp", dir=dir_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    # ---- 读写 API ----
    def all_plans(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(p) for p in self._data.get("plans", [])]

    def plans_for_participant(self, participant_id: str) -> List[Dict[str, Any]]:
        """返回指定参与者参与的所有计划副本。"""
        with self._lock:
            pid = str(participant_id or "")
            results = []
            for p in self._data.get("plans", []):
                if pid in [str(x) for x in (p.get("participants") or [])]:
                    results.append(dict(p))
            return results

    def active_plans(self, participant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """返回活跃计划（proposed/confirmed）。"""
        with self._lock:
            results = []
            for p in self._data.get("plans", []):
                if str(p.get("status", "")) not in _ACTIVE_STATUSES:
                    continue
                if participant_id:
                    pid = str(participant_id)
                    if pid not in [str(x) for x in (p.get("participants") or [])]:
                        continue
                results.append(dict(p))
            return results

    def create_plan(
        self,
        *,
        participants: List[str],
        goal: str = "",
        location: str = "",
        planned_time_text: str = "",
        status: str = "proposed",
        source_event_id: str = "",
        expires_turn: int = 0,
        max_active_plans: int = 10,
    ) -> Dict[str, Any]:
        """创建一个新计划。"""
        with self._lock:
            now = self._now_iso()
            status = str(status or "proposed").lower()
            if status not in _STATUS_SET:
                status = "proposed"

            # 限制活跃计划数量
            active_count = sum(
                1 for p in self._data["plans"]
                if str(p.get("status", "")) in _ACTIVE_STATUSES
            )
            if active_count >= max_active_plans:
                # 取消最旧的活跃计划
                actives = [
                    p for p in self._data["plans"]
                    if str(p.get("status", "")) in _ACTIVE_STATUSES
                ]
                actives.sort(key=lambda x: str(x.get("created_at", "")))
                if actives:
                    actives[0]["status"] = "expired"

            new_plan: Dict[str, Any] = {
                "plan_id": f"plan_{uuid.uuid4().hex[:12]}",
                "participants": [str(p) for p in (participants or []) if str(p)],
                "goal": str(goal or ""),
                "location": str(location or ""),
                "planned_time_text": str(planned_time_text or ""),
                "status": status,
                "source_events": [str(source_event_id)] if source_event_id else [],
                "created_at": now,
                "updated_at": now,
                "expires_turn": int(expires_turn or 0),
            }
            self._data["plans"].append(new_plan)
            self._atomic_save()
            return dict(new_plan)

    def update_status(
        self,
        plan_id: str,
        new_status: str,
        *,
        source_event_id: str = "",
    ) -> Optional[Dict[str, Any]]:
        """更新计划状态。"""
        with self._lock:
            status = str(new_status or "").lower()
            if status not in _STATUS_SET:
                return None
            now = self._now_iso()
            for p in self._data["plans"]:
                if str(p.get("plan_id") or "") == str(plan_id or ""):
                    old_status = p.get("status")
                    if old_status == status:
                        return None  # 状态没变
                    p["status"] = status
                    p["updated_at"] = now
                    if source_event_id:
                        events = p.get("source_events") or []
                        if source_event_id not in events:
                            events.append(str(source_event_id))
                            p["source_events"] = events[-10:]
                    self._atomic_save()
                    return dict(p)
            return None

    def expire_overdue(
        self,
        *,
        current_seq: int,
    ) -> List[str]:
        """批量把超过 expires_turn 的活跃计划改为 expired。返回过期的 plan_id 列表。"""
        with self._lock:
            overdue_ids: List[str] = []
            changed = False
            for p in self._data["plans"]:
                if str(p.get("status", "")) not in _ACTIVE_STATUSES:
                    continue
                try:
                    exp_turn = int(p.get("expires_turn") or 0)
                except (TypeError, ValueError):
                    continue
                if exp_turn > 0 and current_seq >= exp_turn:
                    p["status"] = "expired"
                    p["updated_at"] = self._now_iso()
                    changed = True
                    overdue_ids.append(str(p.get("plan_id") or ""))
            if changed:
                self._atomic_save()
            return overdue_ids

    def get_plan(self, plan_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for p in self._data["plans"]:
                if str(p.get("plan_id") or "") == str(plan_id or ""):
                    return dict(p)
            return None
