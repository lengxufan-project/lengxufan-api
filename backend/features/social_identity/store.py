"""social_identity 运行时存储（JSON 格式，按 entity_id 存 current_group）。

存储位置：{data_dir}/social_identity.json（UTF-8，ensure_ascii=False）。
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List, Optional

import paths


class SocialIdentityStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "social_identity.json")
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
        eid = str(entity_id or "").strip()
        if not eid:
            return None
        with self._lock:
            raw = self._data.get("entities", {}).get(eid)
            return dict(raw) if raw else None

    def set_current_group(
        self,
        entity_id: str,
        current_group: str,
        role_label: str = "",
        *,
        turn: int = 0,
        default_groups: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """设置 entity 的 current_group。返回新旧值（供调用方判断是否变化）。"""
        eid = str(entity_id or "").strip()
        if not eid:
            return None
        with self._lock:
            entities = self._data.setdefault("entities", {})
            old = entities.get(eid, {})
            old_group = str(old.get("current_group") or "")
            new_entry: Dict[str, Any] = {
                "current_group": str(current_group or ""),
                "role_label": str(role_label or old.get("role_label", "")),
                "default_groups": list(default_groups or old.get("default_groups", [])),
                "updated_at": int(turn or 0),
            }
            entities[eid] = new_entry
            self._save()
            return {"old": old_group, "new": str(current_group or "")}

    def set(self, entity_id: str, entry: Dict[str, Any]) -> None:
        eid = str(entity_id or "").strip()
        if not eid:
            return
        with self._lock:
            self._data.setdefault("entities", {})[eid] = dict(entry)
            self._save()

    def list_entity_ids(self) -> List[str]:
        with self._lock:
            return list(self._data.get("entities", {}).keys())

    def clear(self) -> None:
        with self._lock:
            self._data = {"entities": {}}
            self._save()
