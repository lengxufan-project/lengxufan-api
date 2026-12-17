"""events.jsonl 哈希链完整性校验。

纯函数，逐行重算每条事件的 record_hash 和 prev_hash 链，
任何外部篡改（改 JSON 行、插入/删除行）都会被发现。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import List

from events.models import GENESIS_HASH, EventRecord


@dataclass
class IntegrityIssue:
    """一条完整性问题。"""
    line_no: int          # 1-based 行号
    sequence: int         # 事件序列号（如果能解析）
    event_id: str         # 事件 ID（如果能解析）
    reason: str           # 问题原因（中文）


@dataclass
class IntegrityResult:
    """哈希链校验结果。"""
    event_file: str
    total_lines: int
    total_events: int
    broken_count: int
    issues: List[IntegrityIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.broken_count == 0


def verify_hash_chain(event_file: str) -> IntegrityResult:
    """逐行校验 events.jsonl 的哈希链。

    文件不存在时返回 broken_count=0 的空结果（视作"无事件即无链可断"）。
    """
    event_file = os.path.abspath(event_file)
    total_lines = 0
    issues: List[IntegrityIssue] = []

    if not os.path.exists(event_file):
        return IntegrityResult(
            event_file=event_file,
            total_lines=0,
            total_events=0,
            broken_count=0,
        )

    prev_hash = GENESIS_HASH
    records_seen = 0

    with open(event_file, "r", encoding="utf-8-sig") as f:
        for line_no, raw_line in enumerate(f, start=1):
            total_lines += 1
            line = raw_line.strip()
            if not line:
                continue

            # 1. JSON 可解析性
            try:
                data = json.loads(line)
            except ValueError as exc:
                issues.append(IntegrityIssue(
                    line_no=line_no,
                    sequence=0,
                    event_id="",
                    reason=f"第 {line_no} 行不是合法 JSON: {exc}",
                ))
                break  # 后续行序号/哈希都不再可信

            # 2. EventRecord 可构造性
            try:
                record = EventRecord.from_dict(data)
            except Exception as exc:
                issues.append(IntegrityIssue(
                    line_no=line_no,
                    sequence=int(data.get("sequence", 0)),
                    event_id=str(data.get("event_id", "")),
                    reason=f"事件结构无效: {exc}",
                ))
                break

            records_seen += 1

            # 3. 序号连续性
            expected_seq = records_seen
            if record.sequence != expected_seq:
                issues.append(IntegrityIssue(
                    line_no=line_no,
                    sequence=record.sequence,
                    event_id=record.event_id,
                    reason=f"序号不连续：期望 {expected_seq}，收到 {record.sequence}",
                ))
                break

            # 4. prev_hash 必须等于链尾
            if record.prev_hash != prev_hash:
                issues.append(IntegrityIssue(
                    line_no=line_no,
                    sequence=record.sequence,
                    event_id=record.event_id,
                    reason="prev_hash 与链尾不一致（中间被插入/删除行）",
                ))
                break

            # 5. record_hash 自校验
            if not record.record_hash or record.record_hash != record.compute_hash():
                issues.append(IntegrityIssue(
                    line_no=line_no,
                    sequence=record.sequence,
                    event_id=record.event_id,
                    reason="record_hash 自校验失败（事件体被篡改）",
                ))
                break

            prev_hash = record.record_hash

    return IntegrityResult(
        event_file=event_file,
        total_lines=total_lines,
        total_events=records_seen,
        broken_count=len(issues),
        issues=issues,
    )
