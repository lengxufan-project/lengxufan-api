"""co_presence 核心：发现同场景在场者 + 执行公开对话传播。

传播规则：
- 只传播公开行为/明说内容（不传播角色内部 belief/记忆/秘密）
- 只向"在场第三方"角色传播
- 不同地点角色不收到边
- 重复传播按 source_event_id dedup，不无限追加
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Mapping, Optional

import paths
from events.models import InitiatorKind
from features.co_presence.config_loader import load_co_presence_config
from features.knowledge_network.service import list_edges as kn_list_edges, record_edge as kn_record_edge
from features.social_propagation.propagation import _clean_name, extract_mentions


def _as_entity_id(member: Any) -> str:
    """把在场者项（dict 视图或字符串）归一化为 entity_id。"""
    if isinstance(member, Mapping):
        return str(member.get("entity_id") or "").strip()
    return str(member or "").strip()


_DIRTY_PUNCT = set("，。！？,.!?；;、\n\r\t")

# 已执行过脏边迁移的 data_dir（绝对路径），避免重复扫描。
_migration_done: set = set()

# bare 转述动词后接 2-3 字人名（extract_mentions 的动词句式要求"我/咱们"前缀，
# 这里补一层不带主语的"听说/据说/认识 X"抽取，再交 _clean_name 做姓氏校验）。
_BARE_VERB_NAME_RE = re.compile(
    r"(?:听说|据说|谈起|提到|说起|讲起|认识|知道|见过|和|跟|与|向|对|找|约|陪|叫|请|带|帮|等|见)\s*"
    r"([\u4e00-\u9fa5]{2,3})"
)

_sp_cfg: Optional[Mapping[str, Any]] = None


def _get_sp_cfg() -> Mapping[str, Any]:
    """懒加载 social_propagation 配置（供 _clean_name 姓氏校验用）。"""
    global _sp_cfg
    if _sp_cfg is None:
        try:
            from features.social_propagation.config_loader import load_social_propagation_config

            _sp_cfg = load_social_propagation_config() or {}
        except Exception:
            _sp_cfg = {}
    return _sp_cfg


def _looks_like_sentence(name: Any) -> bool:
    """判定 target_name 是否像一句话（脏数据）。

    正常人名是 2-4 个汉字、不含标点；长度 >10 或含标点即视为句子级脏数据。
    """
    s = str(name or "").strip()
    if not s:
        return False
    if len(s) > 10:
        return True
    return any(ch in _DIRTY_PUNCT for ch in s)


def _extract_scene_names(
    message: Any,
    *,
    known_names: Optional[List[Any]] = None,
    speaker_name: str = "",
    char_name: str = "",
) -> List[str]:
    """从公开消息中抽取应作为 target_name 的人名（不复用整句）。

    策略：
    1. 已知实体名子串匹配（最长优先，避免"叶青"抢在"叶青瓷"前命中）；
    2. 复用 social_propagation.extract_mentions（含 _clean_name 三层 trim + 姓氏启发式）；
    3. 合并去重：短名若被长名包含则丢弃；过滤说话者/当前角色自身名。

    返回干净人名字符串列表。抽不到人名时返回空列表 → 调用方不应建 heard_of 边。
    """
    msg = str(message or "").strip()
    if not msg:
        return []

    candidates: List[str] = []
    if known_names:
        for n in sorted({str(x).strip() for x in known_names if str(x).strip()}, key=len, reverse=True):
            if len(n) < 2:
                continue
            if n in msg:
                candidates.append(n)
    try:
        for m in extract_mentions(msg, speaker_name=speaker_name, char_name=char_name):
            nm = str((m or {}).get("name") or "").strip()
            if nm and nm not in candidates:
                candidates.append(nm)
    except Exception:
        # 抽取失败不阻断传播主流程；仅退化为已知名匹配结果。
        pass

    # 补一层：bare 转述动词句式（"听说叶青瓷最近在学日语"）的 2-3 字人名抽取，
    # 交 _clean_name 做姓氏校验；与 extract_mentions 结果合并去重。
    try:
        for m in _BARE_VERB_NAME_RE.finditer(msg):
            cleaned = _clean_name(m.group(1), require_surname=True, cfg=_get_sp_cfg())
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)
    except Exception:
        pass

    speaker = str(speaker_name or "").strip()
    current = str(char_name or "").strip()
    merged: List[str] = []
    for c in candidates:
        if not c or c in (speaker, current):
            continue
        # c 被另一个更长候选完整包含时丢弃（"叶青" ⊂ "叶青瓷"）
        if any(c != other and c in other for other in candidates):
            continue
        if c not in merged:
            merged.append(c)
    return merged


def cleanup_dirty_target_names(*, data_dir: Optional[str] = None, force: bool = False) -> Dict[str, Any]:
    """一次性迁移：清理 knowledge_edges.jsonl 中 target_name 明显是句子的脏边。

    背景：10C-1 早期把整句消息塞进了 target_name（而非人名），会污染 prompt。
    本函数只动 knowledge_edges.jsonl，**不动 events.jsonl**（哈希链不受影响）。
    幂等：同一 data_dir 默认只跑一次；force=True 可强制重扫。
    判定：target_name 长度 >10 或含标点。保留非脏行原文（不改格式）。
    """
    d = os.path.abspath(data_dir) if data_dir else str(paths.V2_DATA_DIR)
    if not force and d in _migration_done:
        return {"cleaned": 0, "kept": 0, "ran": False, "data_dir": d}

    path = os.path.join(d, "knowledge_edges.jsonl")
    cleaned = 0
    kept = 0
    if os.path.isfile(path):
        kept_lines: List[str] = []
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for raw in fh:
                    line = raw.rstrip("\n")
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        kept_lines.append(line)  # 损坏行原样保留，不擅自删
                        continue
                    if _looks_like_sentence(obj.get("target_name")):
                        cleaned += 1
                        continue
                    kept_lines.append(line)
                    kept += 1
            if cleaned:
                tmp_path = path + ".tmp"
                with open(tmp_path, "w", encoding="utf-8") as fh:
                    for line in kept_lines:
                        fh.write(line + "\n")
                os.replace(tmp_path, path)
        except OSError:
            pass

    _migration_done.add(d)
    return {"cleaned": cleaned, "kept": kept, "ran": True, "data_dir": d}


def find_co_present_entities(
    *,
    scene_location: str,
    current_char_entity_id: str = "",
    user_entity_id: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
    present_entities: Optional[List[Any]] = None,
) -> List[str]:
    """发现同场景在场角色 entity_id 列表（排除当前主角和用户）。

    来源：
    1. cfg.scene_members[scene_location] 配置化在场角色（优先）
    2. 若该场景无配置，回退到 scene.present_entities（排除当前 char 与 user 外的其他 char）
    3. 过滤掉 current_char_entity_id（当前主角不需要"听到"自己说的话）
    4. 过滤掉 user_entity_id（用户不是角色）

    speaker 可以是 char 或 user；本函数只负责发现"在场第三方"。
    返回 entity_id 列表。空列表表示只有 1 个角色在场。
    """
    config = cfg or load_co_presence_config()
    members = (config.get("scene_members") or {}).get(str(scene_location or "")) or []
    if not members and present_entities:
        members = present_entities

    excluded = {str(current_char_entity_id or ""), str(user_entity_id or "")}

    results: List[str] = []
    seen = set()
    for m in members:
        eid = _as_entity_id(m)
        if not eid:
            continue
        if eid in excluded or eid in seen:
            continue
        seen.add(eid)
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
    present_entities: Optional[List[Any]] = None,
    known_names: Optional[List[Any]] = None,
    speaker_name: str = "",
    char_name: str = "",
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

    # 一次性迁移：清理 target_name 为整句的脏边（只动 knowledge_edges.jsonl，幂等）。
    cleanup_dirty_target_names(data_dir=data_dir)

    co_present = find_co_present_entities(
        scene_location=scene_location,
        current_char_entity_id=current_char_entity_id,
        user_entity_id=user_entity_id,
        cfg=cfg,
        present_entities=present_entities,
    )
    # 排除 speaker 自身（避免"自己听到自己说话"的自环边）
    if speaker_entity_id:
        speaker_s = str(speaker_entity_id)
        co_present = [eid for eid in co_present if eid != speaker_s]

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

    msg = str(user_message or "").strip()
    # 只把抽出的人名作为 target_name；整句原文只进 quote。抽不到人名 → 不建边。
    names = _extract_scene_names(
        msg,
        known_names=known_names,
        speaker_name=speaker_name,
        char_name=char_name,
    )
    speaker_eid = str(speaker_entity_id or current_char_entity_id or "")

    # 对每个在场第三方角色，为每个被提及的人名各写一条 heard_of 边
    # （source=听者 target，speaker=说话者 current_char 或 user）。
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

        if not names:
            # 抽不到人名则不建 heard_of 边，避免把整句话当人名污染 knowledge_network。
            continue

        for name in names:
            edge = kn_record_edge(
                source_entity_id=target_eid,  # 这条边归 target（听者）所有
                target_entity_id="",
                target_name=name,  # 只写人名字符串，不写句子
                edge_type=edge_type,
                speaker_entity_id=speaker_eid,
                source_event_id=str(user_event_id or ""),
                quote=msg[:120],  # 整句原文只放 quote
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
                    "speaker_entity_id": str(speaker_entity_id or current_char_entity_id or ""),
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
