"""shadow_entities JSON 存储（全量 load/save，UTF-8，ensure_ascii=False）。

存储位置：paths.V2_DATA_DIR / "shadow_entities.json"。

硬约束：本 store **默认** 绝不直接写入 / 修改 authority entities.json / relations.jsonl；
转正 Gate 必须走 service.approve_promotion 显式调用。本 store 只记录状态 + 影子数据。
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from typing import Any, Dict, List, Optional

import paths
from events.models import utcnow_iso


class ShadowEntitiesStore:
    """shadow entities 全量 JSON 存储。"""

    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "shadow_entities.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {"version": 1, "shadows": []}
        self._load()

    # ---- 底层 IO ----

    def _load(self) -> None:
        with self._lock:
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict) and "shadows" in raw:
                    self._data = raw
                elif isinstance(raw, list):
                    self._data = {"version": 1, "shadows": raw}
            except (OSError, json.JSONDecodeError):
                pass
            # authority 归一化迁移（启动时执行一次，仅限纯数据迁移不改事件链）
            self._migrate_authorities_if_needed()
            # Part 1-1 启动时合并重叠名字（前缀/后缀包含的影子合并成一个）
            self._merge_overlapping_names_if_needed()

    def _migrate_authorities_if_needed(self) -> None:
        """对已存在 shadow 执行 normalized_authority_map 归一化。

        旧值（user_message / raw 旧值）→ 标准枚举（character_mention / user_lore / system / character_mention 默认）。
        归一化后若与原值不同，保存原值到 shadow.metadata.original_authority 供溯源。
        只做纯数据迁移，不触发事件链。
        """
        try:
            from features.shadow_entities.config_loader import normalize_authority, load_shadow_entities_config
            cfg = load_shadow_entities_config()
            changed = False
            for s in self._data.get("shadows", []):
                raw_authority = str(s.get("authority") or "")
                if not raw_authority:
                    continue
                norm = normalize_authority(raw_authority, cfg)
                if norm != raw_authority:
                    s["authority"] = norm
                    # 归一化 authorities 列表
                    old_list = s.get("authorities") or []
                    norm_list = []
                    for a in old_list:
                        na = normalize_authority(str(a), cfg)
                        if na not in norm_list:
                            norm_list.append(na)
                    s["authorities"] = norm_list or [norm]
                    # 溯源字段
                    meta = s.get("metadata") or {}
                    if isinstance(meta, dict):
                        meta.setdefault("original_authority", raw_authority)
                        s["metadata"] = meta
                    changed = True
            if changed:
                self._data["version"] = max(int(self._data.get("version", 1)), 2)
                self._save()
        except Exception:
            # 迁移失败不阻塞 store 初始化
            pass

    def _merge_overlapping_names_if_needed(self) -> None:
        """启动时：扫描 shadows，把前缀/后缀包含关系的影子合并。

        典型案例：同时存在 "陆华" 和 "陆华望" → 合并成一个 "陆华望"，
        "陆华" 放进 aliases，累积 mention_count / confidence / source_events。
        纯数据迁移；不改 events.jsonl；失败不阻塞。
        """
        try:
            shadows = self._data.get("shadows") or []
            if len(shadows) <= 1:
                return
            changed = False
            merged_ids: set = set()

            # 两两检查（O(n²)，影子数量小）
            for i in range(len(shadows)):
                if shadows[i].get("shadow_id") in merged_ids:
                    continue
                for j in range(i + 1, len(shadows)):
                    if shadows[j].get("shadow_id") in merged_ids:
                        continue
                    s1 = shadows[i]
                    s2 = shadows[j]
                    name1 = str(s1.get("name") or "").strip()
                    name2 = str(s2.get("name") or "").strip()
                    if not name1 or not name2 or name1 == name2:
                        continue
                    overlap = self._name_overlap_relation(name1, name2)
                    if overlap == "none":
                        continue
                    # overlap == "prefix" 表示短的是长的前缀；"suffix" 表示短的是长的后缀
                    # 短的合并进长的
                    short = s1 if len(name1) < len(name2) else s2
                    long_s = s2 if len(name1) < len(name2) else s1
                    long_name = str(long_s.get("name") or "")
                    short_name = str(short.get("name") or "")
                    # 合并：累积 mention_count / confidence / authorities / source_events
                    long_s["mention_count"] = int(long_s.get("mention_count", 0)) + int(short.get("mention_count", 0))
                    long_s["confidence"] = min(0.95, float(long_s.get("confidence", 0.0)) + float(short.get("confidence", 0.0)) * 0.3)
                    # authorities 合并去重
                    existing_auths = long_s.get("authorities") or []
                    for a in (short.get("authorities") or [short.get("authority")]):
                        if a and str(a) not in existing_auths:
                            existing_auths.append(str(a))
                    long_s["authorities"] = [a for a in existing_auths if a]
                    if long_s.get("authority"):
                        long_s["authority"] = long_s["authorities"][0]
                    # source_events 合并去重（最多 50）
                    long_evs = long_s.get("source_events") or []
                    for ev in (short.get("source_events") or []):
                        if ev and str(ev) not in long_evs:
                            long_evs.append(str(ev))
                    long_s["source_events"] = long_evs[:50]
                    # source_entity_ids 合并去重（最多 10）
                    long_ids = long_s.get("source_entity_ids") or []
                    for sid in (short.get("source_entity_ids") or []):
                        if sid and str(sid) not in long_ids:
                            long_ids.append(str(sid))
                    long_s["source_entity_ids"] = long_ids[:10]
                    # details 合并去重（最多 10）
                    long_details = long_s.get("details") or []
                    for d in (short.get("details") or []):
                        if d and str(d) not in long_details:
                            long_details.append(str(d))
                    long_s["details"] = long_details[:10]
                    # 短名放进 aliases（去重）
                    aliases = long_s.get("aliases") or []
                    if short_name and short_name not in aliases:
                        aliases.append(short_name)
                    long_s["aliases"] = aliases
                    # 取较新的 last_seen
                    if str(short.get("last_seen") or "") > str(long_s.get("last_seen") or ""):
                        long_s["last_seen"] = short.get("last_seen")
                    if str(short.get("first_seen") or "") < str(long_s.get("first_seen") or ""):
                        long_s["first_seen"] = short.get("first_seen")
                    merged_ids.add(short.get("shadow_id"))
                    changed = True
            if changed:
                # 过滤掉已合并的短名影子
                self._data["shadows"] = [s for s in shadows if s.get("shadow_id") not in merged_ids]
                self._data["version"] = max(int(self._data.get("version", 1)), 3)
                self._save()
        except Exception:
            pass

    @staticmethod
    def _name_overlap_relation(name_a: str, name_b: str) -> str:
        """判断两个名字是否存在前缀/后缀包含关系。

        返回："prefix" | "suffix" | "none"
        prefix: 短的是长的前缀
        suffix: 短的是长的后缀
        """
        a = str(name_a or "").strip()
        b = str(name_b or "").strip()
        if not a or not b or a == b:
            return "none"
        shorter, longer = (a, b) if len(a) < len(b) else (b, a)
        if longer.startswith(shorter):
            return "prefix"
        if longer.endswith(shorter):
            return "suffix"
        return "none"

    def _save(self) -> None:
        with self._lock:
            try:
                tmp = self._path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, self._path)
            except OSError:
                pass

    # ---- upsert ----

    def upsert(
        self,
        *,
        name: str,
        authority: str = "character_mention",
        source_entity_id: str = "",
        source_event_id: str = "",
        relation: str = "",
        details: Optional[List[str]] = None,
        confidence_bump: float = 0.15,
        initial_confidence: float = 0.2,
        provisional_confidence: float = 0.6,
        threshold_mentions: int = 3,
        linked_entity_id: str = "",
        provisional_entity_id: str = "",
        current_seq: Optional[int] = None,
    ) -> Dict[str, Any]:
        """upsert 一个 shadow，返回最新副本。"""
        name = str(name or "").strip()
        if not name:
            raise ValueError("name 不能为空")

        now = utcnow_iso()
        with self._lock:
            existing: Optional[Dict[str, Any]] = None
            # 精确匹配（优先）
            for s in self._data.get("shadows", []):
                if str(s.get("name") or "").strip() == name:
                    existing = s
                    break

            # Part 1-1 包含匹配（精确命中失败时）：
            # 新 name 是某已有 shadow 的前缀/后缀 → 直接合并进长名；
            # 某已有 shadow 是新 name 的前缀 → 把该 shadow 改名升级，旧名进 aliases。
            if existing is None:
                for s in self._data.get("shadows", []):
                    sname = str(s.get("name") or "").strip()
                    if not sname or sname == name:
                        continue
                    overlap = self._name_overlap_relation(name, sname)
                    if overlap == "none":
                        continue
                    # 短的合并进长的
                    shorter, longer_name = (name, sname) if len(name) < len(sname) else (sname, name)
                    if longer_name == sname:
                        # 现有 shadow 是长名 → 直接 bump，把新名放进 aliases
                        existing = s
                        aliases = existing.get("aliases") or []
                        if shorter and shorter not in aliases:
                            aliases.append(shorter)
                        existing["aliases"] = aliases
                        break
                    else:
                        # 现有 shadow 是短名 → 把它改名升级为新 name，旧名进 aliases
                        old_name = sname
                        existing = s
                        existing["name"] = name
                        aliases = existing.get("aliases") or []
                        if old_name and old_name not in aliases:
                            aliases.append(old_name)
                        existing["aliases"] = aliases
                        break

            if existing is not None:
                existing["mention_count"] = int(existing.get("mention_count", 0)) + 1
                new_conf = min(0.95, float(existing.get("confidence", 0.0)) + float(confidence_bump))
                existing["confidence"] = new_conf
                existing["last_seen"] = now
                if current_seq is not None:
                    existing["last_mention_seq"] = int(current_seq)
                if source_entity_id:
                    ids = existing.get("source_entity_ids") or []
                    if str(source_entity_id) not in ids:
                        ids.append(str(source_entity_id))
                    existing["source_entity_ids"] = ids[:10]
                if source_event_id:
                    evs = existing.get("source_events") or []
                    if str(source_event_id) not in evs:
                        evs.append(str(source_event_id))
                    existing["source_events"] = evs[:50]
                # 累积 authorities（合并去重）
                if authority:
                    existing_authorities = existing.get("authorities") or [existing.get("authority") or ""]
                    if str(authority) not in existing_authorities:
                        existing_authorities.append(str(authority))
                    existing["authorities"] = [a for a in existing_authorities if a]
                    existing["authority"] = existing["authorities"][0]
                if relation:
                    attrs = existing.get("public_attributes") or {}
                    existing_relations = attrs.get("claimed_relations") or []
                    if isinstance(existing_relations, list) and relation not in existing_relations:
                        existing_relations.append(relation)
                    elif isinstance(existing_relations, str) and relation != existing_relations:
                        existing_relations = [existing_relations, relation]
                    attrs["claimed_relations"] = existing_relations
                    existing["public_attributes"] = attrs
                if details:
                    existing_details = existing.get("details") or []
                    for d in details:
                        ds = str(d).strip()
                        if ds and ds not in existing_details:
                            existing_details.append(ds)
                        if len(existing_details) >= 10:
                            break
                    existing["details"] = existing_details
                if linked_entity_id and not existing.get("linked_entity_id"):
                    existing["linked_entity_id"] = str(linked_entity_id)
                if provisional_entity_id and not existing.get("provisional_entity_id"):
                    existing["provisional_entity_id"] = str(provisional_entity_id)
                # 状态升级（只在 shadow/provisional 时判断；pending_promotion/promoted 不动）
                if existing["status"] in ("shadow", "provisional"):
                    if new_conf >= float(provisional_confidence) or existing["mention_count"] >= int(threshold_mentions):
                        existing["status"] = "provisional"
                self._save()
                return dict(existing)

            # 新建 shadow
            confidence_val = min(0.95, float(initial_confidence) + float(confidence_bump))
            new_shadow: Dict[str, Any] = {
                "shadow_id": f"shadow_{uuid.uuid4().hex[:12]}",
                "name": name,
                "aliases": [],
                "status": "shadow",
                "authority": str(authority or "character_mention"),
                "authorities": [str(authority or "character_mention")],
                "source_entity_ids": [str(source_entity_id)] if source_entity_id else [],
                "source_events": [str(source_event_id)] if source_event_id else [],
                "public_attributes": {},
                "details": [str(d).strip() for d in (details or []) if str(d).strip()][:10],
                "confidence": confidence_val,
                "mention_count": 1,
                "first_seen": now,
                "last_seen": now,
                "linked_entity_id": str(linked_entity_id or "") or None,
                "provisional_entity_id": str(provisional_entity_id or "") or None,
            }
            if relation:
                new_shadow["public_attributes"]["claimed_relations"] = [relation]
            if current_seq is not None:
                new_shadow["last_mention_seq"] = int(current_seq)
            if confidence_val >= float(provisional_confidence) or 1 >= int(threshold_mentions):
                new_shadow["status"] = "provisional"

            with self._lock:
                self._data.setdefault("shadows", []).append(new_shadow)
            self._save()
            return dict(new_shadow)

    # ---- record_detail ----

    def record_detail(
        self,
        *,
        shadow_id: str,
        key: str,
        value: str,
        source_event_id: str = "",
        max_attrs: int = 8,
        field_whitelist: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """给指定 shadow 的 public_attributes 追加/更新一个字段。

        受 max_attrs 限制（白名单字段不计入）+ 可选 field_whitelist 限制。
        只在新增/更新时写盘（不每轮追加事件）。找不到 shadow 返回 None。
        """
        sid = str(shadow_id or "").strip()
        if not sid:
            return None
        key = str(key or "").strip()
        value = str(value or "").strip()
        if not key or not value:
            return None

        with self._lock:
            for s in self._data.get("shadows", []):
                if str(s.get("shadow_id") or "") != sid:
                    continue
                attrs = s.get("public_attributes") or {}
                whitelist = set(field_whitelist or [])
                current_value = attrs.get(key)
                changed = False

                if whitelist and key not in whitelist:
                    # 不在白名单 → 拒绝
                    return dict(s)

                # 检查是否需要写入（值变化才算）
                if current_value is not None:
                    if isinstance(current_value, list):
                        if value not in current_value:
                            current_value.append(value)
                            changed = True
                        attrs[key] = current_value
                    elif current_value != value:
                        attrs[key] = value
                        changed = True
                else:
                    # 新增字段 → 检查 max_attrs
                    non_whitelist = [k for k in attrs.keys() if k not in whitelist]
                    if len(non_whitelist) >= max_attrs:
                        return dict(s)  # 超限，不追加
                    attrs[key] = value
                    changed = True

                if changed:
                    s["public_attributes"] = attrs
                    if source_event_id:
                        evs = s.get("source_events") or []
                        if str(source_event_id) not in evs:
                            evs.append(str(source_event_id))
                        s["source_events"] = evs[:50]
                    self._save()

                return dict(s)
        return None

    # ---- Promotion 状态机 ----

    def request_promotion(
        self,
        shadow_id: str,
        *,
        requester: str = "",
        reason: str = "",
    ) -> Optional[Dict[str, Any]]:
        """置 pending_promotion 状态；返回更新后的 shadow 副本（找不到返回 None）。"""
        sid = str(shadow_id or "").strip()
        with self._lock:
            for s in self._data.get("shadows", []):
                if str(s.get("shadow_id") or "") != sid:
                    continue
                s["status"] = "pending_promotion"
                s["pending_promotion"] = {
                    "requester": str(requester or ""),
                    "requested_at": utcnow_iso(),
                    "reason": str(reason or "")[:200],
                }
                self._save()
                return dict(s)
        return None

    def approve_promotion(self, shadow_id: str, approver: str = "") -> Optional[Dict[str, Any]]:
        """批准后 status=promoted，清空 pending_promotion。返回更新后的副本。"""
        sid = str(shadow_id or "").strip()
        with self._lock:
            for s in self._data.get("shadows", []):
                if str(s.get("shadow_id") or "") != sid:
                    continue
                s["status"] = "promoted"
                s["pending_promotion"] = None
                s["promotion"] = {
                    "approver": str(approver or ""),
                    "approved_at": utcnow_iso(),
                }
                self._save()
                return dict(s)
        return None

    def reject_promotion(self, shadow_id: str, rejector: str = "") -> Optional[Dict[str, Any]]:
        """拒绝后 status 回退 provisional，清空 pending_promotion。"""
        sid = str(shadow_id or "").strip()
        with self._lock:
            for s in self._data.get("shadows", []):
                if str(s.get("shadow_id") or "") != sid:
                    continue
                prev = "provisional" if int(s.get("mention_count", 0)) >= 3 else "shadow"
                s["status"] = prev
                s["pending_promotion"] = None
                s["promotion"] = None
                self._save()
                return dict(s)
        return None

    # ---- 查询 ----

    def get_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        name = str(name or "").strip()
        if not name:
            return None
        with self._lock:
            for s in self._data.get("shadows", []):
                if str(s.get("name") or "").strip() == name:
                    return dict(s)
        return None

    def get_by_id(self, shadow_id: str) -> Optional[Dict[str, Any]]:
        sid = str(shadow_id or "").strip()
        if not sid:
            return None
        with self._lock:
            for s in self._data.get("shadows", []):
                if str(s.get("shadow_id") or "") == sid:
                    return dict(s)
        return None

    def all(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(s) for s in self._data.get("shadows", [])]

    def count(self) -> int:
        with self._lock:
            return len(self._data.get("shadows", []))
