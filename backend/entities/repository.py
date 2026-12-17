"""实体 JSON 持久化：整库读写，带进程内缓存和原子替换。"""
from __future__ import annotations

import json
import os
import threading
from typing import Dict, List, Optional

from .errors import EntityStoreCorruption, ProtectedFieldViolation
from .models import EntityRecord


class JsonEntityRepository:
    """低频写入、高频读取的 JSON 实体仓库。"""

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._loaded = False
        self._records: Dict[str, EntityRecord] = {}

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not os.path.exists(self.file_path):
            self._loaded = True
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            raw_items = payload.get("entities", []) if isinstance(payload, dict) else []
            records = {}
            for item in raw_items:
                record = EntityRecord.from_dict(item)
                records[record.entity_id] = record
            self._records = records
            self._loaded = True
        except EntityStoreCorruption:
            raise
        except Exception as exc:
            raise EntityStoreCorruption(f"实体文件损坏: {self.file_path}: {exc}") from exc

    def _flush(self) -> None:
        directory = os.path.dirname(self.file_path) or "."
        os.makedirs(directory, exist_ok=True)
        tmp_path = self.file_path + ".tmp"
        payload = {
            "version": 1,
            "entities": [record.to_dict() for record in self._records.values()],
        }
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, self.file_path)

    def get(self, entity_id: str) -> Optional[EntityRecord]:
        with self._lock:
            self._ensure_loaded()
            return self._records.get(entity_id)

    def all(self) -> List[EntityRecord]:
        with self._lock:
            self._ensure_loaded()
            return list(self._records.values())

    def upsert(self, record: EntityRecord) -> EntityRecord:
        with self._lock:
            self._ensure_loaded()
            existing = self._records.get(record.entity_id)
            if existing is not None:
                # 持久化边界的最后一道锁：即使绕过 service，也不能改身份核心/秘密。
                if existing.identity_core != record.identity_core:
                    raise ProtectedFieldViolation(record.entity_id, {"identity_core"})
                if dict(existing.secrets) != dict(record.secrets):
                    raise ProtectedFieldViolation(record.entity_id, {"secrets"})
            self._records[record.entity_id] = record
            self._flush()
            return record

    def count(self) -> int:
        with self._lock:
            self._ensure_loaded()
            return len(self._records)
