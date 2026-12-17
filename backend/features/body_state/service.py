"""body_state 薄服务层。"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from features.body_state.config_loader import load_body_config
from features.body_state.store import BodyStateStore


def _get_store(data_dir: Optional[str] = None) -> BodyStateStore:
    return BodyStateStore(data_dir=data_dir)


def apply_event_effect(
    *,
    entity_id: str,
    effect_key: str,
    body_part: Optional[str] = None,
    source_event_id: str = "",
    cause: str = "",
    data_dir: Optional[str] = None,
    store: Optional[BodyStateStore] = None,
) -> Dict[str, Any]:
    store = store or _get_store(data_dir)
    return store.apply_event_effects(
        entity_id,
        effect_key,
        body_part=body_part,
        source_event_id=source_event_id,
        cause=cause,
    )


def advance_body_state(
    *,
    entity_id: str,
    minutes_elapsed: float,
    weather_hint: str = "",
    data_dir: Optional[str] = None,
    store: Optional[BodyStateStore] = None,
) -> Dict[str, Any]:
    store = store or _get_store(data_dir)
    return store.advance_body_state(
        entity_id,
        minutes_elapsed,
        weather_hint=weather_hint,
    )


def get_body_notes(
    *,
    entity_id: str,
    weather_hint: str = "",
    data_dir: Optional[str] = None,
    store: Optional[BodyStateStore] = None,
) -> List[str]:
    cfg = load_body_config()
    if not cfg.get("enabled", True):
        return []
    store = store or _get_store(data_dir)
    return store.render_body_notes(entity_id, weather_hint=weather_hint, cfg=cfg)


def get_body_state(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
    store: Optional[BodyStateStore] = None,
) -> Dict[str, Any]:
    store = store or _get_store(data_dir)
    return store.get(entity_id)
