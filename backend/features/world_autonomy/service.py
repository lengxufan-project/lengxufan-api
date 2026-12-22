"""world_autonomy 自主决策最小 MVP —— 角色在清醒且 world_started 时自主发起对话。

硬约束：
- 不读 secrets；不写 entities/relations；不新增后台线程；不改 events.jsonl 格式
- UTF-8 ensure_ascii=False；配置统一走 paths；独立功能单独文件夹
- run_once 默认只调 handle_char_chat，不写额外世界事件（events 白名单登记 world_autonomy_decision 供将来扩展）
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Mapping, Optional, Tuple

from events.models import InitiatorKind
from features.drives.service import get_drives
from features.world_autonomy.config_loader import load_world_autonomy_config
from features.world_clock import get_awake_chars
from features.character_life.config_loader import load_character_life


# ======================================================================
# 常量
# ======================================================================

ALL_CHAR_IDS: List[str] = [
    "character:lengxufan",
    "character:huangjingyun",
    "character:yeqingci",
    "character:luhuawang",
    "character:luhuaxi",
    "character:qinhuxi",
    "character:ranzhaoran",
    "character:xiangyunzhou",
]

SOFT_PAIRS: List[Tuple[str, str]] = [
    ("character:luhuaxi", "character:qinhuxi"),
    ("character:lengxufan", "character:luhuawang"),
    ("character:yeqingci", "character:huangjingyun"),
    ("character:xiangyunzhou", "character:ranzhaoran"),
]


# ======================================================================
# 工具函数
# ======================================================================


def _char_id(entity_id: str) -> str:
    """从 'character:xxx' 取 'xxx'。"""
    eid = str(entity_id or "").strip()
    if ":" in eid:
        return eid.split(":", 1)[1]
    return eid


def _soft_pair_of(speaker: str) -> Optional[str]:
    """如果 speaker 在 SOFT_PAIRS 中，返回其配对的另一个；否则 None。"""
    for a, b in SOFT_PAIRS:
        if a == speaker:
            return b
        if b == speaker:
            return a
    return None


def _extract_recent_speakers(events_service: Any, cooldown_turns: int) -> List[str]:
    """从最近 AI 事件提取 initiator，映射回 entity_id。

    简化逻辑：取 limit=cooldown*2 的 ai 事件，按 initiator（通常是字符 id 或全名）
    匹配 ALL_CHAR_IDS 的后缀；抽不出则返回空列表。
    """
    try:
        limit = max(1, int(cooldown_turns) * 2)
        records = events_service.list_events(
            initiator_kind=InitiatorKind.AI,
            limit=limit,
        )
    except Exception:
        return []
    speakers: List[str] = []
    for rec in records or []:
        initiator = str(rec.get("initiator") or "").strip()
        if not initiator:
            continue
        # 优先用 entities 的 name -> entity_id 反查（initiator 是中文名）
        try:
            from orchestrator import get_orchestrator as _go
            _orch = _go()
            _name_map = {str(v.get("name") or ""): str(v.get("entity_id") or "")
                        for v in _orch._entities.public_views() if v.get("entity_type") == "character"}
        except Exception:
            _name_map = {}
        matched = _name_map.get(initiator)
        if not matched:
            for eid in ALL_CHAR_IDS:
                suffix = eid.split(":", 1)[1]
                if initiator == suffix or initiator.lower() == suffix.lower():
                    matched = eid
                    break
        if matched and matched not in speakers:
            speakers.append(matched)
    return speakers


def _build_char_life_map() -> Dict[str, Mapping[str, Any]]:
    result: Dict[str, Mapping[str, Any]] = {}
    for eid in ALL_CHAR_IDS:
        cid = _char_id(eid)
        result[eid] = load_character_life(cid)
    return result


# ======================================================================
# decide_next
# ======================================================================


def decide_next(
    awake_chars: List[str],
    scene_location: str = "",
    recent_speakers: Optional[List[str]] = None,
    data_dir: Optional[str] = None,
    *,
    cfg: Optional[Mapping[str, Any]] = None,
    random_choice: Optional[Any] = None,
) -> Optional[Dict[str, str]]:
    """从清醒角色中选一对发起对话。

    规则：
    1. candidates = awake_chars 排除 recent_speakers；len < 2 → None
    2. 按 drives.connection 低 + curiosity 高 排序选 speaker
       motivation = (conn_low - conn) / conn_low + curio / curio_high
       conn_low = connection_low_threshold, curio_high = curiosity_high_threshold
    3. target：优先软肋配对；否则 candidates 里排在 speaker 之后的第一个
    4. topic_type：conn < conn_low → "connection"；curio > curio_high → "curiosity"
       都不命中 → "connection"
    5. speaker == target → None

    Args:
        awake_chars: entity_id 列表，如 ["character:lengxufan", ...]
        scene_location: 当前场景（暂不影响决策，保留接口）
        recent_speakers: 最近 cooldown 轮内发过言的 entity_id 列表
        data_dir: drives 存储目录
        cfg: 可选外部覆盖配置（测试注入用）
        random_choice: 可选随机选择器（测试注入用）

    Returns:
        {"speaker": entity_id, "target": entity_id, "topic_type": str} 或 None
    """
    cfg = cfg or load_world_autonomy_config()
    conn_low = float(cfg.get("connection_low_threshold", 35) or 35)
    curio_high = float(cfg.get("curiosity_high_threshold", 70) or 70)

    speakers_set = set(recent_speakers or [])
    candidates = [c for c in awake_chars if c not in speakers_set]
    if len(candidates) < 2:
        return None

    # 2. 为每个 candidate 计算 motivation
    scored: List[Tuple[float, str, Dict[str, float]]] = []
    for eid in candidates:
        drives = get_drives(eid, data_dir=data_dir)
        conn = float(drives.get("connection", 50))
        curio = float(drives.get("curiosity", 50))
        # motivation: conn 越低加分越多，curio 越高加分越多
        conn_gap = max(0.0, conn_low - conn)  # conn 低时为正
        curio_gap = max(0.0, curio - curio_high)  # curio 高时为正
        # 归一化后相加
        motivation = (conn_gap / conn_low if conn_low > 0 else 0.0) \
                   + (curio_gap / curio_high if curio_high > 0 else 0.0)
        scored.append((motivation, eid, drives))

    # 按 motivation 降序排，同分稳定排序保持输入顺序
    scored.sort(key=lambda t: (-t[0], candidates.index(t[1])))

    # 3. speaker = 最高分；target：优先 SOFT_PAIRS 配对
    top_motivation, speaker, speaker_drives = scored[0]
    conn_low_check = float(cfg.get("connection_low_threshold", 35) or 35)
    curio_high_check = float(cfg.get("curiosity_high_threshold", 70) or 70)
    any_uncomfortable = False
    for _mot, _eid, _drv in scored:
        _c = float((_drv or {}).get("connection", 50))
        _u = float((_drv or {}).get("curiosity", 50))
        if _c < conn_low_check or _u > curio_high_check:
            any_uncomfortable = True
            break
    if not any_uncomfortable:
        return None  # 所有驱力都在舒适区，没人想开口

    target: Optional[str] = _soft_pair_of(speaker)
    if target is None or target not in candidates:
        # 取 candidates 里 speaker 之后的第一个
        speaker_idx = candidates.index(speaker) if speaker in candidates else -1
        others = [c for c in candidates if c != speaker]
        if not others:
            return None
        if random_choice is not None:
            target = random_choice(others)
        else:
            target = others[0]

    if not target or speaker == target:
        return None

    # 4. topic_type
    conn_val = float(speaker_drives.get("connection", 50))
    curio_val = float(speaker_drives.get("curiosity", 50))
    if conn_val < conn_low:
        topic_type = "connection"
    elif curio_val > curio_high:
        topic_type = "curiosity"
    else:
        topic_type = "connection"

    return {
        "speaker": speaker,
        "target": target,
        "topic_type": topic_type,
    }


# ======================================================================
# run_once
# ======================================================================


def run_once(
    orch: Any,
    data_dir: Optional[str] = None,
    *,
    random_choice: Optional[Any] = None,
) -> Dict[str, Any]:
    """世界 tick 后尝试触发一次自主对话。

    Args:
        orch: VirtualBeingOrchestrator 实例
        data_dir: 运行时数据目录（默认从 orch._data_dir 推导）
        random_choice: 可选随机选择器（测试注入用）

    Returns:
        {
            "triggered": bool,
            "speaker": entity_id | None,
            "target": entity_id | None,
            "topic_type": str | None,
            "reply": str,
            "reason": str,
        }
    """
    cfg = load_world_autonomy_config()
    if not cfg.get("enabled", True):
        return {"triggered": False, "speaker": None, "target": None,
                "topic_type": None, "reply": "", "reason": "disabled"}

    events_service = getattr(orch, "_events", None)
    if events_service is None:
        return {"triggered": False, "speaker": None, "target": None,
                "topic_type": None, "reply": "", "reason": "no_events_service"}

    # 1. scene 检查
    scene_dict = events_service.scene_snapshot()
    world_started = bool(scene_dict.get("world_started", False))
    world_sleeping = bool(scene_dict.get("world_sleeping", False))
    if not world_started:
        return {"triggered": False, "speaker": None, "target": None,
                "topic_type": None, "reply": "", "reason": "world_not_started"}
    if world_sleeping:
        return {"triggered": False, "speaker": None, "target": None,
                "topic_type": None, "reply": "", "reason": "world_sleeping"}

    # 2. 清醒角色检查
    narrative_time = scene_dict.get("narrative_time")
    char_life_map = _build_char_life_map()
    awake = get_awake_chars(narrative_time, char_life_map)
    if len(awake) < 2:
        return {"triggered": False, "speaker": None, "target": None,
                "topic_type": None, "reply": "", "reason": "awake_insufficient"}

    # 3. recent_speakers
    cooldown = int(cfg.get("cooldown_turns", 3) or 3)
    recent_speakers = _extract_recent_speakers(events_service, cooldown)

    # 4. 决策
    decision = decide_next(
        awake_chars=awake,
        scene_location=str(scene_dict.get("location") or ""),
        recent_speakers=recent_speakers,
        data_dir=data_dir,
        cfg=cfg,
        random_choice=random_choice,
    )
    if decision is None:
        return {"triggered": False, "speaker": None, "target": None,
                "topic_type": None, "reply": "", "reason": "no_decision"}

    speaker = decision["speaker"]
    target = decision["target"]
    topic_type = decision["topic_type"]

    # 5. 生成 message（从 topic_templates 随机选一条，替换 {target}）
    templates = cfg.get("topic_templates") or {}
    pool = templates.get(topic_type) or []
    if not pool:
        pool = ["{target}"]
    picker = random_choice or random.choice
    template = picker(list(pool))
    # target display name：简化处理（用 char_id）
    try:
        target_display = str(orch._entities.public_view(target).get("name") or _char_id(target))
    except Exception:
        target_display = _char_id(target)
    try:
        message = str(template).format(target=target_display)
    except (KeyError, IndexError, ValueError):
        message = f"{target_display}"

    # 6. 调 handle_char_chat（注入 LLM reply_engine）
    reply_engine = None
    try:
        from services.v2_reply_engine import get_llm_reply_engine
        reply_engine = get_llm_reply_engine()
    except Exception:
        reply_engine = None
    try:
        result = orch.handle_char_chat(
            speaker_char_id=speaker,
            target_char_id=target,
            message=message,
            location=str(scene_dict.get("location") or ""),
            reply_engine=reply_engine,
        )
        reply = str(result.get("reply", "") or "")
    except Exception as exc:
        reply = f"error: {exc}"

    return {
        "triggered": True,
        "speaker": speaker,
        "target": target,
        "topic_type": topic_type,
        "reply": reply,
        "reason": "ok",
    }
