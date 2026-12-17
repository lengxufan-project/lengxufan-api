"""reflection 主服务层。

职责：
- maybe_reflect(entity_id, recent_events, recent_memories, current_turn) → 每 N 轮触发一次
  - 归纳重复出现的实体/偏好/关系变化（规则，不调 LLM）
  - 写 reflections.json + memory.remember(tag=reflection) + 低置信 cognition belief
  - 追加系统事件 reflection_created（白名单登记）
  - 重复归纳只更新 last_seen_turn 不重复建
  - 长期未再提及的反思按 decay_turns 标 faded（不删除）
"""
from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Mapping, Optional

import paths
from events.models import utcnow_iso
from features.reflection.config_loader import load_reflection_config
from features.reflection.store import ReflectionStore


def _get_store(data_dir: Optional[str] = None) -> ReflectionStore:
    return ReflectionStore(data_dir=data_dir)


def _collect_texts(recent_events: Iterable[Any], recent_memories: Iterable[Any]) -> List[str]:
    texts: List[str] = []
    for e in recent_events or []:
        if isinstance(e, dict):
            for k in ("action", "quote", "content"):
                v = e.get(k)
                if v:
                    texts.append(str(v))
        elif hasattr(e, "action"):
            texts.append(str(getattr(e, "action", "")))
    for m in recent_memories or []:
        if isinstance(m, dict):
            c = m.get("content")
            if c:
                texts.append(str(c))
        elif hasattr(m, "content"):
            texts.append(str(getattr(m, "content", "")))
    return texts


def _extract_common_entities(texts: List[str], cfg: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """规则：找短名词/短语出现 ≥ min_mentions_per_entity 次 → 归纳。"""
    rules = cfg.get("extraction_rules") or {}
    min_mentions = int(rules.get("min_mentions_per_entity", 2))

    # 取 2-6 字的重复片段（中文规则）
    freq: Dict[str, int] = {}
    for t in texts:
        t = str(t)
        for length in range(2, 7):
            for i in range(len(t) - length + 1):
                seg = t[i:i + length]
                if not seg.strip():
                    continue
                # 过滤过于泛化的词
                if seg in ("你好", "一起", "我们", "什么", "怎么样", "好的", "谢谢"):
                    continue
                freq[seg] = freq.get(seg, 0) + 1

    entities = []
    for seg, count in freq.items():
        if count >= min_mentions:
            entities.append({"entity": seg, "mentions": count})
    entities.sort(key=lambda e: e["mentions"], reverse=True)
    # 取 Top 3
    return entities[:3]


def maybe_reflect(
    *,
    entity_id: str,
    recent_events: Iterable[Any],
    recent_memories: Iterable[Any],
    current_turn: int,
    cfg: Optional[Mapping[str, Any]] = None,
    data_dir: Optional[str] = None,
    store: Optional[ReflectionStore] = None,
    events_service: Optional[Any] = None,
    memory_service: Optional[Any] = None,
) -> Dict[str, Any]:
    cfg = cfg or load_reflection_config()
    if not cfg.get("enabled", True):
        return {"triggered": False, "created": 0, "faded": 0}

    every = int(cfg.get("every_n_turns", 5))
    max_ref = int(cfg.get("max_reflections", 10))
    decay = int(cfg.get("decay_turns", 20))

    store = store or _get_store(data_dir)

    # faded 处理（每轮都可做）
    faded_count = store.mark_faded(decay, current_turn)

    # 每 N 轮触发一次
    if int(current_turn) % every != 0:
        return {"triggered": False, "created": 0, "faded": faded_count}

    texts = _collect_texts(recent_events, recent_memories)
    if len(texts) < 2:
        return {"triggered": True, "created": 0, "faded": faded_count, "reason": "texts_insufficient"}

    common = _extract_common_entities(texts, cfg)
    templates = cfg.get("templates") or {}
    created_count = 0

    existing = store.list_for_entity(entity_id, status="active", limit=max_ref)
    if len(existing) >= max_ref:
        return {"triggered": True, "created": 0, "faded": faded_count, "reason": "at_max_reflections"}

    for item in common:
        ent = item["entity"]
        tpl = templates.get("entity_recognition") or templates.get("default")
        content = str(tpl).replace("{entity}", ent)
        # 查重
        found = store.exists_by_content(entity_id, content)
        if found:
            store.bump_turn(found["reflection_id"], current_turn)
            continue

        # 取最近几个 event_id 当 source
        source_ids: List[str] = []
        for e in recent_events or []:
            if isinstance(e, dict):
                eid = e.get("event_id")
            else:
                eid = getattr(e, "event_id", None)
            if eid:
                source_ids.append(str(eid))
            if len(source_ids) >= 3:
                break

        rec = store.create(
            entity_id=entity_id,
            content=content,
            source_event_ids=source_ids,
            confidence=0.5,
            current_turn=current_turn,
        )
        created_count += 1

        # memory.remember（带锚点 event_id + quote）
        if memory_service is not None:
            try:
                anchor_event_id = source_ids[0] if source_ids else f"sys_ref_{os.urandom(4).hex}"
                memory_service.remember(
                    content=content,
                    anchor={
                        "event_id": anchor_event_id,
                        "quote": content[:60],
                        "origin": "reflection",
                        "reflection_id": rec["reflection_id"],
                    },
                    importance=0.45,
                    kind="semantic",
                    tags=("reflection",),
                )
            except Exception:
                pass

        # 追加系统事件 reflection_created
        if events_service is not None:
            try:
                events_service.append_event(
                    initiator=str(entity_id).split(":")[-1] if ":" in str(entity_id) else str(entity_id),
                    initiator_kind="system",
                    action=f"反思: {content[:40]}",
                    action_type="reflection_created",
                    thread_id="main",
                    payload={
                        "reflection_id": rec["reflection_id"],
                        "entity_id": entity_id,
                        "content": content,
                        "source_event_ids": source_ids,
                    },
                )
            except Exception:
                pass

    return {
        "triggered": True,
        "created": created_count,
        "faded": faded_count,
        "entities_found": common,
    }


def render_reflection_notes(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
    store: Optional[ReflectionStore] = None,
) -> List[str]:
    store = store or _get_store(data_dir)
    recs = store.list_for_entity(entity_id, status="active", limit=5)
    notes = [str(r.get("content") or "").strip() for r in recs]
    if notes:
        notes.append("[以上是你对过往对话的自发反思，只代表你当前的主观印象，可能有偏差。]")
    return notes
