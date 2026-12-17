"""TextImportService —— 规则解析优先，LLM 失败自动降级。"""
from __future__ import annotations

import hashlib
import threading
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from entities import EntityService, IdentityCore

from .applier import apply_parsed
from .ledger import ImportLedger
from .parsers import (
    _anchor_for_text,
    _extract_json,
    _infer_type,
    _normalize_payload,
    _parse_key_value,
    _parse_relation_line,
)
from .validators import (
    LLM_SYSTEM_PROMPT,
    MAX_FILE_CHARS,
    MAX_FILES,
    MAX_TOTAL_CHARS,
    RULE_CONFIDENCE,
    default_llm_client,
)


class TextImportError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


class TextImportService:
    def __init__(
        self,
        *,
        entities: EntityService,
        relations: Any,
        ledger_file: str,
        llm_client: Optional[Callable[[Sequence[Mapping[str, str]]], str]] = None,
    ):
        self._entities = entities
        self._relations = relations
        self._ledger = ImportLedger(ledger_file)
        self._llm_client = llm_client or default_llm_client
        self._lock = threading.RLock()

    def parse_text(
        self,
        *,
        files: Any,
        use_llm: bool = True,
        batch_note: str = "",
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        normalized = self._validate_files(files)
        total_chars = sum(len(item["content"]) for item in normalized)
        if total_chars > MAX_TOTAL_CHARS:
            raise TextImportError(
                f"总字符数超过上限 {MAX_TOTAL_CHARS}（实际 {total_chars}），前端请分批导入",
                413,
            )

        skipped: List[Dict[str, str]] = []
        issues: List[Dict[str, Any]] = []
        entity_items: Dict[str, Dict[str, Any]] = {}
        relation_items: Dict[str, Dict[str, Any]] = {}
        new_relation_ids: set = set()
        modes: List[str] = []

        with self._lock:
            for file_item in normalized:
                name = file_item["name"]
                content = file_item["content"]
                content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

                if self._ledger.has(name, content_hash):
                    skipped.append({
                        "name": name,
                        "reason": "同 name+hash 已导入，跳过（幂等）",
                    })
                    continue

                parsed = None
                parse_mode = "rule"
                if use_llm:
                    parsed = self._parse_with_llm(name, content, issues)
                    if parsed is not None:
                        parse_mode = "llm"

                if parsed is None:
                    parsed = self._parse_with_rules(name, content)
                    parse_mode = "rule"
                    if use_llm:
                        issues.append({
                            "code": "llm_degraded",
                            "file": name,
                            "message": "LLM JSON 解析失败（已重试一次），已降级为规则解析",
                        })

                if not parsed["entities"] and not parsed["relations"]:
                    skipped.append({
                        "name": name,
                        "reason": "未解析出实体或关系",
                    })
                    continue

                modes.append(parse_mode)
                created_entities, created_relations = apply_parsed(
                    entities_service=self._entities,
                    relations_service=self._relations,
                    file_name=name,
                    batch_note=batch_note,
                    parsed=parsed,
                    entity_items=entity_items,
                    relation_items=relation_items,
                    new_relation_ids=new_relation_ids,
                    issues=issues,
                    persist=not dry_run,
                )
                if not dry_run:
                    self._ledger.add(
                        name,
                        content_hash,
                        parse_mode=parse_mode,
                        entities=created_entities,
                        relations=created_relations,
                    )

        overall_mode = "llm" if modes and all(mode == "llm" for mode in modes) else "rule"
        return {
            "imported": {
                "entities": len(entity_items),
                "relations": len(new_relation_ids),
            },
            "skipped": skipped,
            "issues": issues,
            "items": {
                "entities": list(entity_items.values()),
                "relations": list(relation_items.values()),
            },
            "parse_mode": overall_mode,
            "dry_run": dry_run,
            "persisted": not dry_run,
        }

    # ---- 输入校验 ----

    @staticmethod
    def _validate_files(files: Any) -> List[Dict[str, str]]:
        if not isinstance(files, list) or not files:
            raise TextImportError("files 必须是非空数组", 400)
        if len(files) > MAX_FILES:
            raise TextImportError(
                f"单请求最多 {MAX_FILES} 个文件（实际 {len(files)}），前端请分批导入",
                413,
            )
        normalized: List[Dict[str, str]] = []
        for index, item in enumerate(files):
            if not isinstance(item, Mapping):
                raise TextImportError(f"files[{index}] 必须是对象", 400)
            name = str(item.get("name") or "").strip()
            if not name:
                raise TextImportError(f"files[{index}].name 不能为空", 400)
            content = item.get("content")
            if not isinstance(content, str):
                raise TextImportError(f"files[{index}].content 必须是字符串", 400)
            if len(content) > MAX_FILE_CHARS:
                raise TextImportError(
                    f"文件 {name} 超过单文件上限 {MAX_FILE_CHARS} 字符"
                    f"（实际 {len(content)}），请拆分后再导入",
                    413,
                )
            normalized.append({"name": name, "content": content})
        return normalized

    # ---- LLM 解析 ----

    def _parse_with_llm(
        self,
        file_name: str,
        content: str,
        issues: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        messages = [
            {"role": "system", "content": LLM_SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ]
        for attempt in range(2):
            try:
                raw = str(self._llm_client(messages) or "").strip()
            except Exception as exc:
                issues.append({
                    "code": "llm_call_failed",
                    "file": file_name,
                    "message": f"第 {attempt + 1} 次 LLM 调用失败: {exc}",
                })
                continue
            if not raw:
                continue
            payload = _extract_json(raw)
            normalized = _normalize_payload(payload)
            if normalized is not None:
                return self._attach_anchors(file_name, content, normalized)
        return None

    # ---- 规则解析 ----

    def _parse_with_rules(self, file_name: str, content: str) -> Dict[str, Any]:
        import re as _re

        entities: List[Dict[str, Any]] = []
        relations: List[Dict[str, Any]] = []
        lines = content.splitlines()
        h1_indexes = [
            index for index, line in enumerate(lines)
            if _re.match(r"^#\s+\S", line)
        ]
        for position, start in enumerate(h1_indexes):
            end = h1_indexes[position + 1] if position + 1 < len(h1_indexes) else len(lines)
            block = lines[start:end]
            title = _re.sub(r"^#\s+", "", block[0]).strip()
            name = _re.sub(r"[（(]\s*势力\s*[)）]", "", title).strip()
            if not name:
                continue
            parsed_entity = {
                "name": name,
                "type": _infer_type(name, ""),
                "race": "",
                "moral_spectrum": "",
                "faction": "",
                "attributes": {},
                "confidence": RULE_CONFIDENCE,
            }
            section = ""
            for raw_line in block[1:]:
                stripped = raw_line.strip()
                heading_match = _re.match(r"^##\s+(.+)$", stripped)
                if heading_match:
                    section = heading_match.group(1).strip()
                    continue
                if not stripped or stripped.startswith("#"):
                    continue
                if section in {"种族", "道德光谱", "隶属势力", "类型"}:
                    value = stripped.lstrip("-* ").strip()
                    if section == "种族":
                        parsed_entity["race"] = value
                    elif section == "道德光谱":
                        parsed_entity["moral_spectrum"] = value
                    elif section == "隶属势力":
                        parsed_entity["faction"] = value
                    else:
                        parsed_entity["type"] = _infer_type(name, value)
                    continue
                if section in {"属性", "属性列表"}:
                    key, value = _parse_key_value(stripped)
                    if key:
                        if key in {"种族", "race"}:
                            parsed_entity["race"] = value
                        elif key in {"道德光谱", "moral_spectrum"}:
                            parsed_entity["moral_spectrum"] = value
                        elif key in {"隶属势力", "faction"}:
                            parsed_entity["faction"] = value
                        else:
                            parsed_entity["attributes"][key] = value
                    continue
                if section.startswith("关系"):
                    relation = _parse_relation_line(stripped, name)
                    if relation:
                        relations.append(relation)
            entities.append(parsed_entity)

        return self._attach_anchors(
            file_name,
            content,
            {"entities": entities, "relations": relations},
        )

    # ---- 附加锚点 ----

    def _attach_anchors(
        self,
        file_name: str,
        content: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        for entity in payload["entities"]:
            entity["source_anchor"] = _anchor_for_text(
                file_name, content, str(entity.get("name") or "")
            )
        for relation in payload["relations"]:
            relation["source_anchor"] = _anchor_for_text(
                file_name,
                content,
                str(relation.get("source") or ""),
                fallback=f"{relation.get('source')} -> {relation.get('target')}",
            )
        return payload
