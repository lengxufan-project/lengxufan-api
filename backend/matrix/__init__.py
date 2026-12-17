"""理念矩阵生成器：网格合成 + 种子化生成 + 冲突自动连线。

边界：
- `compose` 纯计算，不读写任何存储；
- `generate` 只写 entities.json / relations.jsonl / matrix_stories.json，
  绝不写 v2 聊天事件链 events.jsonl，不推进场景钟，不写认知/记忆；
- 结构字段（type / slice_tags / archetype / seed / origin）由代码决定，
  LLM 只负责名字、身份细节、故事与冲突理由的具体化。
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import re
import tempfile
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from entities import EntityService, IdentityCore
from relations import RelationRecord, RelationService
from services.text_import import default_llm_client

MATRIX_CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "matrix_config.json"
)
MAX_SEED = 2 ** 31 - 1
ALLOWED_ENTITY_TYPES = frozenset({"character", "faction"})
RULE_CONFIDENCE = 0.5

LLM_SYSTEM_PROMPT = (
    "你是世界设定具体化器。根据给定的结构化切片与原型，写出一个角色或势力的具体设定，"
    "返回严格 JSON。只输出一个 JSON 对象，不要输出解释、Markdown 或代码块。"
    'schema: {"name":"","identity":"","story":{"title":"","summary":"",'
    '"dialogue_hint":"","conflict_reason":""},"confidence":0.0}'
    "不得改动 type、slice_tags、archetype、seed，也不要输出 schema 以外的字段。"
)


class MatrixError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MatrixStoryRepository:
    """矩阵故事独立存储；不进入事件哈希链。"""

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._loaded = False
        self._stories: List[Dict[str, Any]] = []

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if os.path.exists(self.file_path):
            with open(self.file_path, "r", encoding="utf-8-sig") as f:
                payload = json.load(f)
            raw = payload.get("stories") if isinstance(payload, Mapping) else None
            if isinstance(raw, list):
                self._stories = [dict(item) for item in raw if isinstance(item, Mapping)]
        self._loaded = True

    def all(self) -> List[Dict[str, Any]]:
        with self._lock:
            self._ensure_loaded()
            return [dict(item) for item in self._stories]

    def add_if_absent(self, story: Mapping[str, Any]) -> Tuple[Dict[str, Any], bool]:
        with self._lock:
            self._ensure_loaded()
            story_id = str(story.get("story_id") or "")
            for item in self._stories:
                if str(item.get("story_id") or "") == story_id:
                    return dict(item), False
            record = dict(story)
            stories = self._stories + [record]
            directory = os.path.dirname(self.file_path) or "."
            os.makedirs(directory, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(prefix=".matrix_", suffix=".json", dir=directory)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(
                        {"version": 1, "stories": stories},
                        f,
                        ensure_ascii=False,
                        indent=2,
                    )
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, self.file_path)
            finally:
                if os.path.exists(tmp_path):
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
            self._stories = stories
            return record, True


class MatrixService:
    def __init__(
        self,
        *,
        entities: EntityService,
        relations: RelationService,
        stories_file: str,
        config_path: Optional[str] = None,
        llm_client: Optional[Any] = None,
    ):
        self._entities = entities
        self._relations = relations
        self._stories = MatrixStoryRepository(stories_file)
        self._llm_client = llm_client or default_llm_client
        self._config = _load_config(config_path or MATRIX_CONFIG_PATH)
        self._lock = threading.RLock()

    # ---- 接口一：网格合成（纯计算） ----

    def compose(self, *, dimensions: Any) -> Dict[str, Any]:
        normalized = _validate_dimensions(dimensions)
        max_cells = int(self._config["max_cells"])

        cell_count = 1
        for dimension in normalized:
            cell_count *= len(dimension["options"])
        if cell_count > max_cells:
            raise MatrixError(
                f"组合格数 {cell_count} 超过上限 {max_cells}，请减少维度或选项", 400
            )

        cells: List[Dict[str, Any]] = []
        option_lists = [
            [dict(option, key=dimension["key"]) for option in dimension["options"]]
            for dimension in normalized
        ]
        for combination in itertools.product(*option_lists):
            slices = [
                {
                    "key": item["key"],
                    "value": item["value"],
                    "label": item["label"],
                }
                for item in combination
            ]
            cells.append(self._build_cell(slices))

        return {
            "cells": cells,
            "dimensions_echo": normalized,
            "cell_count": len(cells),
        }

    def _build_cell(self, slices: List[Dict[str, str]]) -> Dict[str, Any]:
        base_title = " · ".join(item["label"] for item in slices)
        archetypes = self._matching_archetypes("character", slices)
        labels = list(dict.fromkeys(item["label"] for item in archetypes))
        if len(labels) == 1:
            title = f"{base_title} → {labels[0]}"
        elif labels:
            title = f"{base_title} → {' / '.join(labels)}"
        else:
            title = base_title

        tension_rule = self._match_tension(slices)
        return {
            "cell_id": _cell_id(slices),
            "slices": slices,
            "title": title,
            "placeholder": f"在「{base_title}」的设定下，点击生成一个角色或势力。",
            "tension": (tension_rule or {}).get("tension_key") or "none",
        }

    # ---- 接口二：从矩阵生成单个实体 ----

    def generate(
        self,
        *,
        slices: Any,
        entity_type: str,
        seed: Any = None,
        use_llm: bool = True,
        dry_run: bool = False,
        tension_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        normalized_slices = _validate_slices(slices)
        entity_type = str(entity_type or "").strip().lower()
        if entity_type not in ALLOWED_ENTITY_TYPES:
            raise MatrixError("entity_type 只支持 character 或 faction", 400)

        if seed is None:
            seed_value = random.SystemRandom().randint(0, MAX_SEED)
        else:
            if isinstance(seed, bool) or not isinstance(seed, int):
                raise MatrixError("seed 必须是 0-2147483647 的整数", 400)
            if seed < 0 or seed > MAX_SEED:
                raise MatrixError("seed 必须是 0-2147483647 的整数", 400)
            seed_value = seed

        rng = random.Random(seed_value)
        archetype = self._select_archetype(entity_type, normalized_slices, rng)

        requested_tension = str(tension_key or "").strip()
        if requested_tension and requested_tension != "none":
            if not any(
                str(rule.get("tension_key") or "") == requested_tension
                for rule in self._config["tension_rules"]
            ):
                raise MatrixError(f"未知 tension_key: {requested_tension}", 400)
            tension_rule = next(
                rule for rule in self._config["tension_rules"]
                if str(rule.get("tension_key") or "") == requested_tension
            )
        else:
            tension_rule = self._match_tension(normalized_slices)

        generated_at = utcnow_iso()
        model = "rule"
        concrete: Dict[str, Any] = {}
        if use_llm:
            concrete = self._concretize_with_llm(
                entity_type=entity_type,
                slices=normalized_slices,
                archetype=archetype,
            )
            if concrete:
                model = "llm"

        name = str(concrete.get("name") or "").strip() or self._generate_name(
            entity_type, rng
        )
        story = self._build_story(
            archetype=archetype,
            name=name,
            concrete=concrete,
            tension_rule=tension_rule,
        )
        attributes = self._build_attributes(
            archetype=archetype,
            slices=normalized_slices,
            seed=seed_value,
            model=model,
            generated_at=generated_at,
            concrete=concrete,
        )

        with self._lock:
            existing = self._find_existing(entity_type, name)
            if existing is None:
                view = self._entities.create_entity(
                    entity_id=self._entity_id(entity_type, name),
                    entity_type=entity_type,
                    name=name,
                    gender=str(concrete.get("gender") or "未知"),
                    identity_core=IdentityCore(
                        real_name=name,
                        real_identity=(
                            str(concrete.get("identity") or "").strip()
                            or "矩阵生成占位身份，待权威登记。"
                        ),
                        verified=False,
                        source="matrix",
                    ),
                    secrets={},
                    public_attributes=attributes,
                    metadata={
                        "origin": "matrix",
                        "seed": seed_value,
                        "slice_tags": normalized_slices,
                        "archetype": {
                            "key": archetype["key"],
                            "label": archetype["label"],
                        },
                        "generated_at": generated_at,
                        "model": model,
                    },
                ) if not dry_run else {
                    "entity_id": self._entity_id(entity_type, name),
                    "entity_type": entity_type,
                    "name": name,
                    "gender": str(concrete.get("gender") or "未知"),
                    "has_secrets": False,
                    "public_attributes": attributes,
                }
            else:
                if dry_run:
                    view = dict(existing)
                else:
                    to_add = {
                        key: value for key, value in attributes.items()
                        if _is_empty(existing.get("public_attributes", {}).get(key))
                    }
                    view = self._entities.update_profile(
                        str(existing["entity_id"]),
                        public_attributes=to_add,
                        metadata={
                            "origin": "matrix",
                            "seed": seed_value,
                            "slice_tags": normalized_slices,
                            "archetype": {
                                "key": archetype["key"],
                                "label": archetype["label"],
                            },
                            "generated_at": generated_at,
                            "model": model,
                        },
                    )

            entity_id = str(view["entity_id"])
            relations = self._ensure_conflict_relation(
                entity_type=entity_type,
                entity_id=entity_id,
                tension_rule=tension_rule,
                story=story,
                slices=normalized_slices,
                dry_run=dry_run,
            )

            if not dry_run:
                story_payload = {
                    "story_id": _story_id(entity_id, seed_value, normalized_slices),
                    "entity_id": entity_id,
                    "seed": seed_value,
                    "origin": "matrix",
                    "slices": normalized_slices,
                    "archetype": {
                        "key": archetype["key"],
                        "label": archetype["label"],
                    },
                    "title": story["title"],
                    "summary": story["summary"],
                    "dialogue_hint": story["dialogue_hint"],
                    "conflict_reason": story["conflict_reason"],
                    "tension_key": str((tension_rule or {}).get("tension_key") or "none"),
                    "model": model,
                    "generated_at": generated_at,
                }
                self._stories.add_if_absent(story_payload)

        return {
            "entity": view,
            "archetype": {"key": archetype["key"], "label": archetype["label"]},
            "relations": relations,
            "story": story,
            "seed": seed_value,
            "parse_mode": model,
            "dry_run": bool(dry_run),
        }

    # ---- 原型 / 名称 / 故事 ----

    def _matching_archetypes(
        self,
        entity_type: str,
        slices: Sequence[Mapping[str, str]],
    ) -> List[Dict[str, Any]]:
        slice_map = {str(item["key"]): str(item["value"]) for item in slices}
        matches = []
        for archetype in self._config["archetypes"]:
            if str(archetype.get("entity_type") or "") != entity_type:
                continue
            conditions = archetype.get("conditions") or []
            if all(slice_map.get(str(item["key"])) == str(item["value"]) for item in conditions):
                matches.append(archetype)
        return matches

    def _select_archetype(
        self,
        entity_type: str,
        slices: Sequence[Mapping[str, str]],
        rng: random.Random,
    ) -> Dict[str, Any]:
        candidates = self._matching_archetypes(entity_type, slices)
        if candidates:
            weights = [max(0.001, float(item.get("weight", 1))) for item in candidates]
            return rng.choices(candidates, weights=weights, k=1)[0]
        fallback = dict(self._config["fallback"][entity_type])
        fallback["weight"] = 1
        return fallback

    def _generate_name(self, entity_type: str, rng: random.Random) -> str:
        pools = self._config["name_pools"][entity_type]
        if entity_type == "character":
            return rng.choice(pools["surnames"]) + rng.choice(pools["givens"])
        return rng.choice(pools["prefixes"]) + rng.choice(pools["suffixes"])

    def _build_story(
        self,
        *,
        archetype: Mapping[str, Any],
        name: str,
        concrete: Mapping[str, Any],
        tension_rule: Optional[Mapping[str, Any]],
    ) -> Dict[str, str]:
        template = dict(archetype.get("story") or {})
        llm_story = concrete.get("story") if isinstance(concrete.get("story"), Mapping) else {}
        default_conflict = str((tension_rule or {}).get("reason") or "")
        return {
            "title": str(llm_story.get("title") or template.get("title") or archetype["label"]),
            "summary": str(
                llm_story.get("summary")
                or template.get("summary")
                or f"{{name}}出现在「{archetype['label']}」的处境里。"
            ).replace("{name}", name),
            "dialogue_hint": str(
                llm_story.get("dialogue_hint") or template.get("dialogue_hint") or ""
            ),
            "conflict_reason": str(
                llm_story.get("conflict_reason")
                or template.get("conflict_reason")
                or default_conflict
            ),
        }

    def _build_attributes(
        self,
        *,
        archetype: Mapping[str, Any],
        slices: Sequence[Mapping[str, str]],
        seed: int,
        model: str,
        generated_at: str,
        concrete: Mapping[str, Any],
    ) -> Dict[str, Any]:
        attrs: Dict[str, Any] = dict(archetype.get("attributes") or {})
        identity = str(concrete.get("identity") or "").strip()
        if identity:
            attrs["identity_detail"] = identity
        attrs.update({
            "origin": "matrix",
            "seed": int(seed),
            "slice_tags": [dict(item) for item in slices],
            "archetype": {"key": archetype["key"], "label": archetype["label"]},
            "generated_at": generated_at,
            "model": model,
        })
        return attrs

    # ---- 关系与张力 ----

    def _match_tension(
        self,
        slices: Sequence[Mapping[str, str]],
    ) -> Optional[Dict[str, Any]]:
        for rule in self._config["tension_rules"]:
            when = rule.get("when") or {}
            for item in slices:
                if (
                    str(item["key"]) == str(when.get("key"))
                    and str(item["value"]) == str(when.get("value"))
                ):
                    return rule
        return None

    def _ensure_conflict_relation(
        self,
        *,
        entity_type: str,
        entity_id: str,
        tension_rule: Optional[Mapping[str, Any]],
        story: Mapping[str, str],
        slices: Sequence[Mapping[str, str]],
        dry_run: bool,
    ) -> List[Dict[str, Any]]:
        if not tension_rule:
            return []
        target_name = str(tension_rule.get("target_name") or "").strip()
        if not target_name:
            return []
        resolved = self._relations.resolve_target(target_name)
        relation_id = _conflict_relation_id(entity_id, target_name)
        record = RelationRecord(
            relation_id=relation_id,
            source_entity_id=entity_id,
            target_entity_id=(
                str(resolved["entity_id"]) if resolved is not None else None
            ),
            target_name=target_name,
            type="conflict",
            reason=str(story.get("conflict_reason") or tension_rule.get("reason") or ""),
            source_type=entity_type,
            target_type=(
                str(resolved.get("entity_type")) if resolved is not None else None
            ),
            source_anchor={
                "file": "<matrix>",
                "heading": str(tension_rule.get("tension_key") or "matrix"),
                "quote": " · ".join(str(item["label"]) for item in slices),
            },
            confidence=RULE_CONFIDENCE,
        )
        if dry_run:
            item = record.to_dict()
            item["duplicate"] = False
            return [item]
        stored, created = self._relations.add_if_absent(record)
        item = stored.to_dict()
        item["duplicate"] = not created
        return [item]

    # ---- LLM 具体化 ----

    def _concretize_with_llm(
        self,
        *,
        entity_type: str,
        slices: Sequence[Mapping[str, str]],
        archetype: Mapping[str, Any],
    ) -> Dict[str, Any]:
        payload = {
            "entity_type": entity_type,
            "slices": [dict(item) for item in slices],
            "archetype": {"key": archetype["key"], "label": archetype["label"]},
            "attributes": dict(archetype.get("attributes") or {}),
        }
        messages = [
            {"role": "system", "content": LLM_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
        for _ in range(2):
            try:
                raw = str(self._llm_client(messages) or "").strip()
            except Exception:
                continue
            if not raw:
                continue
            parsed = _extract_json(raw)
            normalized = _normalize_concrete(parsed)
            if normalized is not None:
                return normalized
        return {}

    # ---- 实体查找 ----

    def _find_existing(self, entity_type: str, name: str) -> Optional[Dict[str, Any]]:
        candidates = [
            view for view in self._entities.public_views()
            if view.get("entity_type") == entity_type and str(view.get("name")) == name
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda item: str(item.get("entity_id") or ""))
        return candidates[0]

    @staticmethod
    def _entity_id(entity_type: str, name: str) -> str:
        return f"{entity_type}:{_slugify(name)}"


# ---- 校验与辅助函数 ----


def _load_config(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception as exc:
        raise ValueError(f"矩阵配置读取失败: {path}: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise ValueError("矩阵配置必须是 JSON 对象")
    max_cells = payload.get("max_cells")
    if not isinstance(max_cells, int) or max_cells < 1:
        raise ValueError("矩阵配置 max_cells 必须是正整数")
    if not isinstance(payload.get("archetypes"), list):
        raise ValueError("矩阵配置 archetypes 必须是数组")
    if not isinstance(payload.get("tension_rules"), list):
        raise ValueError("矩阵配置 tension_rules 必须是数组")
    if not isinstance(payload.get("fallback"), Mapping):
        raise ValueError("矩阵配置 fallback 必须是对象")
    if not isinstance(payload.get("name_pools"), Mapping):
        raise ValueError("矩阵配置 name_pools 必须是对象")
    return dict(payload)


def _validate_dimensions(dimensions: Any) -> List[Dict[str, Any]]:
    if not isinstance(dimensions, list) or not dimensions:
        raise MatrixError("dimensions 必须是非空数组", 400)
    normalized: List[Dict[str, Any]] = []
    seen_keys = set()
    for index, dimension in enumerate(dimensions):
        if not isinstance(dimension, Mapping):
            raise MatrixError(f"dimensions[{index}] 必须是对象", 400)
        key = str(dimension.get("key") or "").strip()
        if not key:
            raise MatrixError(f"dimensions[{index}].key 不能为空", 400)
        if key in seen_keys:
            raise MatrixError(f"维度 key 重复: {key}", 400)
        seen_keys.add(key)
        label = str(dimension.get("label") or key).strip()
        options = dimension.get("options")
        if not isinstance(options, list) or not options:
            raise MatrixError(f"维度 {key} 的 options 必须是非空数组", 400)
        normalized_options: List[Dict[str, str]] = []
        seen_values = set()
        for option_index, option in enumerate(options):
            if not isinstance(option, Mapping):
                raise MatrixError(f"维度 {key} 的 options[{option_index}] 必须是对象", 400)
            value = str(option.get("value") or "").strip()
            if not value:
                raise MatrixError(f"维度 {key} 的 options[{option_index}].value 不能为空", 400)
            if value in seen_values:
                raise MatrixError(f"维度 {key} 的选项 value 重复: {value}", 400)
            seen_values.add(value)
            normalized_options.append({
                "value": value,
                "label": str(option.get("label") or value).strip(),
            })
        normalized.append({
            "key": key,
            "label": label,
            "options": normalized_options,
        })
    return normalized


def _validate_slices(slices: Any) -> List[Dict[str, str]]:
    if not isinstance(slices, list) or not slices:
        raise MatrixError("slices 必须是非空数组", 400)
    normalized: List[Dict[str, str]] = []
    seen_keys = set()
    for index, item in enumerate(slices):
        if not isinstance(item, Mapping):
            raise MatrixError(f"slices[{index}] 必须是对象", 400)
        key = str(item.get("key") or "").strip()
        value = str(item.get("value") or "").strip()
        if not key or not value:
            raise MatrixError(f"slices[{index}] 的 key/value 不能为空", 400)
        if key in seen_keys:
            raise MatrixError(f"slices 的 key 重复: {key}", 400)
        seen_keys.add(key)
        normalized.append({
            "key": key,
            "value": value,
            "label": str(item.get("label") or value).strip(),
        })
    return normalized


def _cell_id(slices: Sequence[Mapping[str, str]]) -> str:
    canonical = json.dumps(
        sorted((str(item["key"]), str(item["value"])) for item in slices),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "cell_" + hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:12]


def _story_id(
    entity_id: str,
    seed: int,
    slices: Sequence[Mapping[str, str]],
) -> str:
    canonical = json.dumps(
        [entity_id, int(seed), sorted((str(item["key"]), str(item["value"])) for item in slices)],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "story_" + hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:16]


def _conflict_relation_id(entity_id: str, target_name: str) -> str:
    canonical = f"{entity_id}|{target_name}|conflict"
    return "rel_" + hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:16]


def _slugify(name: str) -> str:
    chars = [
        ch if (ch.isalnum() or ch in {"_", "-"}) else "_"
        for ch in str(name).strip()
    ]
    slug = re.sub(r"_+", "_", "".join(chars)).strip("_-")
    return (slug or "entity_" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:10])[:40]


def _extract_json(raw: str) -> Optional[Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None


def _normalize_concrete(payload: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(payload, Mapping):
        return None
    name = str(payload.get("name") or "").strip()
    if not name:
        return None
    story = payload.get("story")
    normalized_story = story if isinstance(story, Mapping) else {}
    return {
        "name": name,
        "identity": str(payload.get("identity") or "").strip(),
        "gender": str(payload.get("gender") or "").strip(),
        "story": {
            "title": str(normalized_story.get("title") or "").strip(),
            "summary": str(normalized_story.get("summary") or "").strip(),
            "dialogue_hint": str(normalized_story.get("dialogue_hint") or "").strip(),
            "conflict_reason": str(normalized_story.get("conflict_reason") or "").strip(),
        },
    }


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict)):
        return len(value) == 0
    return False
