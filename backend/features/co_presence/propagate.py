"""co_presence 核心：发现同场景在场者 + 执行公开对话传播。

传播规则：
- 只传播公开行为/明说内容（不传播角色内部 belief/记忆/秘密）
- 只向"在场第三方"角色传播
- 不同地点角色不收到边
- 重复传播按 source_event_id dedup，不无限追加
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from events.models import InitiatorKind
from features.co_presence.config_loader import load_co_presence_config
from features.knowledge_network.service import list_edges as kn_list_edges, record_edge as kn_record_edge


def find_co_present_entities(
    *,
    scene_location: str,
    current_char_entity_id: str = "",
    user_entity_id: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
) -> List[str]:
    """发现同场景在场角色 entity_id 列表（排除当前主角和用户）。

    来源：
    1. cfg.scene_members[scene_location] 配置化在场角色
    2. 过滤掉 current_char_entity_id（当前主角不需要"听到"自己说的话）
    3. 过滤掉 user_entity_id（用户不是角色）

    返回 entity_id 列表。空列表表示只有 1 个角色在场。
    """
    config = cfg or load_co_presence_config()
    members = (config.get("scene_members") or {}).get(str(scene_location or "")) or []

    excluded = {str(current_char_entity_id or ""), str(user_entity_id or "")}

    results: List[str] = []
    for m in members:
        eid = str(m or "").strip()
        if not eid:
            continue
        if eid in excluded:
            continue
        results.append(eid)

    return results


def _already_propagated(
    *,
    target_entity_id: str,
    source_event_id: str,
    edge_type: str,
    data_dir: Optional[str] = None,
) -> bool:
    """检查该 target 是否已收到来自 source_event_id 的同类型传播（dedup）。"""
    if not source_event_id:
        return False
    existing = kn_list_edges(
        source_entity_id=str(target_entity_id),
        edge_type=edge_type,
        data_dir=data_dir,
        limit=50,
    )
    for e in existing:
        if str(e.get("source_event_id") or "") == str(source_event_id):
            return True
    return False


def discover_and_propagate(
    *,
    scene_location: str,
    speaker_entity_id: str = "",
    current_char_entity_id: str = "",
    user_entity_id: str = "",
    user_message: str = "",
    user_event_id: str = "",
    events_service: Any = None,
    data_dir: Optional[str] = None,
    current_seq: Optional[int] = None,
) -> Dict[str, Any]:
    """主入口：发现同场景在场者，执行传播。

    返回：
    {
        "co_present_found": [entity_id...],
        "edges_created": [...],
        "edges_skipped_dedup": [...],
        "events_appended": [...],
    }
    """
    cfg = load_co_presence_config()
    if not cfg.get("enabled", True):
        return {
            "co_present_found": [],
            "edges_created": [],
            "edges_skipped_dedup": [],
            "events_appended": [],
        }

    co_present = find_co_present_entities(
        scene_location=scene_location,
        current_char_entity_id=current_char_entity_id,
        user_entity_id=user_entity_id,
        cfg=cfg,
    )

    if not co_present:
        return {
            "co_present_found": [],
            "edges_created": [],
            "edges_skipped_dedup": [],
            "events_appended": [],
        }

    edge_type = str(cfg.get("edge_type", "public_scene_mention"))
    visibility = str(cfg.get("visibility", "public"))
    confidence = float(cfg.get("confidence", 0.35))
    max_edges = int(cfg.get("max_edges_per_propagation", 5))

    edges_created: List[Dict[str, Any]] = []
    edges_skipped: List[str] = []
    events_appended: List[str] = []

    # 对每个在场第三方角色，写一条 from=说话者(=current_char 或 user) → to=第三方 的有向边
    for target_eid in co_present[:max_edges]:
        # dedup: 该 target 是否已收到同 source_event_id 的传播
        if cfg.get("dedup_by_source_event", True) and _already_propagated(
            target_entity_id=target_eid,
            source_event_id=str(user_event_id or ""),
            edge_type=edge_type,
            data_dir=data_dir,
        ):
            edges_skipped.append(target_eid)
            continue

        # 写边：source_entity_id = target_eid（这条边属于"被传播者"），
        # speaker_entity_id = 谁在说（= current_char 或 user）
        # target_name/target_entity_id = 被传播的内容主体
        content_target = ""
        # 简单策略：取消息中第一个非停用词的名词性短语作为传播内容主体
        msg = str(user_message or "").strip()
        if msg:
            content_target = msg[:30]  # 取前 30 字作为传播内容摘要

        edge = kn_record_edge(
            source_entity_id=target_eid,  # 这条边归 target 所有
            target_entity_id="",
            target_name=content_target or f"{speaker_entity_id}公开说话",
            edge_type=edge_type,
            speaker_entity_id=str(speaker_entity_id or current_char_entity_id or ""),
            source_event_id=str(user_event_id or ""),
            quote=str(user_message or "")[:120],
            confidence=confidence,
            visibility=visibility,
            data_dir=data_dir,
            current_seq=current_seq,
        )
        edges_created.append(edge)

    # 如果创建了边，追加一条系统事件（批量，避免链膨胀）
    if edges_created and events_service is not None:
        try:
            ev = events_service.append_event(
                initiator="world",
                initiator_kind=InitiatorKind.SYSTEM,
                action=f"[co_presence] {len(edges_created)} 个在场角色听到了对话",
                action_type="scene_overheard",
                thread_id="main",
                payload={
                    "co_present": co_present,
                    "scene_location": str(scene_location or ""),
                    "edge_type": edge_type,
                    "source_event_id": str(user_event_id or ""),
                    "edge_count": len(edges_created),
                },
            )
            ev_id = ev.event_id if hasattr(ev, "event_id") else str(ev.get("event_id", "")) if isinstance(ev, dict) else ""
            if ev_id:
                events_appended.append(ev_id)
        except Exception:
            pass

    return {
        "co_present_found": co_present,
        "edges_created": edges_created,
        "edges_skipped_dedup": edges_skipped,
        "events_appended": events_appended,
    }


def get_co_presence_notes(
    *,
    entity_id: str,
    limit: int = 5,
    data_dir: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """加载指定 entity 的 overheard 边，供 prompt 渲染。

    不展示 event_id / confidence 数字 / 原始 visibility 枚举。
    """
    cfg = load_co_presence_config()
    edge_type = str(cfg.get("edge_type", "public_scene_mention"))

    from features.knowledge_network.service import get_visible_edges_for
    edges = get_visible_edges_for(
        entity_id=str(entity_id or ""),
        limit=max(1, min(10, limit)),
        data_dir=data_dir,
    )
    # 过滤：只取 co_presence 的 edge_type
    overheard = [e for e in edges if str(e.get("edge_type") or "") == edge_type]

    notes: List[Dict[str, Any]] = []
    for e in overheard:
        notes.append({
            "quote": str(e.get("quote") or ""),
            "target_name": str(e.get("target_name") or ""),
        })
    return notes
