"""drives 运行时存储（JSON 格式，按 entity_id 存四驱力）。

存储位置：{data_dir}/drives.json（UTF-8，ensure_ascii=False）。

硬约束：
- 不读 secrets / identity_core
- 不写入权威 entities.json / relations.jsonl
- 纯 append-like：单个 entity 的 drives 独立更新，不重置其他 entity 的数据
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List, Optional

import paths


_DRIVE_KEYS = ("safety", "connection", "esteem", "curiosity")


class DrivesStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "drives.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {"entities": {}}
        self._load()

    def _load(self) -> None:
        with self._lock:
            self._data = {"entities": {}}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict) and isinstance(data.get("entities"), dict):
                    self._data = data
            except (OSError, json.JSONDecodeError):
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                tmp = self._path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, self._path)
            except OSError:
                pass

    def get(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """返回指定 entity 的 drives 副本（找不到返回 None）。"""
        eid = str(entity_id or "").strip()
        if not eid:
            return None
        with self._lock:
            raw = self._data.get("entities", {}).get(eid)
            if raw is None:
                return None
            return {
                k: float(raw.get(k, 0)) for k in _DRIVE_KEYS
            }

    def get_all(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """返回指定 entity drives + 元数据的完整副本。"""
        eid = str(entity_id or "").strip()
        if not eid:
            return None
        with self._lock:
            raw = self._data.get("entities", {}).get(eid)
            return dict(raw) if raw else None

    def set(
        self,
        entity_id: str,
        values: Dict[str, float],
        *,
        last_updated: int = 0,
    ) -> Dict[str, Any]:
        """设置或更新指定 entity 的 drives。

        Args:
            entity_id: 实体 ID。
            values: {safety: 50.0, ...} 字典。只传入变化的键。
            last_updated: 当前 turn。

        Returns:
            更新后的完整 drives 副本。
        """
        eid = str(entity_id or "").strip()
        if not eid:
            raise ValueError("entity_id 不能为空")

        with self._lock:
            entities = self._data.setdefault("entities", {})
            current = entities.get(eid, {})

            new_entry: Dict[str, Any] = dict(current)
            for k in _DRIVE_KEYS:
                if k in values:
                    new_entry[k] = float(values[k])
            new_entry.setdefault("last_updated", 0)
            new_entry["last_updated"] = int(last_updated or 0)

            entities[eid] = new_entry
            self._save()

            return {k: float(new_entry.get(k, 0)) for k in _DRIVE_KEYS}

    def set_all(self, entity_id: str, full_entry: Dict[str, Any]) -> None:
        """直接写完整 entry（service 内部用）。"""
        eid = str(entity_id or "").strip()
        if not eid:
            return
        with self._lock:
            entities = self._data.setdefault("entities", {})
            entities[eid] = dict(full_entry)
            self._save()

    def list_entity_ids(self) -> List[str]:
        with self._lock:
            return list(self._data.get("entities", {}).keys())

    def clear(self) -> None:
        with self._lock:
            self._data = {"entities": {}}
            self._save()
