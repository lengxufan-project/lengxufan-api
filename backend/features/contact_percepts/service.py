"""contact_percepts 薄服务层。"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from features.contact_percepts.config_loader import load_contact_config
from features.contact_percepts.store import (
    ContactPerceptStore,
    evaluate_consent,
)


def _get_store(data_dir: Optional[str] = None) -> ContactPerceptStore:
    return ContactPerceptStore(data_dir=data_dir)


def create_contact(
    *,
    party_a: str,
    party_b: str,
    contact_type: str,
    body_part: str = "",
    pressure: str = "medium",
    warmth: str = "normal",
    duration_minutes: float = 1.0,
    consent_state: str = "pending",
    source_event_id: str = "",
    data_dir: Optional[str] = None,
    store: Optional[ContactPerceptStore] = None,
) -> Dict[str, Any]:
    store = store or _get_store(data_dir)
    return store.create_contact(
        party_a=party_a,
        party_b=party_b,
        contact_type=contact_type,
        body_part=body_part,
        pressure=pressure,
        warmth=warmth,
        duration_minutes=duration_minutes,
        consent_state=consent_state,
        source_event_id=source_event_id,
    )


def end_contact(
    contact_id: str,
    *,
    data_dir: Optional[str] = None,
    store: Optional[ContactPerceptStore] = None,
) -> Optional[Dict[str, Any]]:
    store = store or _get_store(data_dir)
    return store.end_contact(contact_id)


def advance_contacts(
    *,
    minutes_elapsed: float,
    data_dir: Optional[str] = None,
    store: Optional[ContactPerceptStore] = None,
) -> List[Dict[str, Any]]:
    store = store or _get_store(data_dir)
    return store.advance_contacts(minutes_elapsed)


def get_contact_notes(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
    store: Optional[ContactPerceptStore] = None,
) -> List[str]:
    cfg = load_contact_config()
    if not cfg.get("enabled", True):
        return []
    store = store or _get_store(data_dir)
    return store.render_contact_notes(entity_id, cfg=cfg)


def list_active(
    *,
    entity_id: Optional[str] = None,
    data_dir: Optional[str] = None,
    store: Optional[ContactPerceptStore] = None,
) -> List[Dict[str, Any]]:
    store = store or _get_store(data_dir)
    return store.list_active(entity_id=entity_id)
