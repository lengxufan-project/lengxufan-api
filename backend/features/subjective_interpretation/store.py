"""subjective_interpretation 存储（paths.V2_DATA_DIR / interpretations.jsonl，追加式）。"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List, Optional

import paths
from events.models import utcnow_iso


class InterpretationStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "interpretations.jsonl")
        self._lock = threading.RLock()

    def _append(self, record: Dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False) + "\n"
        with self._lock:
            with open(self._path, "a", encoding="utf-8") as fh:
                fh.write(line)

    def record(
        self,
        *,
        entity_id: str,
        subject: str,
        interpretation: str,
        confidence: float,
        source_event_id: str = "",
        profile_id: str = "",
    ) -> Dict[str, Any]:
        rec = {
            "record_id": f"intp_{os.urandom(4).hex()}",
            "entity_id": str(entity_id),
            "subject": str(subject),
            "interpretation": str(interpretation),
            "confidence": round(float(confidence), 3),
            "source_event_id": str(source_event_id or ""),
            "profile_id": str(profile_id or ""),
            "created_at": utcnow_iso(),
        }
        self._append(rec)
        return rec

    def list_for_entity(self, entity_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        eid = str(entity_id or "").strip()
        limit = max(1, min(200, int(limit)))
        if not os.path.isfile(self._path):
            return []
        results: List[Dict[str, Any]] = []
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
                    if rec.get("entity_id") == eid:
                        results.append(rec)
        results.sort(key=lambda r: r.get("created_at") or "", reverse=True)
        return results[:limit]
