"""contact_percepts 存储（paths.V2_DATA_DIR / contact_percepts.json）。

standing contacts 列表：{contact_id, party_a, party_b, contact_type, body_part,
pressure, warmth, duration_minutes, consent_state, source_event_id,
started_at, ended_at, active, notes_a, notes_b}
"""
from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from typing import Any, Dict, List, Mapping, Optional

import paths
from events.models import utcnow_iso


class ContactPerceptStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "contact_percepts.json")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {"contacts": []}
        self._load()

    # ---- IO ----

    def _load(self) -> None:
        with self._lock:
            self._data = {"contacts": []}
            if not os.path.isfile(self._path):
                return
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict) and isinstance(raw.get("contacts"), list):
                    self._data = raw
                elif isinstance(raw, list):
                    self._data = {"contacts": raw}
            except (OSError, json.JSONDecodeError):
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                with open(self._path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
            except OSError:
                pass

    # ---- 基础读写 ----

    def list_active(self, *, entity_id: Optional[str] = None) -> List[Dict[str, Any]]:
        eid = str(entity_id or "").strip()
        with self._lock:
            result = [copy.deepcopy(c) for c in self._data.get("contacts", []) if c.get("active")]
        if eid:
            result = [c for c in result if c.get("party_a") == eid or c.get("party_b") == eid]
        result.sort(key=lambda d: str(d.get("started_at") or ""), reverse=True)
        return result

    def list_all(self, limit: int = 200) -> List[Dict[str, Any]]:
        limit = max(1, min(2000, int(limit)))
        with self._lock:
            result = [copy.deepcopy(c) for c in self._data.get("contacts", [])]
        result.sort(key=lambda d: str(d.get("started_at") or ""), reverse=True)
        return result[:limit]

    def get(self, contact_id: str) -> Optional[Dict[str, Any]]:
        cid = str(contact_id or "").strip()
        if not cid:
            return None
        with self._lock:
            for c in self._data.get("contacts", []):
                if c.get("contact_id") == cid:
                    return copy.deepcopy(c)
        return None

    # ---- 创建接触 ----

    def create_contact(
        self,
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
        cfg: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """创建一条 standing contact。"""
        from features.contact_percepts.config_loader import load_contact_config
        cfg = cfg or load_contact_config()

        cid = str(party_a or "").strip()
        did = str(party_b or "").strip()
        if not cid or not did:
            raise ValueError("party_a 与 party_b 不能为空")
        if cid == did:
            raise ValueError("party_a 与 party_b 不能相同")

        contact_types = cfg.get("contact_types") or {}
        ct_info = contact_types.get(str(contact_type or ""), {"label": str(contact_type or ""), "intimacy": 1, "default_duration_minutes": 1})

        dur = float(duration_minutes or ct_info.get("default_duration_minutes", 1.0))
        dl = cfg.get("duration_limits") or {}
        dur = max(float(dl.get("min_minutes", 0.1)), min(float(dl.get("max_minutes", 120)), dur))

        contact_id = f"ctact_{uuid.uuid4().hex[:12]}"
        now = utcnow_iso()
        contact: Dict[str, Any] = {
            "contact_id": contact_id,
            "party_a": cid,
            "party_b": did,
            "contact_type": str(contact_type or "pat_shoulder"),
            "contact_label": str(ct_info.get("label") or contact_type),
            "intimacy": int(ct_info.get("intimacy", 1)),
            "body_part": str(body_part or ""),
            "pressure": str(pressure or "medium"),
            "warmth": str(warmth or "normal"),
            "duration_minutes": dur,
            "elapsed_minutes": 0.0,
            "consent_state": str(consent_state or "pending"),
            "source_event_id": str(source_event_id or ""),
            "started_at": now,
            "ended_at": None,
            "active": True,
        }
        with self._lock:
            self._data.setdefault("contacts", []).append(contact)
        self._save()
        return copy.deepcopy(contact)

    # ---- 结束接触 ----

    def end_contact(self, contact_id: str) -> Optional[Dict[str, Any]]:
        cid = str(contact_id or "").strip()
        now = utcnow_iso()
        with self._lock:
            for c in self._data.get("contacts", []):
                if c.get("contact_id") == cid and c.get("active"):
                    c["active"] = False
                    c["ended_at"] = now
                    break
                elif c.get("contact_id") == cid and not c.get("active"):
                    return copy.deepcopy(c)
            else:
                return None
        self._save()
        return self.get(cid)

    # ---- 时间推进：更新 duration ----

    def advance_contacts(self, minutes_elapsed: float, cfg: Optional[Mapping[str, Any]] = None) -> List[Dict[str, Any]]:
        """推进所有 active contact 的 elapsed_minutes，超过总时长或静默超时则自动结束。"""
        from features.contact_percepts.config_loader import load_contact_config
        cfg = cfg or load_contact_config()
        dl = cfg.get("duration_limits") or {}
        expire_quiet = float(dl.get("expire_quiet_minutes", 30))

        ended: List[Dict[str, Any]] = []
        with self._lock:
            for c in self._data.get("contacts", []):
                if not c.get("active"):
                    continue
                cur = float(c.get("elapsed_minutes", 0.0))
                total = float(c.get("duration_minutes", 0.0))
                cur = cur + float(minutes_elapsed)
                c["elapsed_minutes"] = cur

                # 超时自动结束
                if cur >= total + expire_quiet or cur >= total:
                    if cur >= total + expire_quiet or cur >= total:
                        c["active"] = False
                        c["ended_at"] = utcnow_iso()
                        ended.append(copy.deepcopy(c))

        if ended:
            self._save()
        return ended

    # ---- 生成双边感受 notes ----

    def render_contact_notes(
        self,
        entity_id: str,
        cfg: Optional[Mapping[str, Any]] = None,
    ) -> List[str]:
        """为 entity_id 生成它当前参与的所有 active contact 的感受描述。

        只描述 entity_id 自己的触觉/感受，不替对方描述。
        旁观者（未参与）返回空列表（外部调用方单独渲染公开动作描述）。
        """
        from features.contact_percepts.config_loader import load_contact_config
        cfg = cfg or load_contact_config()
        if not cfg.get("enabled", True):
            return []

        eid = str(entity_id or "").strip()
        if not eid:
            return []

        sensory = cfg.get("sensory_labels") or {}
        pleasant = sensory.get("pleasant") or {}
        unpleasant = sensory.get("unpleasant") or {}
        pressure_map = sensory.get("pressure") or {}
        warmth_map = sensory.get("warmth") or {}

        notes: List[str] = []
        active = self.list_active(entity_id=eid)
        for c in active:
            # 确定 entity_id 是 a 还是 b，从而判断是"施予方"还是"接收方"
            is_a = c.get("party_a") == eid
            other = c.get("party_b" if is_a else "party_a")
            other_label = str(other or "").split(":")[-1] if ":" in str(other or "") else str(other or "")
            ctype = str(c.get("contact_type") or "")
            label = str(c.get("contact_label") or ctype)
            part_label = str(c.get("body_part") or "")
            if part_label:
                body_parts = cfg.get("body_parts") or {}
                part_label = str(body_parts.get(part_label, part_label))

            pressure_tag = str(pressure_map.get(str(c.get("pressure") or "medium"), ""))
            warmth_tag = str(warmth_map.get(str(c.get("warmth") or "normal"), ""))

            consent = str(c.get("consent_state") or "accepted")
            if consent == "denied":
                notes.append(f"你意图对{other_label}进行{label}，但对方回避了")
                continue
            elif consent == "pending":
                notes.append(f"你正与{other_label}{label}中")
                continue

            # 感受生成：接收方有触觉，施予方有反馈
            feel = ""
            pleasant_tag = str(pleasant.get(ctype, ""))
            unpleasant_tag = str(unpleasant.get(ctype, ""))

            if is_a:
                # 施予方
                direction = f"你{label}了{other_label}"
                if pleasant_tag and pleasant_tag not in unpleasant_tag:
                    feel = f"，对方{pleasant_tag}"
                elif unpleasant_tag:
                    feel = f"，触感{unpleasant_tag}"
                else:
                    feel = ""
            else:
                # 接收方
                direction = f"{other_label}{label}了你"
                if pleasant_tag and pleasant_tag not in unpleasant_tag:
                    feel = f"，感觉{pleasant_tag}"
                elif unpleasant_tag:
                    feel = f"，触感{unpleasant_tag}"
                else:
                    touch_bits = []
                    if warmth_tag and warmth_tag != "正常":
                        touch_bits.append(warmth_tag)
                    if pressure_tag and pressure_tag not in ("适中", "medium"):
                        touch_bits.append(pressure_tag)
                    feel = f"，{'/'.join(touch_bits)}" if touch_bits else ""

            notes.append(direction + feel)

        # 追加铁律：不得替对方描述感受
        if notes:
            notes.append("[注意：以上是你自己的触觉/感受，不得替对方描述感受；不得假设对方也有相同感受。]")

        return notes


def evaluate_consent(
    *,
    contact_type: str,
    intimacy_level: int,
    relationship_level: str = "stranger",
    relationship_stage: Optional[str] = None,
    is_professional: bool = False,
    professional_role: str = "",
    body_part: str = "",
    context: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
) -> str:
    """评估同意状态：return 'accepted' / 'denied' / 'pending'。

    优先级链：
    1. context_overrides（emergency=允许任何、comforting=允许 intimay<=4）
    2. relationship_stages.is_behavior_allowed（若提供 relationship_stage 且配置启用）
    3. professional_exceptions（职业豁免，独立于关系阶段）
    4. 遗留硬编码 intimacy_thresholds（未启用 relationship_stages 时的兜底）
    """
    from features.contact_percepts.config_loader import load_contact_config
    cfg = cfg or load_contact_config()
    cr = cfg.get("consent_rules") or {}

    # 1) 上下文覆盖
    co = (cr.get("context_overrides") or {}).get(str(context or ""))
    if isinstance(co, dict):
        if co.get("allow_any"):
            return "accepted"
        allow_up_to = co.get("allow_intimacy_up_to")
        try:
            if int(allow_up_to or 0) >= int(intimacy_level):
                return "accepted"
        except (TypeError, ValueError):
            pass

    # 2) relationship_stages.is_behavior_allowed（新机制）
    if relationship_stage is not None:
        try:
            from features.relationship_stages.config_loader import load_relationship_config
            rs_cfg = load_relationship_config()
            if rs_cfg.get("enabled", True):
                from features.relationship_stages.config_loader import get_stage_by_key
                stage = get_stage_by_key(str(relationship_stage or "stranger"), rs_cfg)
                behavior = _contact_type_to_behavior(str(contact_type or ""))
                if stage and behavior:
                    # professional_contact 走 professional_context 特殊判定
                    if behavior == "professional_contact" and is_professional:
                        return "accepted"
                    forbidden = stage.get("forbidden_behaviors") or []
                    allowed = stage.get("allowed_behaviors") or []
                    if behavior in forbidden:
                        return "denied"
                    if behavior in allowed:
                        return "accepted"
                    # 默认：greet / small_talk 宽松
                    if behavior in ("greet", "small_talk"):
                        return "accepted"
                    return "denied"
        except Exception:
            pass  # relationship_stages 不可用时继续走旧路径

    # 3) 职业豁免（独立，不因阶段被拒）
    if is_professional:
        pe = (cr.get("professional_exceptions") or {}).get(str(professional_role or ""))
        if isinstance(pe, list) and str(body_part or "") in pe:
            return "accepted"

    # 4) 关系等级阈值（遗留兜底）
    thresholds = cr.get("intimacy_thresholds") or {}
    allowed_threshold = int(thresholds.get(str(relationship_level or "stranger"), 1))
    if int(intimacy_level) <= allowed_threshold:
        return "accepted"
    return "denied"


# contact_type → relationship_stages behavior 映射
_CONTACT_TYPE_TO_BEHAVIOR: Dict[str, str] = {
    "hand_hold": "hand_hold",
    "hand_shake": "professional_contact",
    "pat_shoulder": "greet",
    "pat_back": "greet",
    "arm_grab": "professional_contact",
    "hug": "hug",
    "kiss_cheek": "kiss",
    "kiss_lip": "kiss",
    "lean_on": "hug",
    "massage": "professional_contact",
}


def _contact_type_to_behavior(contact_type: str) -> str:
    return _CONTACT_TYPE_TO_BEHAVIOR.get(str(contact_type or ""), "small_talk")
