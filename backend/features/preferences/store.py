"""偏好原子存储（线程锁 + 原子写）。

存储路径：paths.V2_DATA_DIR / "preferences.json"。
数据隔离：preferences 列表，按 owner_user_id 或 entity_id 隔离。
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


_POLARITY_SET = frozenset({"like", "dislike", "avoid"})


class PreferencesStore:
    """线程安全 + 原子写的偏好存储。"""

    def __init__(self, data_dir: Optional[str] = None):
        self._data_dir = data_dir or V2_DATA_DIR
        self._path = os.path.join(self._data_dir, "preferences.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = self._load()

    # ---- 基础 ----
    def _ensure_dir(self) -> None:
        os.makedirs(self._data_dir, exist_ok=True)

    def _load(self) -> Dict[str, Any]:
        if not os.path.exists(self._path):
            return {"version": 1, "preferences": []}
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return {"version": 1, "preferences": []}
        if not isinstance(raw, dict):
            return {"version": 1, "preferences": []}
        raw.setdefault("version", 1)
        raw.setdefault("preferences", [])
        if not isinstance(raw["preferences"], list):
            raw["preferences"] = []
        return raw

    def _atomic_save(self) -> None:
        self._ensure_dir()
        dir_name = os.path.dirname(self._path)
        fd, tmp_path = tempfile.mkstemp(prefix=".prefs_", suffix=".tmp", dir=dir_name)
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
    def all_preferences(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(p) for p in self._data.get("preferences", [])]

    def preferences_for(
        self,
        *,
        owner_user_id: str = "",
        entity_id: str = "",
    ) -> List[Dict[str, Any]]:
        """返回指定 owner 的偏好副本（owner 隔离）。

        owner_user_id 优先：传了就只按 owner 过滤；未传则按 entity_id 过滤。
        """
        with self._lock:
            owner = str(owner_user_id or "")
            eid = str(entity_id or "")
            results = []
            for p in self._data.get("preferences", []):
                if owner:
                    # 传了 owner → 严格按 owner 隔离
                    if str(p.get("owner_user_id", "")) == owner:
                        results.append(dict(p))
                    continue
                if eid:
                    # 没传 owner 但传了 entity_id → 按 entity_id
                    if str(p.get("entity_id", "")) == eid:
                        results.append(dict(p))
            return results

    def upsert_preference(
        self,
        *,
        target_name: str,
        polarity: str,
        category: str = "other",
        confidence_initial: float = 0.4,
        confidence_bump: float = 0.15,
        source_event_id: str = "",
        owner_user_id: str = "",
        entity_id: str = "",
        max_items: int = 30,
    ) -> Dict[str, Any]:
        """Upsert 一个偏好，返回 upsert 后的最新 dict。

        唯一键：(owner_user_id, entity_id, target_name)。
        重复提及 → bump confidence（同极性）或更新极性（新极性覆盖）。
        """
        with self._lock:
            now = self._now_iso()
            polarity = str(polarity or "like").lower()
            if polarity not in _POLARITY_SET:
                polarity = "like"

            unique_key = str(owner_user_id or "") + "|" + str(entity_id or "")
            existing = None
            for p in self._data["preferences"]:
                p_key = str(p.get("owner_user_id", "")) + "|" + str(p.get("entity_id", ""))
                if p_key == unique_key and str(p.get("target_name", "")) == str(target_name or "").strip():
                    existing = p
                    break

            if existing is not None:
                # 重复提及
                if str(existing.get("polarity", "")) == polarity:
                    # 同极性 → bump confidence
                    existing["confidence"] = min(0.95, float(existing.get("confidence", 0.0)) + float(confidence_bump))
                else:
                    # 新极性覆盖
                    existing["polarity"] = polarity
                    existing["confidence"] = float(confidence_initial)
                # 合并 source_events
                existing_events = existing.get("source_events") or []
                if source_event_id and source_event_id not in existing_events:
                    existing_events.append(str(source_event_id))
                    existing["source_events"] = existing_events[-10:]
                existing["last_seen"] = now
                self._atomic_save()
                return dict(existing)

            # 新建偏好
            new_pref: Dict[str, Any] = {
                "preference_id": f"pref_{uuid.uuid4().hex[:12]}",
                "owner_user_id": str(owner_user_id or ""),
                "entity_id": str(entity_id or ""),
                "target_name": str(target_name or "").strip(),
                "polarity": polarity,
                "category": str(category or "other"),
                "confidence": float(confidence_initial),
                "source_events": [str(source_event_id)] if source_event_id else [],
                "first_seen": now,
                "last_seen": now,
            }

            # 限制每个 owner 的偏好数量
            owner_prefs = [
                p for p in self._data["preferences"]
                if str(p.get("owner_user_id", "")) == str(owner_user_id or "")
                and str(p.get("entity_id", "")) == str(entity_id or "")
            ]
            if len(owner_prefs) >= max_items:
                # 去掉最旧的（按 last_seen）
                owner_prefs.sort(key=lambda x: str(x.get("last_seen", "")))
                oldest_id = owner_prefs[0].get("preference_id")
                self._data["preferences"] = [
                    p for p in self._data["preferences"]
                    if p.get("preference_id") != oldest_id
                ]

            self._data["preferences"].append(new_pref)
            self._atomic_save()
            return dict(new_pref)

    def delete_preference(self, preference_id: str) -> bool:
        with self._lock:
            old_len = len(self._data["preferences"])
            self._data["preferences"] = [
                p for p in self._data["preferences"]
                if p.get("preference_id") != preference_id
            ]
            if len(self._data["preferences"]) == old_len:
                return False
            self._atomic_save()
            return True
