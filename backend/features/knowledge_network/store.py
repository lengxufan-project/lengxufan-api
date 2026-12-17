"""knowledge_network 追加式存储（JSONL）。

存储位置：paths.V2_DATA_DIR / "knowledge_edges.jsonl"（追加式，UTF-8，ensure_ascii=False）。

方向语义（代码注释写清，供上层理解）：
  edge.source_entity_id  → 听者 / 知情者（"这条信息归谁知道"）
  edge.target_entity_id  → 被知者 / 关系另一端（可以是 entity_id 或裸名 target_name）
  edge.speaker_entity_id → 谁说的这条信息（用于 introduced_by / recommended_to 的中介链）
  edge.edge_type         → knows / heard_of / introduced_by / recommended_to / uncertain_claim
  edge.visibility        → owner / public / character（owner 仅该用户侧可见；character 仅角色侧可见；public 两侧皆可见）

这是**追加式**存储，不会截断历史；每条 edge_id 唯一；同一 source/target/type 的重复提及
会追加一条新 edge（保留时间线），但 service 层可做"最新一条覆盖判定"。
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

import paths
from events.models import utcnow_iso


class KnowledgeNetworkStore:
    """追加式 JSONL 存储 + 内存索引（启动时全量加载，append 即持久化）。"""

    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "knowledge_edges.jsonl")
        self._lock = threading.RLock()
        self._edges: List[Dict[str, Any]] = []  # 全量内存快照（启动时加载）
        self._load()

    # ---- 底层 IO ----

    def _load(self) -> None:
        with self._lock:
            self._edges = []
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            self._edges.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
            except OSError:
                pass

    def _append_line(self, payload: Dict[str, Any]) -> None:
        with self._lock:
            try:
                with open(self._path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
            except OSError:
                pass

    # ---- 写接口 ----

    def record_edge(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str = "",
        target_name: str = "",
        edge_type: str,
        speaker_entity_id: str = "",
        source_event_id: str = "",
        quote: str = "",
        confidence: float = 0.35,
        visibility: str = "character",
        ttl_turns: Optional[int] = None,
        current_seq: Optional[int] = None,
    ) -> Dict[str, Any]:
        """追加一条 knowledge edge，返回完整 dict。

        不截断旧记录；同一 source/target/type 的重复提及独立成边。
        """
        if not str(source_entity_id or "").strip():
            raise ValueError("source_entity_id 不能为空")
        if not str(target_entity_id or target_name or "").strip():
            raise ValueError("target_entity_id 与 target_name 至少提供一个")

        edge_id = f"kedge_{uuid.uuid4().hex[:12]}"
        now = utcnow_iso()
        try:
            conf = max(0.05, min(0.99, float(confidence)))
        except (TypeError, ValueError):
            conf = 0.35
        vis = str(visibility or "character").strip().lower()
        if vis not in ("owner", "public", "character"):
            vis = "character"

        payload: Dict[str, Any] = {
            "edge_id": edge_id,
            "source_entity_id": str(source_entity_id).strip(),
            "target_entity_id": str(target_entity_id or "").strip(),
            "target_name": str(target_name or "").strip(),
            "edge_type": str(edge_type or "heard_of").strip(),
            "speaker_entity_id": str(speaker_entity_id or "").strip(),
            "source_event_id": str(source_event_id or "").strip(),
            "quote": str(quote or "")[:120],
            "confidence": conf,
            "visibility": vis,
            "created_at": now,
        }
        if ttl_turns is not None:
            try:
                payload["ttl_turns"] = max(1, int(ttl_turns))
            except (TypeError, ValueError):
                pass
        if current_seq is not None:
            try:
                payload["created_seq"] = int(current_seq)
            except (TypeError, ValueError):
                pass

        with self._lock:
            self._edges.append(payload)
        self._append_line(payload)
        return dict(payload)

    # ---- 读接口（统一入口）----

    def get_visible_edges_for(
        self,
        entity_id: str,
        owner_user_id: Optional[str] = None,
        limit: int = 8,
    ) -> List[Dict[str, Any]]:
        """**唯一有效边入口**：返回 entity_id 视角可见的边副本列表。

        归属过滤收敛于此（ExperienceRecall #100004227 约束）：
        禁止上层自行遍历 _edges 后 if visibility 过滤——必须走此单一契约。

        过滤规则：
        - entity_id 必须是 edge.source_entity_id（这条边属于该知情者）
        - visibility 必须是 "public"；或 visibility="character" 且 entity_id 是 character:*；
          或 visibility="owner" 且 owner_user_id 匹配（边内有 owner_user 元数据时）
        - 按 created_at 降序取最近 limit 条

        返回 list[dict]（副本，调用方改不了 store 内部状态）。
        """
        eid = str(entity_id or "").strip()
        if not eid:
            return []
        limit = max(1, min(100, int(limit)))

        with self._lock:
            visible: List[Dict[str, Any]] = []
            for e in self._edges:
                if str(e.get("source_entity_id") or "") != eid:
                    continue
                vis = str(e.get("visibility") or "character")
                # 归属判定（最小权限原则）
                if vis == "public":
                    pass  # 两侧皆可见
                elif vis == "character":
                    if not eid.startswith("character:"):
                        continue
                elif vis == "owner":
                    side_owner = str(e.get("owner_user_id") or "")
                    call_owner = str(owner_user_id or "").strip()
                    # 保守原则：没传 owner_user_id 时，owner 边一律不可见
                    if not call_owner:
                        continue
                    # 有 owner_user_id 但不匹配 → 不可见
                    if side_owner and side_owner != call_owner:
                        continue
                    # 没有 side_owner 元数据 → 不可见
                    if not side_owner:
                        continue
                else:
                    continue
                visible.append(dict(e))

        # 按 created_at 降序
        visible.sort(key=lambda d: str(d.get("created_at") or ""), reverse=True)
        return visible[:limit]

    def is_known(self, entity_id: str, target_name: str) -> bool:
        """entity_id 是否通过某条可见边认识 / 听说过 target_name。"""
        eid = str(entity_id or "").strip()
        tname = str(target_name or "").strip()
        if not eid or not tname:
            return False
        visible = self.get_visible_edges_for(entity_id, limit=200)
        for e in visible:
            # 匹配 target_entity_id 或 target_name
            if str(e.get("target_name") or "") == tname:
                return True
            if tname and tname in str(e.get("target_entity_id") or ""):
                return True
        return False

    def list_edges(
        self,
        *,
        source_entity_id: Optional[str] = None,
        edge_type: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        """调试 / 测试用：返回原始边副本（**不做 visibility 过滤**）。"""
        limit = max(1, min(2000, int(limit)))
        with self._lock:
            result = [dict(e) for e in self._edges]
        if source_entity_id:
            sid = str(source_entity_id).strip()
            result = [e for e in result if str(e.get("source_entity_id") or "") == sid]
        if edge_type:
            et = str(edge_type).strip()
            result = [e for e in result if str(e.get("edge_type") or "") == et]
        result.sort(key=lambda d: str(d.get("created_at") or ""), reverse=True)
        return result[:limit]

    def count(self) -> int:
        with self._lock:
            return len(self._edges)
