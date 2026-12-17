"""proactive_behavior 运行时存储（追加式 JSONL）。

存储位置：{data_dir}/proactive_actions.jsonl（UTF-8，ensure_ascii=False）。
与 events.jsonl 完全独立：主动行为是角色侧生活记录，不进对话哈希链。
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List, Optional

import paths


class ProactiveStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "proactive_actions.jsonl")
        self._lock = threading.RLock()

    @property
    def path(self) -> str:
        return self._path

    def append(self, record: Dict[str, Any]) -> None:
        """追加一条主动行为记录（一行 JSON）。"""
        if not isinstance(record, dict) or not record:
            return
        with self._lock:
            try:
                with open(self._path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            except OSError:
                pass

    def read_all(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        if not os.path.isfile(self._path):
            return records
        with self._lock:
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            item = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(item, dict):
                            records.append(item)
            except OSError:
                pass
        return records

    def exists(self, entity_id: str, action_type: str, turn: int) -> bool:
        """同 entity + 同 action_type + 同 turn 是否已存在（去重用）。"""
        eid = str(entity_id or "")
        at = str(action_type or "")
        target = int(turn or 0)
        for item in self.read_all():
            if (
                str(item.get("entity_id") or "") == eid
                and str(item.get("action_type") or "") == at
                and int(item.get("turn") or 0) == target
            ):
                return True
        return False

    def recent(
        self,
        entity_id: str,
        since_turn: int = 0,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """返回指定 entity、turn > since_turn 的最近 limit 条（按 turn 降序，同 turn 保持写入顺序）。"""
        eid = str(entity_id or "")
        since = int(since_turn or 0)
        matched: List[Dict[str, Any]] = []
        for item in self.read_all():
            if str(item.get("entity_id") or "") != eid:
                continue
            if int(item.get("turn") or 0) <= since:
                continue
            matched.append(item)
        # 最近在前：turn 大的在前；turn 相同则后写入的在前（逆序）
        matched.reverse()
        if limit and limit > 0:
            matched = matched[:limit]
        return matched
