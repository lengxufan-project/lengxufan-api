"""events.jsonl 污染扫描。

三条确定性规则：
  1. action == "[object Object]"      ← JS 端 dict 被错误序列化成字符串
  2. action 中连续 ≥ 3 个问号          ← 中文被 UTF-8 解码失败的典型乱码
  3. 行内容不是合法 UTF-8              ← 二进制/混合编码残留（read strict 即暴露）

纯函数，逐行扫描，不依赖 EventRecord 构造（避免污染数据把解析也带崩）。
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import List, Optional

_RE_QUESTION_MARKS = re.compile(r"\?{3,}")

# action 字段里出现这些字面串都视作前端错误拼装
_JS_OBJECT_LITERALS = ("[object Object]", "[object Array]", "undefined", "null")


@dataclass
class PollutionHit:
    """一条污染命中。"""
    line_no: int                   # 1-based
    sequence: int                  # 事件序列号（能解析时才有）
    event_id: str                  # 事件 ID（能解析时才有）
    rule: str                      # "js_object" | "question_marks" | "encoding"
    snippet: str                   # 命中的截断文本（≤60 字符）


@dataclass
class PollutionReport:
    """污染扫描报告。"""
    event_file: str
    total_events: int              # 成功解析的事件数
    hit_count: int                 # 命中总数
    hits: List[PollutionHit] = field(default_factory=list)
    encoding_errors: int = 0       # 非 UTF-8 行数量


def scan_pollution(event_file: str) -> PollutionReport:
    """扫描 events.jsonl 中的污染事件。

    文件不存在时返回空报告。
    """
    event_file = os.path.abspath(event_file)
    hits: List[PollutionHit] = []
    encoding_errors = 0
    parsed_events = 0

    if not os.path.exists(event_file):
        return PollutionReport(
            event_file=event_file,
            total_events=0,
            hit_count=0,
        )

    # 用二进制模式打开，逐行手动 decode UTF-8，严格暴露编码问题
    with open(event_file, "rb") as fb:
        for line_no, raw_line in enumerate(fb, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue

            # --- 规则 3：非 UTF-8 ---
            try:
                text = raw_line.decode("utf-8-sig")
            except UnicodeDecodeError:
                encoding_errors += 1
                hits.append(PollutionHit(
                    line_no=line_no,
                    sequence=0,
                    event_id="",
                    rule="encoding",
                    snippet="<非 UTF-8 二进制行>",
                ))
                continue

            line = text.strip()
            if not line:
                continue

            # 尝试解析为 JSON，拿到 sequence / event_id / action
            try:
                data = json.loads(line)
            except ValueError:
                # 不是合法 JSON 行，跳过（integrity 会处理）
                continue

            parsed_events += 1
            seq = int(data.get("sequence", 0))
            eid = str(data.get("event_id", ""))
            action = str(data.get("action", ""))

            # --- 规则 1：[object Object] 等 JS 字面串 ---
            action_stripped = action.strip()
            if action_stripped in _JS_OBJECT_LITERALS:
                hits.append(PollutionHit(
                    line_no=line_no,
                    sequence=seq,
                    event_id=eid,
                    rule="js_object",
                    snippet=_truncate(action_stripped),
                ))
                continue  # 一条行只记最严重的规则

            # --- 规则 2：连续 ≥ 3 个问号 ---
            if _RE_QUESTION_MARKS.search(action):
                hits.append(PollutionHit(
                    line_no=line_no,
                    sequence=seq,
                    event_id=eid,
                    rule="question_marks",
                    snippet=_truncate(action),
                ))

    return PollutionReport(
        event_file=event_file,
        total_events=parsed_events,
        hit_count=len(hits),
        hits=hits,
        encoding_errors=encoding_errors,
    )


def _truncate(text: str, limit: int = 60) -> str:
    text = str(text or "")
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."
