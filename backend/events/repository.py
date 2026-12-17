"""事件与场景状态的 JSON / JSONL 持久化。

events.jsonl 是追加式哈希链，只有 append，没有 update / delete。
读取时逐条重算哈希，任何外部篡改都会导致校验失败。
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import replace
from typing import List

from .errors import EventIntegrityError, EventNotFound
from .models import GENESIS_HASH, EventRecord, SceneState


class JsonlEventRepository:
    def __init__(self, event_file: str, scene_file: str):
        self.event_file = os.path.abspath(event_file)
        self.scene_file = os.path.abspath(scene_file)
        self._lock = threading.RLock()
        self._records: List[EventRecord] = []
        self._loaded = False

    # ---- 事件 ----

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if os.path.exists(self.event_file):
            self._records = self._read_and_verify()
        self._loaded = True

    def _read_and_verify(self) -> List[EventRecord]:
        records: List[EventRecord] = []
        prev_hash = GENESIS_HASH
        try:
            with open(self.event_file, "r", encoding="utf-8-sig") as f:
                for line_number, raw_line in enumerate(f, start=1):
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except ValueError as exc:
                        raise EventIntegrityError(
                            f"事件文件第 {line_number} 行不是合法 JSON"
                        ) from exc
                    record = EventRecord.from_dict(data)
                    if record.sequence != len(records) + 1:
                        raise EventIntegrityError(
                            f"事件 {record.event_id} 序号不连续，期望 {len(records) + 1}"
                        )
                    if record.prev_hash != prev_hash:
                        raise EventIntegrityError(
                            f"事件 {record.event_id} 的 prev_hash 与链尾不一致"
                        )
                    if not record.record_hash or record.record_hash != record.compute_hash():
                        raise EventIntegrityError(
                            f"事件 {record.event_id} 哈希校验失败"
                        )
                    records.append(record)
                    prev_hash = record.record_hash
        except EventIntegrityError:
            raise
        except Exception as exc:
            raise EventIntegrityError(f"读取事件文件失败: {exc}") from exc
        return records

    def append(self, record: EventRecord) -> EventRecord:
        with self._lock:
            self._ensure_loaded()
            if any(item.event_id == record.event_id for item in self._records):
                raise EventIntegrityError(f"事件 ID 重复: {record.event_id}")
            expected_sequence = len(self._records) + 1
            if record.sequence != expected_sequence:
                raise EventIntegrityError(
                    f"事件序号错误: 期望 {expected_sequence}，收到 {record.sequence}"
                )
            prev_hash = self._records[-1].record_hash if self._records else GENESIS_HASH
            prepared = replace(record, prev_hash=prev_hash, record_hash="")
            prepared = replace(prepared, record_hash=prepared.compute_hash())

            directory = os.path.dirname(self.event_file) or "."
            os.makedirs(directory, exist_ok=True)
            with open(self.event_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(prepared.to_dict(), ensure_ascii=False, separators=(",", ":")) + "\n")
                f.flush()
                os.fsync(f.fileno())
            self._records.append(prepared)
            return prepared

    def get(self, event_id: str) -> EventRecord:
        with self._lock:
            self._ensure_loaded()
            for record in self._records:
                if record.event_id == event_id:
                    return record
        raise EventNotFound(event_id)

    def all(self) -> List[EventRecord]:
        with self._lock:
            self._ensure_loaded()
            return list(self._records)

    def count(self) -> int:
        with self._lock:
            self._ensure_loaded()
            return len(self._records)

    def verify_integrity(self) -> bool:
        """从磁盘重新校验哈希链，能发现外部对 JSONL 的修改。"""
        with self._lock:
            self._ensure_loaded()
            disk_records = self._read_and_verify() if os.path.exists(self.event_file) else []
            if len(disk_records) != len(self._records):
                raise EventIntegrityError("内存事件数量与磁盘不一致")
            for memory_record, disk_record in zip(self._records, disk_records):
                if memory_record.record_hash != disk_record.record_hash:
                    raise EventIntegrityError(
                        f"事件 {memory_record.event_id} 的磁盘哈希已被修改"
                    )
            return True

    # ---- 场景状态 ----

    def load_scene(self) -> SceneState:
        with self._lock:
            if not os.path.exists(self.scene_file):
                return SceneState()
            try:
                with open(self.scene_file, "r", encoding="utf-8") as f:
                    payload = json.load(f)
                return SceneState.from_dict(payload)
            except Exception as exc:
                raise EventIntegrityError(f"场景状态文件损坏: {exc}") from exc

    def save_scene(self, scene: SceneState) -> None:
        with self._lock:
            directory = os.path.dirname(self.scene_file) or "."
            os.makedirs(directory, exist_ok=True)
            tmp_path = self.scene_file + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(scene.to_dict(), f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.scene_file)
