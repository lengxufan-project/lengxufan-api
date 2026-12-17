"""ImportLedger —— 导入台账（jsonl，name+hash 幂等）。"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ImportLedger:
    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._loaded = False
        self._keys: set = set()

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if os.path.exists(self.file_path):
            with open(self.file_path, "r", encoding="utf-8-sig") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        payload = json.loads(line)
                    except ValueError:
                        continue
                    key = self._key(str(payload.get("name") or ""), str(payload.get("hash") or ""))
                    if key:
                        self._keys.add(key)
        self._loaded = True

    def has(self, name: str, content_hash: str) -> bool:
        with self._lock:
            self._ensure_loaded()
            return self._key(name, content_hash) in self._keys

    def add(self, name: str, content_hash: str, *, parse_mode: str,
            entities: int, relations: int) -> None:
        with self._lock:
            self._ensure_loaded()
            key = self._key(name, content_hash)
            if key in self._keys:
                return
            directory = os.path.dirname(self.file_path) or "."
            os.makedirs(directory, exist_ok=True)
            payload = {
                "name": name,
                "hash": content_hash,
                "parse_mode": parse_mode,
                "entities": entities,
                "relations": relations,
                "imported_at": utcnow_iso(),
            }
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
                f.flush()
                os.fsync(f.fileno())
            self._keys.add(key)

    @staticmethod
    def _key(name: str, content_hash: str) -> str:
        return f"{name}\u0000{content_hash}" if name and content_hash else ""
