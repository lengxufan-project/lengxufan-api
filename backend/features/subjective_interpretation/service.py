"""subjective_interpretation 主服务层。

职责：
1) 根据 char 选 profile → 从 subject 里检测类别 → 套模板 → 生成 interpretation；
2) 追加写 interpretations.jsonl；
3) 可选：写一条低置信 cognition belief（anchor=source_event_id）。
"""
from __future__ import annotations

import os
import random
from typing import Any, Dict, List, Mapping, Optional

import paths
from features.subjective_interpretation.config_loader import (
    detect_subject_category,
    get_profile,
    load_interpretation_config,
)
from features.subjective_interpretation.store import InterpretationStore


def _get_store(data_dir: Optional[str] = None) -> InterpretationStore:
    return InterpretationStore(data_dir=data_dir)


def interpret(
    *,
    entity_id: str,
    subject_text: str,
    source_event_id: str = "",
    profile_key: str = "",
    data_dir: Optional[str] = None,
    store: Optional[InterpretationStore] = None,
    cognition_service: Optional[Any] = None,
    cfg: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    cfg = cfg or load_interpretation_config()
    if not cfg.get("enabled", True):
        return {"interpretation": "", "confidence": 0.0}

    profile = get_profile(profile_key or str(entity_id or "").split(":")[-1], cfg)
    cat = detect_subject_category(subject_text, cfg)
    templates = profile.get("templates") or {}
    tpl_list = templates.get(cat) or templates.get("default") or ["没什么特别的"]

    # 规则驱动：用 subject 里关键词替换模板占位，或直接取一条
    subject = str(subject_text or "").strip()
    tpl = random.choice(tpl_list) if isinstance(tpl_list, list) else str(tpl_list)
    interpretation = tpl.replace("{subject}", subject[:12]) if "{subject}" in tpl else f"{subject}: {tpl}"

    per_conf = (cfg.get("confidence") or {}).get("per_profile") or {}
    try:
        confidence = float(per_conf.get(profile_key or "default", per_conf.get("default", 0.5)))
    except (TypeError, ValueError):
        confidence = 0.5

    store = store or _get_store(data_dir)
    record = store.record(
        entity_id=entity_id,
        subject=subject[:80],
        interpretation=interpretation,
        confidence=confidence,
        source_event_id=source_event_id,
        profile_id=profile_key or str(entity_id or "").split(":")[-1],
    )

    # 写低置信 cognition belief
    if cognition_service is not None and confidence < 0.5:
        try:
            cognition_service.record_belief(
                subject_id=entity_id,
                content=interpretation,
                confidence=confidence,
                anchor_event_id=source_event_id,
            )
        except Exception:
            pass

    return record


def render_subjective_notes(
    *,
    entity_id: str,
    data_dir: Optional[str] = None,
    store: Optional[InterpretationStore] = None,
) -> List[str]:
    """给 prompt 用的语义化 notes（无 confidence 数字）。"""
    store = store or _get_store(data_dir)
    recs = store.list_for_entity(entity_id, limit=5)
    notes: List[str] = []
    for r in recs:
        notes.append(str(r.get("interpretation") or "").strip())
    # 铁律：主观推测，可能不准确
    if notes:
        notes.append("[注意：以上是你从自身视角对当下场景的主观感受，可能有偏差，不得完全当真。]")
    return notes
