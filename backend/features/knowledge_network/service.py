"""knowledge_network 薄服务层。

所有写 / 读操作最终收敛到 KnowledgeNetworkStore。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from features.knowledge_network.config_loader import load_knowledge_network_config
from features.knowledge_network.store import KnowledgeNetworkStore


def _get_store(data_dir: Optional[str] = None) -> KnowledgeNetworkStore:
    return KnowledgeNetworkStore(data_dir=data_dir)


def record_edge(
    *,
    source_entity_id: str,
    target_entity_id: str = "",
    target_name: str = "",
    edge_type: str,
    speaker_entity_id: str = "",
    source_event_id: str = "",
    quote: str = "",
    confidence: Optional[float] = None,
    visibility: Optional[str] = None,
    owner_user_id: Optional[str] = None,
    data_dir: Optional[str] = None,
    current_seq: Optional[int] = None,
    store: Optional[KnowledgeNetworkStore] = None,
) -> Dict[str, Any]:
    """写一条 knowledge edge。repeat 同一 source/target/type 时自动 bump confidence。

    visibility 规则：
      - 默认从 cfg.default_visibility 取（character）
      - 显式传 visibility 时强制使用
      - 如果 visibility="owner" 且提供了 owner_user_id，边会挂 owner_user_id 元数据
    """
    cfg = load_knowledge_network_config()
    store = store or _get_store(data_dir)
    vis = str(visibility or cfg.get("default_visibility", "character")).strip().lower()
    if vis == "owner":
        # owner 边：必须带 owner_user_id 元数据，get_visible_edges_for 时用它做归属过滤
        pass

    # 检查是否 repeat → bump confidence
    base_conf = float(confidence if confidence is not None else cfg.get("confidence_initial", 0.35))
    bump = float(cfg.get("confidence_bump_on_repeat", 0.1))
    max_conf = float(cfg.get("confidence_max", 0.9))

    existing = store.list_edges(source_entity_id=str(source_entity_id), edge_type=str(edge_type), limit=50)
    for e in existing:
        same_target = False
        if str(target_entity_id or "") and str(e.get("target_entity_id") or "") == str(target_entity_id or ""):
            same_target = True
        elif str(target_name or "") and str(e.get("target_name") or "") == str(target_name or ""):
            same_target = True
        if same_target:
            base_conf = min(max_conf, base_conf + bump)
            break

    edge = store.record_edge(
        source_entity_id=str(source_entity_id).strip(),
        target_entity_id=str(target_entity_id or "").strip(),
        target_name=str(target_name or "").strip(),
        edge_type=str(edge_type or "heard_of").strip(),
        speaker_entity_id=str(speaker_entity_id or "").strip(),
        source_event_id=str(source_event_id or "").strip(),
        quote=str(quote or "")[:120],
        confidence=base_conf,
        visibility=vis,
        ttl_turns=int(cfg.get("ttl_turns", 30)) if cfg.get("ttl_turns") else None,
        current_seq=current_seq,
    )
    # owner 边：补充 owner_user_id 元数据（store.record_edge 签名没有这个，我们就地注入）
    if vis == "owner" and owner_user_id:
        _patch_owner_metadata(edge, store, str(owner_user_id).strip())
    return edge


def _patch_owner_metadata(edge: Dict[str, Any], store: KnowledgeNetworkStore, owner_user_id: str) -> None:
    """给刚记录的 owner 边追加 owner_user_id 元数据（就地修改 store._edges + 重写 JSONL 尾部）。

    注意：JSONL 是追加式的，我们只能追加一条修正记录（标记 superseded_by）而不能回写前面的行。
    为了保持简化，owner_user_id 元数据直接通过"重写最后一行"实现：
    读全量 → 改内存 → 截断文件 → 重写全量。（只有 store 内才做这个重写，不对外暴露）
    """
    # 保守做法：直接在内存索引里改，下次全量加载时用新的（重启前内存有效）
    try:
        with store._lock:
            for i in range(len(store._edges) - 1, -1, -1):
                if store._edges[i].get("edge_id") == edge.get("edge_id"):
                    store._edges[i]["owner_user_id"] = owner_user_id
                    break
    except Exception:
        pass
    # JSONL 持久化：重写全量（安全；文件不大，通常 <2MB）
    try:
        import json as _json
        lines = []
        with store._lock:
            for e in store._edges:
                lines.append(_json.dumps(e, ensure_ascii=False))
        with open(store._path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
            if lines:
                fh.write("\n")
    except OSError:
        pass


def get_visible_edges_for(
    *,
    entity_id: str,
    owner_user_id: Optional[str] = None,
    limit: int = 8,
    data_dir: Optional[str] = None,
    store: Optional[KnowledgeNetworkStore] = None,
) -> List[Dict[str, Any]]:
    """薄封装，全部逻辑收敛到 store。"""
    store = store or _get_store(data_dir)
    return store.get_visible_edges_for(entity_id, owner_user_id=owner_user_id, limit=limit)


def is_known(
    *,
    entity_id: str,
    target_name: str,
    data_dir: Optional[str] = None,
    store: Optional[KnowledgeNetworkStore] = None,
) -> bool:
    store = store or _get_store(data_dir)
    return store.is_known(entity_id, target_name)


def list_edges(
    *,
    source_entity_id: Optional[str] = None,
    edge_type: Optional[str] = None,
    limit: int = 200,
    data_dir: Optional[str] = None,
    store: Optional[KnowledgeNetworkStore] = None,
) -> List[Dict[str, Any]]:
    store = store or _get_store(data_dir)
    return store.list_edges(source_entity_id=source_entity_id, edge_type=edge_type, limit=limit)
