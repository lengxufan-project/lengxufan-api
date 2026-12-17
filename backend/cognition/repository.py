"""认知状态 JSON 持久化。"""
from __future__ import annotations

import copy
import json
import os
import threading
from typing import Any, Dict


class JsonCognitionRepository:
    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._state: Dict[str, Any] | None = None

    def load(self) -> Dict[str, Any]:
        with self._lock:
            if self._state is not None:
                return copy.deepcopy(self._state)
            if not os.path.exists(self.file_path):
                self._state = {"version": 1, "beliefs": [], "private_notes": []}
                return copy.deepcopy(self._state)
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    payload = json.load(f)
                if not isinstance(payload, dict):
                    raise ValueError("认知文件根节点必须是对象")
                self._state = {
                    "version": int(payload.get("version", 1)),
                    "beliefs": list(payload.get("beliefs", [])),
                    "private_notes": list(payload.get("private_notes", [])),
                }
                return copy.deepcopy(self._state)
            except Exception as exc:
                raise ValueError(f"认知文件损坏: {self.file_path}: {exc}") from exc

    def save(self, state: Dict[str, Any]) -> None:
        with self._lock:
            directory = os.path.dirname(self.file_path) or "."
            os.makedirs(directory, exist_ok=True)
            self._state = copy.deepcopy(state)
            tmp_path = self.file_path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self._state, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.file_path)
