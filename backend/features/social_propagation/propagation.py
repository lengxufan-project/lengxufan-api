"""social_propagation：文本→人名→knowledge/edge/propagation。

核心设计（ExperienceRecall 启发）：
- 名字抽取三层清洗：句式锚点 → 黑名单精确过滤 → 姓氏启发式边界定位
- 整词精确黑名单（common_stop_words），不用单字 prefix/suffix 避免误伤（#1118506 反模式）
- 所有规则配置化（social_propagation.json），不写死长文案
- authority 归一化落盘（启动时 + 新建 shadow 时）
"""
from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Mapping, Optional, Tuple

from events.models import InitiatorKind
from features.knowledge_network.service import record_edge as kn_record_edge, list_edges as kn_list_edges
from features.shadow_entities.service import upsert_from_mention
from features.social_propagation.config_loader import load_social_propagation_config


_NAME_CHAR = r"[\u4e00-\u9fa5A-Za-z0-9·]"


def _clean_name(
    raw: str,
    *,
    cfg: Mapping[str, Any],
    forbidden: Optional[set] = None,
    require_surname: bool = False,
) -> Optional[str]:
    """对抽取到的名字候选做清洗：黑名单 + trim_rules + 姓氏启发式 + 长度裁剪。

    返回干净名字或 None（黑名单命中 / 过短 / 是系统词 / require_surname 且无姓）。
    """
    name = str(raw or "").strip()
    if not name:
        return None

    common_stop_words = set(cfg.get("common_stop_words") or [])
    trim_prefix = list(cfg.get("trim_rules_prefix") or [])
    trim_suffix = list(cfg.get("trim_rules_suffix") or [])
    surname_list = list(cfg.get("surname_list") or [])
    forbidden_pronouns = set(cfg.get("forbidden_pronouns") or [])
    min_len = int(cfg.get("name_min_length", 2))
    max_len = int(cfg.get("name_max_length", 4))

    # 1. 整词精确黑名单命中 → 直接丢弃（ExperienceRecall #1118506 核心）
    if name in common_stop_words:
        return None
    if name in forbidden_pronouns:
        return None
    if forbidden and name in forbidden:
        return None

    # 2. trim_rules_prefix — 去掉句首副词/连词（先长后短匹配，循环直到无命中）
    changed = True
    while changed:
        changed = False
        for p in sorted(trim_prefix, key=lambda x: -len(x)):
            if name.startswith(p) and len(name) > len(p):
                name = name[len(p):].strip()
                changed = True
                break

    # 3. trim_rules_suffix — 去掉句尾助词/副词（循环直到无命中）
    changed = True
    while changed:
        changed = False
        for s in sorted(trim_suffix, key=lambda x: -len(x)):
            if name.endswith(s) and len(name) > len(s):
                name = name[: -len(s)].strip()
                changed = True
                break

    if not name:
        return None

    # 4. 姓氏启发式 — 从左到右定位姓氏边界
    # 先尝试复姓（2 字），再尝试单姓（1 字），再用黑名单精确过滤
    surname = None
    # 复姓优先
    for s2 in [s for s in surname_list if len(s) >= 2]:
        if name.startswith(s2):
            surname = s2
            break
    if surname is None:
        for s1 in [s for s in surname_list if len(s) == 1]:
            if name.startswith(s1):
                surname = s1
                break

    if surname:
        tail = name[len(surname):]
        # 尾段里再做黑名单裁剪（整词精确，循环直到无命中）
        tail_clean = tail
        changed = True
        while changed:
            changed = False
            for w in sorted(common_stop_words, key=lambda x: -len(x)):
                if w in tail_clean:
                    tail_clean = tail_clean.replace(w, "")
                    changed = True
                    break
        tail_clean = tail_clean.strip()
        # 纯姓氏（tail 空 / 只剩单字助词）→ 无效名字
        if not tail_clean or len(tail_clean) < 1:
            return None
        name = surname + tail_clean
    else:
        if require_surname:
            return None  # 兜底规则强制要求姓氏命中
        # 无常见姓氏 → 仍然做黑名单裁剪
        cleaned = name
        changed = True
        while changed:
            changed = False
            for w in sorted(common_stop_words, key=lambda x: -len(x)):
                if w in cleaned:
                    cleaned = cleaned.replace(w, "")
                    changed = True
                    break
        cleaned = cleaned.strip()
        if not cleaned:
            return None
        # 裁剪到 max_len
        if len(cleaned) > max_len:
            cleaned = cleaned[-max_len:]
        name = cleaned

    # 5. 最终校验
    name = name.strip()
    if not name:
        return None
    if len(name) < min_len or len(name) > max_len:
        return None
    if name in common_stop_words or name in forbidden_pronouns:
        return None
    if name.replace("·", "").isdigit():
        return None
    leading_pronouns = ("他", "她", "它", "他们", "她们", "我们", "你们")
    if name.startswith(leading_pronouns):
        return None

    return name


def _build_intro_patterns_from_config(cfg: Mapping[str, Any]) -> List[Tuple[str, re.Pattern, str]]:
    """从配置模板构造 (edge_type, Pattern) 三元组。

    返回 [(edge_type, compiled_pattern)] — 介绍=introduced_by / 推荐=recommended_to。
    re.escape 后把 {name} 替换成干净名字捕获组。
    """
    results: List[Tuple[str, re.Pattern, str]] = []
    intro_set = set(cfg.get("intro_patterns") or [])
    rec_set = set(cfg.get("recommendation_patterns") or [])

    # 介绍句式
    for tmpl in sorted(intro_set, key=len, reverse=True):
        if "{name}" not in str(tmpl):
            continue
        escaped = re.escape(str(tmpl)).replace(
            re.escape("{name}"), r"(" + _NAME_CHAR + r"{2,12})"
        )
        results.append(("introduced_by", re.compile(escaped), str(tmpl)))

    # 推荐句式（如果配置了）
    for tmpl in sorted(rec_set, key=len, reverse=True):
        if tmpl in intro_set:
            continue  # 去重
        if "{name}" not in str(tmpl):
            continue
        escaped = re.escape(str(tmpl)).replace(
            re.escape("{name}"), r"(" + _NAME_CHAR + r"{2,12})"
        )
        results.append(("recommended_to", re.compile(escaped), str(tmpl)))

    return results


def extract_mentions(
    text: str,
    *,
    speaker_name: str = "",
    char_name: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """文本 → mentions 列表。每条含 {name, relation, is_intro, edge_type_hint}。

    抽取顺序（优先级从高到低）：
    1. 介绍/推荐句式模板（配置驱动）
    2. 动词句式（我还/也/真 认识 X；我朋友 X；…）
    3. 关系陈述句式（X 是我 {relation} / 我和 X {relation}）
    4. 独立名字兜底（逗号/句首附近的干净 2–4 字中文）
    """
    text = str(text or "")
    cfg = cfg or load_social_propagation_config()
    mentions: List[Dict[str, Any]] = []
    seen: set = set()
    intro_patterns = _build_intro_patterns_from_config(cfg)
    relation_keywords = list(cfg.get("relation_keywords") or [])

    def _add(name: str, *, relation: str = "", edge_type_hint: str = "heard_of", cfg_local: Optional[Mapping[str, Any]] = None) -> None:
        effective_cfg = cfg_local or cfg
        clean = _clean_name(name, cfg=effective_cfg)
        if not clean:
            return
        if clean in seen:
            return
        if char_name and clean == char_name:
            return
        if speaker_name and clean == speaker_name:
            return
        seen.add(clean)
        mentions.append({
            "name": clean,
            "relation": relation or "",
            "is_intro": edge_type_hint in ("introduced_by", "recommended_to"),
            "edge_type_hint": edge_type_hint,
        })

    # ------------------------------------------------------
    # 1. 介绍/推荐句式（配置驱动）
    # ------------------------------------------------------
    for edge_type_hint, pat, tmpl in intro_patterns:
        for m in pat.finditer(text):
            _add(m.group(1), edge_type_hint=edge_type_hint)

    # ------------------------------------------------------
    # 2. 动词句式 — 允许副词"还/也/真/确实"在前
    #    (我|咱们)(们)?(还|也|真|确实)?(认识|听说过|知道|见过|了解|听说|提过|聊过|谈起|想起)\s*<clean_name>
    # ------------------------------------------------------
    verb_pattern = (
        r"(?:我|咱们)(?:们)?"
        r"(?:还|也|真|确实|可能|好像|似乎|据说)?"
        r"(?:认识|听说过|听说|知道|见过|了解|提过|聊过|谈起|说起|想到)"
        r"\s*(" + _NAME_CHAR + r"{2,12})"
    )
    for m in re.finditer(verb_pattern, text):
        _add(m.group(1), edge_type_hint="heard_of")

    # ------------------------------------------------------
    # 3. 名词定语句式 — 我朋友/室友/同学 X
    #    (我|咱们)(们)?(?:的)?<relation_keyword>\s*<clean_name>
    # ------------------------------------------------------
    if relation_keywords:
        relation_alt = "|".join(re.escape(r) for r in relation_keywords)
        noun_pat = (
            r"(?:我|咱们)(?:们)?"
            r"(?:的)?"
            r"(" + relation_alt + r")"
            r"\s*(" + _NAME_CHAR + r"{2,12})"
        )
        for m in re.finditer(noun_pat, text):
            rel = m.group(1)
            _add(m.group(2), relation=rel, edge_type_hint="heard_of")

    # ------------------------------------------------------
    # 4. 关系陈述句式 — X 是我 {relation}；我和 X {relation}
    # ------------------------------------------------------
    if relation_keywords:
        relation_alt = "|".join(re.escape(r) for r in relation_keywords)
        # X 是我 {relation}
        for m in re.finditer(
            r"(" + _NAME_CHAR + r"{2,12})\s*(?:是|就是|正是)\s*我(?:的)?\s*(" + relation_alt + r")",
            text,
        ):
            _add(m.group(1), relation=m.group(2), edge_type_hint="heard_of")
        # 我和 X {relation}
        for m in re.finditer(
            r"我\s*(?:和|跟|与)\s*(" + _NAME_CHAR + r"{2,12})\s*(" + relation_alt + r")",
            text,
        ):
            _add(m.group(1), relation=m.group(2), edge_type_hint="heard_of")

    # ------------------------------------------------------
    # 5. 独立名字兜底 — 句首/句尾 2–4 字中文候选，必须通过姓氏启发式 + 黑名单
    #    只在段边界处抓（段首 head 候选 / 段尾 tail 候选），避免碎片
    #    require_surname=True 强制兜底候选有常见姓氏，过滤"一涵"/"周子"这类无姓碎片
    # ------------------------------------------------------
    for segment in re.split(r"[，,；;。.!！?？\n]", text):
        seg = segment.strip()
        if not seg or len(seg) < 2:
            continue
        # 段首候选：先 _clean_name 过滤，通过了才加
        head_match = re.match(r"[\u4e00-\u9fa5]{2,4}", seg)
        if head_match:
            cleaned = _clean_name(head_match.group(0), cfg=cfg, require_surname=True)
            if cleaned:
                _add(cleaned, edge_type_hint="heard_of")
        # 段尾候选：去掉可能的句尾助词（确实/靠谱...）再抓 2–4 字
        tail_stripped = re.sub(r"(?:确实靠谱|确实|靠谱|很靠谱|挺靠谱|好|不错|可以|很|挺|真的|可能|一定|就|都|也|还|的|了|着|过|是)$", "", seg)
        tail_match = re.search(r"[\u4e00-\u9fa5]{2,4}$", tail_stripped)
        if tail_match:
            cleaned = _clean_name(tail_match.group(0), cfg=cfg, require_surname=True)
            if cleaned:
                _add(cleaned, edge_type_hint="heard_of")

    # ---- 同轮候选名前缀/后缀包含去重（Part 1-1） ----
    # 对 mentions 里两两检查：若 A 是 B 的前缀或后缀且 A 更短 → 丢弃 A，保留 B。
    # 典型场景："还有周子墨也是我朋友"同时抽出 "周子"（纯姓氏 2 字）和 "周子墨"（3 字）。
    mentions = _deduplicate_overlapping_names(mentions)

    return mentions


def _deduplicate_overlapping_names(mentions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """同轮抽取候选名的前缀/后缀包含去重。

    规则：
    - 若 A 是 B 的前缀或后缀（A ≠ B），len(A) < len(B) → 丢弃 A，保留 B。
    - 纯姓氏（只含姓+1字后缀，或长度 < 另一个候选）一律让渡。
    - 保留顺序由原始 mentions 顺序决定（stable dedup）。
    """
    if len(mentions) <= 1:
        return mentions

    kept: List[Dict[str, Any]] = []
    # 收集所有干净名字（已 _clean_name 过）
    all_names = [str(m.get("name") or "").strip() for m in mentions]

    def _should_discard(short_name: str, long_name: str) -> bool:
        """短名是否应该因为被长名包含而丢弃。"""
        if short_name == long_name or not short_name or not long_name:
            return False
        if len(short_name) >= len(long_name):
            return False
        # 前缀或后缀包含
        if long_name.startswith(short_name) or long_name.endswith(short_name):
            return True
        # 反向（长名是短名的前缀）→ 不该丢短的，跳过
        if short_name.startswith(long_name) or short_name.endswith(long_name):
            return False
        return False

    # 对每个候选，检查是否被同轮其他候选包含
    for idx, m in enumerate(mentions):
        name = all_names[idx]
        discarded = False
        for j, other in enumerate(mentions):
            if j == idx:
                continue
            other_name = all_names[j]
            if _should_discard(name, other_name):
                discarded = True
                break
        if not discarded:
            kept.append(m)

    return kept


def _extract_first_relation(text: str, cfg: Optional[Mapping[str, Any]] = None) -> str:
    cfg = cfg or load_social_propagation_config()
    for r in cfg.get("relation_keywords") or []:
        if r in text:
            return r
    return ""


# ======================================================================
# propagate_forward / propagate_backward — orchestrator 调用的薄入口
# ======================================================================


def propagate_forward(
    *,
    user_message: str,
    char_entity_id: str,
    user_entity_id: str,
    user_event_id: str = "",
    events_service: Any = None,
    data_dir: Optional[str] = None,
    entities: Any = None,
    current_seq: Optional[int] = None,
) -> Dict[str, Any]:
    """用户消息 → 角色侧 knowledge edges + shadow entities + 系统事件。

    返回：{new_edges, new_shadows, mentions_count, shadow_events, edge_events}
    """
    mentions = extract_mentions(user_message)
    new_edges: List[Dict[str, Any]] = []
    new_shadows: List[Dict[str, Any]] = []
    shadow_events: List[str] = []
    edge_events: List[str] = []

    for m in mentions:
        # 1. upsert shadow（已匹配 authority entity 则返回 linked_entity_id）
        shadow = upsert_from_mention(
            name=m["name"],
            authority="user_message",
            source_entity_id=str(user_entity_id),
            source_event_id=str(user_event_id),
            relation=m.get("relation") or "",
            entities=entities,
            current_seq=current_seq,
            data_dir=data_dir,
        )
        new_shadows.append(shadow)

        edge_type_hint = m.get("edge_type_hint") or "heard_of"

        # 2. 查 knowledge_network 是否已存在同 source/target/type edge（repeat 不追加 system event）
        already_has_edge = False
        try:
            existing_list = kn_list_edges(
                source_entity_id=str(char_entity_id),
                edge_type=str(edge_type_hint),
                limit=50,
                data_dir=data_dir,
            )
            for ee in existing_list:
                if str(ee.get("target_name") or "") == str(m["name"]):
                    already_has_edge = True
                    break
        except Exception:
            pass

        # 3. 写 knowledge edge（repeat 时 bump confidence，不追加 event）
        edge_data = kn_record_edge(
            source_entity_id=str(char_entity_id),
            target_name=m["name"],
            edge_type=str(edge_type_hint),
            speaker_entity_id=str(user_entity_id),
            source_event_id=str(user_event_id),
            quote=str(user_message)[:100],
            visibility="character",
            data_dir=data_dir,
            current_seq=current_seq,
        )
        new_edges.append(edge_data)

        # 4. 系统事件（只在新建 shadow 或新建 edge 时追加；repeat 不追加）
        if events_service is not None:
            shadow_created = bool(shadow.get("created"))
            if shadow_created:
                try:
                    se = events_service.append_event(
                        initiator="system:propagation",
                        initiator_kind=InitiatorKind.SYSTEM.value,
                        action="shadow_entity_recorded",
                        action_type="shadow_entity_recorded",
                        payload={
                            "shadow_name": m["name"],
                            "authority": "user_message",
                            "source_entity_id": str(user_entity_id),
                            "linked_entity_id": shadow.get("linked_entity_id"),
                        },
                    )
                    shadow_events.append(se.event_id if hasattr(se, "event_id") else se.get("event_id", "") if isinstance(se, dict) else "")
                except Exception:
                    pass
            if not already_has_edge:
                try:
                    ee = events_service.append_event(
                        initiator="system:propagation",
                        initiator_kind=InitiatorKind.SYSTEM.value,
                        action="network_mention",
                        action_type="network_mention",
                        payload={
                            "source_entity_id": str(char_entity_id),
                            "target_name": m["name"],
                            "edge_type": str(edge_type_hint),
                            "speaker_entity_id": str(user_entity_id),
                            "quote": str(user_message)[:120],
                            "visibility": "character",
                        },
                    )
                    edge_events.append(ee.event_id if hasattr(ee, "event_id") else ee.get("event_id", "") if isinstance(ee, dict) else "")
                except Exception:
                    pass

    return {
        "new_edges": new_edges,
        "new_shadows": new_shadows,
        "mentions_count": len(mentions),
        "shadow_events": shadow_events,
        "edge_events": edge_events,
    }


def propagate_backward(
    *,
    ai_message: str = "",
    ai_reply: str = "",
    char_entity_id: str,
    user_entity_id: str,
    ai_event_id: str = "",
    events_service: Any = None,
    data_dir: Optional[str] = None,
    entities: Any = None,
    current_seq: Optional[int] = None,
    reply_engine_name: str = "",
) -> Dict[str, Any]:
    """AI 回复 → 用户侧 knowledge edges（visibility=owner）。

    返回同 propagate_forward。
    兼容参数名：ai_message（推荐）+ ai_reply（旧版调用方）。

    Part 1-3：reply_engine_name 匹配禁用列表（default_reply_engine / default）时，
    跳过反向传播——固定模板内容不当角色陈述抽取，避免噪声边/影子。
    """
    # Part 1-3：default 引擎禁用反向传播
    # 空字符串表示"未传 engine 信息"→ 正常执行；只在显式传了 default 引擎名时才跳过
    _DISABLED_ENGINES = frozenset({"default_reply_engine", "default"})
    engine_key = str(reply_engine_name or "").strip().lower()
    if engine_key and engine_key in _DISABLED_ENGINES:
        return {
            "new_edges": [],
            "new_shadows": [],
            "mentions_count": 0,
            "shadow_events": [],
            "edge_events": [],
            "skipped_by_engine": True,
        }

    effective_message = str(ai_message or ai_reply or "")
    mentions = extract_mentions(effective_message)
    new_edges: List[Dict[str, Any]] = []
    new_shadows: List[Dict[str, Any]] = []
    shadow_events: List[str] = []
    edge_events: List[str] = []

    for m in mentions:
        shadow = upsert_from_mention(
            name=m["name"],
            authority="character_mention",
            source_entity_id=str(char_entity_id),
            source_event_id=str(ai_event_id),
            relation=m.get("relation") or "",
            entities=entities,
            current_seq=current_seq,
            data_dir=data_dir,
        )
        new_shadows.append(shadow)

        edge_type_hint = str(m.get("edge_type_hint") or "heard_of")

        # 查 knowledge_network 是否已存在同 source/target/type edge
        already_has_edge = False
        try:
            existing_list = kn_list_edges(
                source_entity_id=str(user_entity_id),
                edge_type=edge_type_hint,
                limit=50,
                data_dir=data_dir,
            )
            for ee in existing_list:
                if str(ee.get("target_name") or "") == str(m["name"]):
                    already_has_edge = True
                    break
        except Exception:
            pass

        edge_data = kn_record_edge(
            source_entity_id=str(user_entity_id),
            target_name=m["name"],
            edge_type=edge_type_hint,
            speaker_entity_id=str(char_entity_id),
            source_event_id=str(ai_event_id),
            quote=str(effective_message)[:100],
            visibility="owner",
            data_dir=data_dir,
            current_seq=current_seq,
        )
        new_edges.append(edge_data)

        # 系统事件（只在新建 shadow 或新建 edge 时追加）
        if events_service is not None:
            shadow_created = bool(shadow.get("created"))
            if shadow_created:
                try:
                    se = events_service.append_event(
                        initiator="system:propagation",
                        initiator_kind=InitiatorKind.SYSTEM.value,
                        action="shadow_entity_recorded",
                        action_type="shadow_entity_recorded",
                        payload={
                            "shadow_name": m["name"],
                            "authority": "character_mention",
                            "source_entity_id": str(char_entity_id),
                            "linked_entity_id": shadow.get("linked_entity_id"),
                        },
                    )
                    shadow_events.append(se.event_id if hasattr(se, "event_id") else se.get("event_id", "") if isinstance(se, dict) else "")
                except Exception:
                    pass
            if not already_has_edge:
                try:
                    ee = events_service.append_event(
                        initiator="system:propagation",
                        initiator_kind=InitiatorKind.SYSTEM.value,
                        action="network_mention",
                        action_type="network_mention",
                        payload={
                            "source_entity_id": str(user_entity_id),
                            "target_name": m["name"],
                            "edge_type": edge_type_hint,
                            "speaker_entity_id": str(char_entity_id),
                            "quote": str(effective_message)[:120],
                            "visibility": "owner",
                        },
                    )
                    edge_events.append(ee.event_id if hasattr(ee, "event_id") else ee.get("event_id", "") if isinstance(ee, dict) else "")
                except Exception:
                    pass

    return {
        "new_edges": new_edges,
        "new_shadows": new_shadows,
        "mentions_count": len(mentions),
        "shadow_events": shadow_events,
        "edge_events": edge_events,
    }
