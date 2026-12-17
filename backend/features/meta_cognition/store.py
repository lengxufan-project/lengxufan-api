"""meta_cognition store：meta_traces.jsonl（追加）+ goal_stack.json。"""
from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from typing import Any, Dict, List, Mapping, Optional

import paths


def _utcnow_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


class MetaTraceStore:
    """追加式 JSONL：meta_traces.jsonl。"""

    def __init__(self, data_dir: Optional[str] = None):
        self._dir = os.path.abspath(data_dir) if data_dir else paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "meta_traces.jsonl")
        self._lock = threading.Lock()

    def append(self, trace: Mapping[str, Any]) -> Dict[str, Any]:
        rec = {
            "trace_id": str(trace.get("trace_id") or f"mt_{uuid.uuid4().hex[:10]}"),
            "entity_id": str(trace.get("entity_id") or ""),
            "turn": int(trace.get("turn") or 0),
            "scene_location": str(trace.get("scene_location") or ""),
            "recent_goal": str(trace.get("recent_goal") or ""),
            "emotional_state": str(trace.get("emotional_state") or ""),
            "narrative_intent": str(trace.get("narrative_intent") or ""),
            "drift_flag": bool(trace.get("drift_flag", False)),
            "drift_reason": str(trace.get("drift_reason") or ""),
            "created_at": str(trace.get("created_at") or _utcnow_iso()),
        }
        with self._lock:
            with open(self._path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def list_for_entity(self, entity_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        if not os.path.isfile(self._path):
            return out
        with self._lock:
            with open(self._path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if str(rec.get("entity_id") or "") == str(entity_id or ""):
                        out.append(rec)
        return out[-limit:]  # 最新 N 条

    def has_recent_drift(self, entity_id: str, within_last: int = 3) -> bool:
        """最近 within_last 条里是否已有 drift_flag=true（避免重复追加事件）。"""
        recent = self.list_for_entity(entity_id, limit=within_last)
        return any(bool(r.get("drift_flag")) for r in recent)


class GoalStackStore:
    """goal_stack.json — 按 entity_id 存 goals 列表。"""

    def __init__(self, data_dir: Optional[str] = None):
        self._dir = os.path.abspath(data_dir) if data_dir else paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "goal_stack.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        with self._lock:
            self._data = {"entities": {}}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict):
                    self._data = raw
            except (OSError, json.JSONDecodeError):
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                with open(self._path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
            except OSError:
                pass

    def list_active(self, entity_id: str) -> List[Dict[str, Any]]:
        goals = self._data.get("entities", {}).get(str(entity_id), {}).get("goals", [])
        return [g for g in goals if str(g.get("status") or "active") == "active"]

    def upsert_goal(
        self,
        entity_id: str,
        *,
        text: str,
        priority: int = 1,
        created_turn: int = 0,
        max_goals: int = 5,
    ) -> Optional[Dict[str, Any]]:
        """创建新 goal；同 entity 内 text 相同则只 bump created_turn，返回 None（去重）。"""
        eid = str(entity_id or "")
        new_goal = {
            "goal_id": f"goal_{uuid.uuid4().hex[:10]}",
            "text": str(text or ""),
            "priority": int(priority),
            "created_turn": int(created_turn),
            "status": "active",
        }
        with self._lock:
            bucket = self._data.setdefault("entities", {}).setdefault(eid, {})
            goals: List[Dict[str, Any]] = bucket.setdefault("goals", [])
            # 去重：text 相同且 status=active → bump
            for g in goals:
                if str(g.get("status") or "active") == "active" and str(g.get("text") or "") == new_goal["text"]:
                    return None
            # 超过 max 时 drop 最低优先级的
            if len(goals) >= max_goals:
                active = [g for g in goals if str(g.get("status") or "active") == "active"]
                if active:
                    active.sort(key=lambda g: int(g.get("priority", 1)))
                    drop = active[0]
                    drop["status"] = "dropped"
            goals.append(new_goal)
            self._save()
            return copy.deepcopy(new_goal)

    def set_status(self, entity_id: str, goal_id: str, status: str) -> bool:
        eid = str(entity_id or "")
        with self._lock:
            goals = self._data.get("entities", {}).get(eid, {}).get("goals", [])
            for g in goals:
                if str(g.get("goal_id") or "") == str(goal_id):
                    g["status"] = str(status)
                    self._save()
                    return True
            return False
