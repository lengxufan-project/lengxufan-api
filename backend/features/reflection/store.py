"""reflection 存储（paths.V2_DATA_DIR / reflections.json）。"""
from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from typing import Any, Dict, List, Mapping, Optional

import paths
from events.models import utcnow_iso


class ReflectionStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "reflections.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {"reflections": []}
        self._load()

    def _load(self) -> None:
        with self._lock:
            self._data = {"reflections": []}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict) and isinstance(raw.get("reflections"), list):
                    self._data = raw
                elif isinstance(raw, list):
                    self._data = {"reflections": raw}
            except (OSError, json.JSONDecodeError):
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                with open(self._path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
            except OSError:
                pass

    def list_for_entity(
        self,
        entity_id: str,
        *,
        status: str = "active",
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        eid = str(entity_id or "").strip()
        limit = max(1, min(200, int(limit)))
        with self._lock:
            all_refs = [copy.deepcopy(r) for r in self._data.get("reflections", [])]
        filtered = [r for r in all_refs if r.get("entity_id") == eid]
        if status != "all":
            filtered = [r for r in filtered if r.get("status") == status]
        filtered.sort(key=lambda r: r.get("created_at") or "", reverse=True)
        return filtered[:limit]

    def exists_by_content(self, entity_id: str, content: str) -> Optional[Dict[str, Any]]:
        """查重：已有相似内容则返回原记录。"""
        eid = str(entity_id or "").strip()
        needle = str(content or "").strip()[:16]
        with self._lock:
            for r in self._data.get("reflections", []):
                if r.get("entity_id") != eid:
                    continue
                existing = str(r.get("content") or "")[:16]
                if needle and needle == existing:
                    return copy.deepcopy(r)
        return None

    def create(
        self,
        *,
        entity_id: str,
        content: str,
        source_event_ids: List[str],
        confidence: float,
        current_turn: int,
    ) -> Dict[str, Any]:
        rec = {
            "reflection_id": f"ref_{uuid.uuid4().hex[:10]}",
            "entity_id": str(entity_id),
            "content": str(content),
            "source_event_ids": [str(x) for x in source_event_ids if str(x)],
            "confidence": round(float(confidence), 3),
            "created_at": utcnow_iso(),
            "last_seen_turn": int(current_turn),
            "status": "active",
        }
        with self._lock:
            self._data.setdefault("reflections", []).append(rec)
        self._save()
        return copy.deepcopy(rec)

    def bump_turn(self, reflection_id: str, current_turn: int) -> None:
        with self._lock:
            for r in self._data.get("reflections", []):
                if r.get("reflection_id") == reflection_id:
                    r["last_seen_turn"] = int(current_turn)
                    if r.get("status") != "active":
                        r["status"] = "active"
        self._save()

    def mark_faded(self, decay_turns: int, current_turn: int) -> int:
        """长期未再提及的 active reflection 标 faded。返回标记数。"""
        n = 0
        with self._lock:
            for r in self._data.get("reflections", []):
                if r.get("status") != "active":
                    continue
                last = int(r.get("last_seen_turn", 0))
                if current_turn - last > decay_turns:
                    r["status"] = "faded"
                    n += 1
        self._save()
        return n
