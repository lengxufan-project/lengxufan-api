"""preferences 核心服务：extract_and_record + get_preferences_notes。"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from events.models import InitiatorKind
from features.preferences.config_loader import load_preferences_config
from features.preferences.extractor import extract_preferences
from features.preferences.store import PreferencesStore


def polarity_label(polarity: str) -> str:
    """把 polarity 转换成自然语言标签。"""
    p = str(polarity or "like").lower()
    return {
        "like": "喜欢",
        "dislike": "讨厌",
        "avoid": "不吃/避开",
    }.get(p, p)


def extract_and_record(
    *,
    user_id: str = "",
    char_entity_id: str = "",
    message: str,
    user_event_id: str = "",
    events_service: Any = None,
    store: Optional[PreferencesStore] = None,
    data_dir: Optional[str] = None,
    memory: Any = None,
) -> Dict[str, Any]:
    """处理一轮用户消息中的偏好提取与存储。

    返回：
    {
        "preferences_extracted": [...],
        "preferences_upserted": [...],
        "events_appended": [event_id...],
        "newly_created": [...],
    }
    """
    cfg = load_preferences_config()
    if not cfg.get("enabled", True):
        return {
            "preferences_extracted": [],
            "preferences_upserted": [],
            "events_appended": [],
            "newly_created": [],
        }

    store = store or PreferencesStore(data_dir=data_dir)
    extracted = extract_preferences(message, cfg=cfg)

    confidence_initial = float(cfg.get("confidence_initial", 0.4))
    confidence_bump = float(cfg.get("confidence_bump", 0.15))
    max_items = int(cfg.get("max_items", 30))

    upserted: List[Dict[str, Any]] = []
    newly_created: List[Dict[str, Any]] = []
    events_appended: List[str] = []

    for cand in extracted:
        target = str(cand.get("target_name", "")).strip()
        if not target:
            continue
        polarity = str(cand.get("polarity", "like"))
        category = str(cand.get("category", "other"))

        # 检查是否已存在
        existing_check = None
        owner_prefs = store.preferences_for(
            owner_user_id=str(user_id or ""),
            entity_id=str(char_entity_id or ""),
        )
        for ep in owner_prefs:
            if str(ep.get("target_name", "")) == target:
                existing_check = ep
                break

        before_confidence = float(existing_check.get("confidence", 0.0)) if existing_check else -1.0

        current = store.upsert_preference(
            target_name=target,
            polarity=polarity,
            category=category,
            confidence_initial=confidence_initial,
            confidence_bump=confidence_bump,
            source_event_id=str(user_event_id or ""),
            owner_user_id=str(user_id or ""),
            entity_id=str(char_entity_id or ""),
            max_items=max_items,
        )

        upserted.append(current)

        is_new = before_confidence < 0
        if is_new:
            newly_created.append(current)

        # 追加系统事件（仅新建偏好时追加；重复提及只更新 store）
        if is_new and events_service is not None:
            try:
                p_label = polarity_label(polarity)
                action_text = f"[preferences] 用户{user_id}表示{p_label}{target}"
                ev = events_service.append_event(
                    initiator="world",
                    initiator_kind=InitiatorKind.SYSTEM,
                    action=action_text,
                    action_type="preference_recorded",
                    thread_id="main",
                    payload={
                        "preference_id": current.get("preference_id"),
                        "target_name": target,
                        "polarity": polarity,
                        "category": category,
                        "owner_user_id": str(user_id or ""),
                        "entity_id": str(char_entity_id or ""),
                    },
                )
                ev_id = ev.event_id if hasattr(ev, "event_id") else str(ev.get("event_id", "")) if isinstance(ev, dict) else ""
                events_appended.append(ev_id)
            except Exception:
                pass

        # 可选 memory.remember（tags 含 preference）
        if memory is not None and is_new:
            try:
                mem_content = f"用户{user_id}表示{polarity_label(polarity)}{target}"
                memory.remember(
                    content=mem_content,
                    anchor={
                        "event_id": str(user_event_id or ""),
                        "quote": message[:120],
                        "speaker": str(user_id or ""),
                        "origin": "preferences",
                    },
                    tags=["preference"],
                    arousal=0.3,
                    salience=0.4,
                )
            except Exception:
                pass

    return {
        "preferences_extracted": [dict(c) for c in extracted],
        "preferences_upserted": upserted,
        "events_appended": events_appended,
        "newly_created": newly_created,
    }


def get_preferences_notes(
    *,
    user_id: str = "",
    entity_id: str = "",
    store: Optional[PreferencesStore] = None,
    data_dir: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """加载指定 owner 的偏好，供 prompt_builder 渲染。

    owner_user_id / entity_id 双重隔离。
    """
    store = store or PreferencesStore(data_dir=data_dir)
    prefs = store.preferences_for(
        owner_user_id=str(user_id or ""),
        entity_id=str(entity_id or ""),
    )
    # 按 confidence 降序，取前 10 条
    prefs.sort(key=lambda p: -float(p.get("confidence", 0.0)))
    notes: List[Dict[str, Any]] = []
    for p in prefs[:10]:
        notes.append({
            "target_name": p.get("target_name", ""),
            "polarity": p.get("polarity", "like"),
            "polarity_label": polarity_label(str(p.get("polarity", "like"))),
            "category": p.get("category", "other"),
            "confidence": round(float(p.get("confidence", 0.0)), 3),
        })
    return notes
