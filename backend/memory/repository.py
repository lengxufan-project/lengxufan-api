"""记忆流水 JSON 持久化。归档只改 tier，不物理删除。"""
from __future__ import annotations

import copy
import json
import os
import threading
from typing import List

from .errors import MemoryIntegrityError
from .models import MemoryItem


class JsonMemoryRepository:
    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._loaded = False
        self._items: List[MemoryItem] = []

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not os.path.exists(self.file_path):
            self._loaded = True
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            raw_items = payload.get("items", []) if isinstance(payload, dict) else []
            self._items = [MemoryItem.from_dict(item) for item in raw_items]
            self._loaded = True
        except Exception as exc:
            raise MemoryIntegrityError(f"记忆文件损坏: {self.file_path}: {exc}") from exc

    def load_all(self) -> List[MemoryItem]:
        with self._lock:
            self._ensure_loaded()
            return list(self._items)

    def save_all(self, items: List[MemoryItem]) -> None:
        with self._lock:
            directory = os.path.dirname(self.file_path) or "."
            os.makedirs(directory, exist_ok=True)
            self._items = list(items)
            tmp_path = self.file_path + ".tmp"
            payload = {"version": 1, "items": [item.to_dict() for item in self._items]}
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.file_path)
