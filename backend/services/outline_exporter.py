"""剧情大纲 Markdown 渲染（纯函数）。

输入只使用 orchestrator 提供的只读快照（公开视图 + 认知 + 场景 + 事件），
不读取实体 secrets / identity_core，也不产生任何写入。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

PLACEHOLDER = "暂无记录"

# [V1 内联] 以下常量和函数从已归档的 services.prompt_builder 迁入，
# 因为 outline_exporter 是 V2 模块，不应再依赖 V1 prompt_builder。
_CAPABILITY_CONSTRAINTS: Dict[str, str] = {
    "genius": "[系统约束：你是天才，回答专业问题可以给出准确结论，但仍要克制。]",
    "ordinary": "[系统约束：你是普通人，专业问题只能给出常识性判断，不确定就说不确定。]",
    "struggling": "[系统约束：你是学渣，对医学等专业问题只能表达不确定，禁止给出诊断或结论。]",
}
_DEFAULT_CAPABILITY_TIER = "ordinary"
_CAPABILITY_ALIASES: Dict[str, str] = {
    "天才": "genius",
    "学霸": "genius",
    "普通人": "ordinary",
    "普通": "ordinary",
    "常人": "ordinary",
    "学渣": "struggling",
    "差生": "struggling",
    "学困生": "struggling",
}


def _resolve_capability_tier(public_attributes: Mapping[str, Any]) -> str:
    raw = str((public_attributes or {}).get("capability_tier") or "").strip().lower()
    if not raw:
        return _DEFAULT_CAPABILITY_TIER
    resolved = _CAPABILITY_ALIASES.get(raw, raw)
    return resolved if resolved in _CAPABILITY_CONSTRAINTS else _DEFAULT_CAPABILITY_TIER


def render_novel_outline(
    snapshot: Mapping[str, Any],
    *,
    thread_id: str = "main",
    display_limit: Optional[int] = None,
) -> str:
    character = dict(snapshot.get("character") or {})
    scene = dict(snapshot.get("scene_state") or {})
    cognition = dict(snapshot.get("cognition_snapshot") or {})
    events = _sorted_events(snapshot.get("recent_events") or [])
    # display_limit 在 _event_section 过滤 system 后才应用（避免把对话事件截没了）

    char_id = str(snapshot.get("char_id") or character.get("entity_id") or "unknown")
    char_name = str(character.get("name") or char_id)
    start, end = _time_range(scene, events)

    lines: List[str] = [
        f"# {char_name}（{char_id}） · 剧情大纲（{start} ~ {end}）",
        "",
        "## 当前场景",
        f"- 地点：{_text(scene.get('location'))}",
        f"- 叙事时间：{_text(scene.get('narrative_time'))}",
        f"- Tick：{int(scene.get('tick') or 0)}",
        f"- 主线目标：{_text(scene.get('mainline_goal'))}",
        f"- 主线状态：{_text(scene.get('mainline_status'))}",
        f"- 在场者：{_entities(scene.get('present_entities'))}",
        f"- 信息渠道：{_text('；'.join(str(item) for item in (scene.get('info_channels') or [])))}",
        "",
    ]
    lines.extend(_character_section(character, cognition))
    lines.extend(_event_section(events, display_limit=display_limit))
    lines.extend(_clue_section(scene, thread_id))
    return "\n".join(lines).rstrip() + "\n"


def _character_section(
    character: Mapping[str, Any],
    cognition: Mapping[str, Any],
) -> List[str]:
    attrs = dict(character.get("public_attributes") or {})
    tier = _resolve_capability_tier(attrs)
    raw_tier = str(attrs.get("capability_tier") or "").strip() or "未设置（默认 ordinary）"

    lines: List[str] = [
        "## 人物近况",
        f"- 角色：{_text(character.get('name'))}（{_text(character.get('entity_id'))}）",
        f"- 能力档位：{raw_tier}（标准档 {tier}）",
        "- 公开属性：",
    ]
    if attrs:
        for key in sorted(attrs):
            lines.append(f"  - {key}：{_text(attrs[key])}")
    else:
        lines.append(f"  - {PLACEHOLDER}")

    lines.append("- 认知摘要（以对话对象为主体）：")
    beliefs = list(cognition.get("active_beliefs") or [])
    if beliefs:
        for item in beliefs:
            confidence = float(item.get("confidence") or 0)
            lines.append(
                "  - {predicate}：{value}（confidence={confidence:.1f}，status={status}，证据={evidence}）".format(
                    predicate=_text(item.get("predicate")),
                    value=_text(item.get("value")),
                    confidence=confidence,
                    status=_text(item.get("status")),
                    evidence=_evidence_id(item),
                )
            )
    else:
        lines.append(f"  - {PLACEHOLDER}")
    lines.append("")
    return lines


def _event_section(events: List[Mapping[str, Any]], *, display_limit: Optional[int] = None) -> List[str]:
    lines: List[str] = ["## 最近事件"]
    if not events:
        lines.extend([f"- {PLACEHOLDER}", ""])
        return lines
    # 过滤掉 system 事件（world_tick / user_lore_claim / rules 等），
    # 只渲染 User/AI 对话事件，保持大纲可读性。
    dialogue = [e for e in events if str(e.get("initiator_kind") or "").lower() in ("user", "ai")]
    if display_limit and len(dialogue) > display_limit:
        # 取最后 N 条（最近的）
        dialogue = dialogue[-display_limit:]
    if not dialogue:
        lines.extend([f"- {PLACEHOLDER}", ""])
        return lines
    for index, event in enumerate(dialogue, start=1):
        kind = str(event.get("initiator_kind") or "").lower()
        label = {"user": "[User]", "ai": "[AI]"}.get(kind, f"[{kind or 'Unknown'}]")
        action = str(event.get("action") or "").replace("\r", " ").replace("\n", " / ")
        lines.append(
            f"{index}. {label} {_text(event.get('event_time'))} — {action}"
        )
    lines.append("")
    return lines


def _clue_section(scene: Mapping[str, Any], thread_id: str) -> List[str]:
    status = str(scene.get("mainline_status") or "idle")
    goal = str(scene.get("mainline_goal") or "").strip()
    threads = str(scene.get("mainline_thread") or thread_id or "main")
    turns = int(scene.get("mainline_turns") or 0)

    lines: List[str] = ["## 推进中的线索"]
    if status == "active" and goal:
        lines.extend([
            f"- 当前主线：{goal}",
            f"- 线程：{threads}",
            f"- 状态：进行中（已进行 {turns} 轮）",
            f"- 未完成事项：完成「{goal}」",
        ])
    elif status == "completed" and goal:
        lines.append(f"- 当前无进行中的主线（最近主线「{goal}」已完成）")
    else:
        lines.append(f"- {PLACEHOLDER}")
    return lines


def _sorted_events(events: Any) -> List[Mapping[str, Any]]:
    """按叙事顺序 event_time 正序；同时间按 sequence 稳定排序。"""
    items = [dict(item) for item in events if isinstance(item, Mapping)]
    items.sort(key=lambda item: (
        str(item.get("event_time") or ""),
        int(item.get("sequence") or 0),
    ))
    return items


def _time_range(
    scene: Mapping[str, Any],
    events: List[Mapping[str, Any]],
) -> tuple[str, str]:
    if events:
        return _text(events[0].get("event_time")), _text(events[-1].get("event_time"))
    current = _text(scene.get("narrative_time"))
    return current, current


def _entities(items: Any) -> str:
    names: List[str] = []
    for item in items or []:
        if isinstance(item, Mapping):
            name = str(item.get("name") or "").strip()
            entity_id = str(item.get("entity_id") or "").strip()
            if name and entity_id:
                names.append(f"{name}（{entity_id}）")
            elif name or entity_id:
                names.append(name or entity_id)
        elif item:
            names.append(str(item))
    return "、".join(names) if names else PLACEHOLDER


def _evidence_id(belief: Mapping[str, Any]) -> str:
    evidence = list(belief.get("evidence") or [])
    if not evidence:
        return "unknown"
    first = evidence[0] or {}
    return str(first.get("event_id") or first.get("anchor_id") or "unknown")


def _text(value: Any) -> str:
    text = str(value or "").strip()
    return text or PLACEHOLDER
