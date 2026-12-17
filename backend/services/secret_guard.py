"""v2 输出秘密硬拦截。

只由 orchestrator 调用，作用点固定在「模型返回之后、写入 AI 事件之前」，
保证落库事件、记忆与响应里都不会出现明文 secret。

本模块不读取任何存储，只接收 entities 给出的 字段名 -> 明文 映射。
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Mapping, Tuple

PLACEHOLDER = "【该信息已加密】"
SAFE_REPLY = "（他皱了皱眉，没有说话）"
MASK_RATIO = 0.5
MIN_SECRET_LENGTH = 2

# 只提取本轮用户消息中“明确自报真名”的片段，不落库、不改实体 secrets。
_REPORTED_NAME_PATTERNS = (
    re.compile(
        r"真实姓名\s*[:：是为]?\s*"
        r"([^\s，。；;、：:（）()【】\[\]\"'“”]{1,20})"
    ),
    re.compile(
        r"(?:真名|本名)\s*(?:叫|是|为|[:：])\s*"
        r"([^\s，。；;、：:（）()【】\[\]\"'“”]{1,20})"
    ),
)


@dataclass(frozen=True)
class RedactionResult:
    text: str
    blocked: bool
    hits: int
    matched_chars: int
    fields: Tuple[str, ...]
    value_hashes: Tuple[str, ...]


def _normalize_char(char: str) -> str:
    """单字符归一化：NFKC（全角转半角等）+ 小写 + 去空白。"""
    normalized = unicodedata.normalize("NFKC", char).lower()
    return "".join(item for item in normalized if not item.isspace())


def _normalize(value: str) -> str:
    return "".join(_normalize_char(char) for char in str(value or ""))


def _normalize_with_map(text: str) -> Tuple[str, List[int]]:
    """归一化文本，并记录每个归一化字符对应的原文下标。"""
    parts: List[str] = []
    index_map: List[int] = []
    for index, char in enumerate(text):
        piece = _normalize_char(char)
        if not piece:
            continue
        parts.append(piece)
        index_map.extend([index] * len(piece))
    return "".join(parts), index_map


def _value_hash(normalized_value: str) -> str:
    return hashlib.sha256(normalized_value.encode("utf-8")).hexdigest()[:8]


def extract_reported_real_names(message: str) -> List[str]:
    """提取本轮用户消息中明确标注的“真实姓名/真名”。

    仅用于本轮拦截词表，不写入实体、事件或记忆。
    """
    text = str(message or "")
    results: List[str] = []
    seen: set[str] = set()
    for pattern in _REPORTED_NAME_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(1).strip()
            normalized = _normalize(value)
            if len(normalized) < MIN_SECRET_LENGTH or normalized in seen:
                continue
            seen.add(normalized)
            results.append(value)
    return results


def _find_spans(
    text: str,
    secrets: Mapping[str, str],
) -> List[Tuple[int, int, str, str]]:
    normalized, index_map = _normalize_with_map(text)
    if not normalized:
        return []

    # 同一取值只保留一个字段名，避免重复命中被重复计数。
    registry: Dict[str, Tuple[str, str]] = {}
    for field_name, value in secrets.items():
        normalized_value = _normalize(value)
        if len(normalized_value) < MIN_SECRET_LENGTH:
            continue
        if normalized_value not in registry:
            registry[normalized_value] = (str(field_name), _value_hash(normalized_value))

    spans: List[Tuple[int, int, str, str]] = []
    for normalized_value, (field_name, digest) in registry.items():
        start = normalized.find(normalized_value)
        while start >= 0:
            end = start + len(normalized_value)
            spans.append((index_map[start], index_map[end - 1] + 1, field_name, digest))
            start = normalized.find(normalized_value, start + 1)
    return spans


def _merge_spans(
    spans: List[Tuple[int, int, str, str]],
) -> List[Tuple[int, int, List[str], List[str]]]:
    """合并重叠区间，确保同一段原文只被替换一次。"""
    ordered = sorted(spans, key=lambda item: (item[0], -item[1]))
    merged: List[Tuple[int, int, List[str], List[str]]] = []
    for start, end, field_name, digest in ordered:
        if merged and start < merged[-1][1]:
            last_start, last_end, last_fields, last_hashes = merged[-1]
            merged[-1] = (
                last_start,
                max(last_end, end),
                sorted(set(last_fields) | {field_name}),
                sorted(set(last_hashes) | {digest}),
            )
        else:
            merged.append((start, end, [field_name], [digest]))
    return merged


def redact_secrets(text: str, secrets: Mapping[str, str]) -> RedactionResult:
    """把可见文本中的 secret 明文替换为占位符，并返回统计。"""
    original = str(text or "")
    if not original.strip() or not secrets:
        return RedactionResult(original, False, 0, 0, (), ())

    spans = _find_spans(original, secrets)
    if not spans:
        return RedactionResult(original, False, 0, 0, (), ())

    merged = _merge_spans(spans)
    matched_chars = sum(end - start for start, end, _, _ in merged)
    fields = tuple(sorted({name for _, _, names, _ in merged for name in names}))
    value_hashes = tuple(sorted({digest for _, _, _, hashes in merged for digest in hashes}))
    hits = len(spans)

    # 可见文本几乎全部由秘密值构成时，直接换成安全回应。
    visible_length = len(original.strip())
    if visible_length and matched_chars / visible_length >= MASK_RATIO:
        return RedactionResult(SAFE_REPLY, True, hits, matched_chars, fields, value_hashes)

    pieces: List[str] = []
    cursor = 0
    for start, end, _, _ in merged:
        pieces.append(original[cursor:start])
        pieces.append(PLACEHOLDER)
        cursor = end
    pieces.append(original[cursor:])
    return RedactionResult("".join(pieces), True, hits, matched_chars, fields, value_hashes)
