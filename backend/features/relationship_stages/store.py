"""relationship_stages 存储（paths.V2_DATA_DIR / relationship_stages.json，整体覆写）。

pair_id 格式：按 entity_id 排序拼接，保证 A/B 无方向。
"""
from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from typing import Any, Dict, List, Mapping, Optional

import paths
from events.models import utcnow_iso


class RelationshipStageStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "relationship_stages.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {"pairs": []}
        self._load()

    # ---- IO ----

    def _load(self) -> None:
        with self._lock:
            self._data = {"pairs": []}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict) and isinstance(raw.get("pairs"), list):
                    self._data = raw
                elif isinstance(raw, list):
                    self._data = {"pairs": raw}
            except (OSError, json.JSONDecodeError):
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                with open(self._path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
            except OSError:
                pass

    @staticmethod
    def _pair_id(a: str, b: str) -> str:
        """生成无方向 pair_id（排序 + uuid 后缀避免极端碰撞）。"""
        a_s = str(a or "").strip()
        b_s = str(b or "").strip()
        if a_s < b_s:
            return f"{a_s}|{b_s}"
        return f"{b_s}|{a_s}"

    # ---- 查询 ----

    def get_pair(self, char_entity_id: str, user_entity_id: str) -> Optional[Dict[str, Any]]:
        pid = self._pair_id(char_entity_id, user_entity_id)
        with self._lock:
            # 每次读前 reload 一次，保证跨实例一致性
            self._load()
            for p in self._data.get("pairs", []):
                if p.get("pair_id") == pid:
                    return copy.deepcopy(p)
        return None

    def upsert_pair(self, pair: Mapping[str, Any]) -> Dict[str, Any]:
        p = dict(pair)
        if not p.get("pair_id"):
            raise ValueError("pair_id 不能为空")
        with self._lock:
            for i, existing in enumerate(self._data.get("pairs", [])):
                if existing.get("pair_id") == p["pair_id"]:
                    self._data["pairs"][i] = p
                    self._save()
                    return copy.deepcopy(p)
            self._data.setdefault("pairs", []).append(p)
        self._save()
        return copy.deepcopy(p)

    def create_default_pair(
        self,
        char_entity_id: str,
        user_entity_id: str,
        *,
        initial_stage: str = "stranger",
        initial_intimacy: int = 0,
        initial_trust: int = 0,
        cfg: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """创建一条 pair（若已存在则返回现有）。"""
        existing = self.get_pair(char_entity_id, user_entity_id)
        if existing:
            return existing
        cfg = cfg or {}
        pid = self._pair_id(char_entity_id, user_entity_id)
        pair = {
            "pair_id": pid,
            "char_entity_id": str(char_entity_id),
            "user_entity_id": str(user_entity_id),
            "stage": str(initial_stage or "stranger"),
            "intimacy": int(initial_intimacy),
            "trust": int(initial_trust),
            "history": [],
            "updated_at": utcnow_iso(),
        }
        return self.upsert_pair(pair)
