"""最近对话收集 + 渲染（只读 events 公开字段，不读 secrets）。

- 从 event_service.list_events(thread_id, limit=2*N) 取最近事件；
- 只取 initiator_kind ∈ {user, ai} 的对话事件；
- 每轮 user/ai 合并成一个对话单元（按时间顺序，先 user 后 ai）；
- 渲染成 Markdown 行，截断单轮过长的 action。
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from .config_loader import load_config


def collect_recent_events(
    event_service,
    *,
    thread_id: Optional[str] = None,
    session_id: Optional[str] = None,
    turns: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """返回最近 N 轮对话事件的列表（按发生时间正序）。

    参数
    ----
    event_service: events.EventService 实例（需有 list_events() 方法）
    thread_id: 过滤线程
    session_id: 过滤 session（从 payload.session_id 匹配）
    turns: 覆盖配置里的 recent_turns

    返回 list[event_dict]，每条只暴露 initiator_kind / initiator / action / event_time / sequence。
    """
    cfg = load_config()
    target_turns = int(turns) if turns else cfg["recent_turns"]

    # 一轮 = user + ai，list_events 用 limit=2*N 上限保证够取到
    raw_limit = max(target_turns * 2, 20)
    try:
        all_events = event_service.list_events(thread_id=thread_id, limit=raw_limit)
    except TypeError:
        # 旧签名兼容：thread_id 作位置参数
        all_events = event_service.list_events(thread_id, raw_limit)

    # list_events 默认按时间倒序，反转成正序；之后过滤对话事件
    if all_events and all_events[0].get("sequence", 0) > all_events[-1].get("sequence", 0):
        all_events = list(reversed(all_events))

    session_str = str(session_id or "").strip()
    dialogue_only = []
    for ev in all_events:
        kind = str(ev.get("initiator_kind") or "").lower()
        if kind not in {"user", "ai"}:
            continue
        if session_str:
            payload = ev.get("payload") or {}
            if str(payload.get("session_id") or "") != session_str:
                continue
        dialogue_only.append(_sanitize(ev))

    # 只取最近 target_turns 轮（按 thread 内 user/ai 配对数，不是事件条数）
    return _tail_turns(dialogue_only, target_turns)


def build_recent_dialogue_block(
    event_service,
    *,
    thread_id: Optional[str] = None,
    session_id: Optional[str] = None,
    turns: Optional[int] = None,
    current_user_id: Optional[str] = None,
    current_char_name: Optional[str] = None,
) -> str:
    """渲染成 Markdown 文本，供 prompt_builder 注入。"""
    cfg = load_config()
    events = collect_recent_events(
        event_service,
        thread_id=thread_id,
        session_id=session_id,
        turns=turns,
    )
    if not events:
        return "_（无最近对话）_"

    lines: List[str] = []
    for ev in events:
        kind = str(ev.get("initiator_kind") or "").lower()
        initiator = str(ev.get("initiator") or "")
        action = str(ev.get("action") or "").strip().replace("\n", " ")
        max_chars = cfg["max_chars_per_turn"]
        if len(action) > max_chars:
            action = action[: max_chars - 1] + "…"

        label = "用户" if kind == "user" else "AI"
        display_name = current_user_id if (kind == "user" and current_user_id) else initiator
        if kind == "ai":
            display_name = current_char_name or initiator
        lines.append(f"- **{label} · {display_name}**（{ev.get('event_time', '')}）：{action}")

    return "\n".join(lines)


# ---------- 内部 ----------

def _sanitize(ev: Dict[str, Any]) -> Dict[str, Any]:
    """保留公开字段，不泄漏 event 内部私有字段。"""
    return {
        "event_id": str(ev.get("event_id") or ""),
        "initiator": str(ev.get("initiator") or ""),
        "initiator_kind": str(ev.get("initiator_kind") or ""),
        "action": str(ev.get("action") or ""),
        "event_time": str(ev.get("event_time") or ""),
        "sequence": ev.get("sequence"),
    }


def _tail_turns(events: List[Dict[str, Any]], target_turns: int) -> List[Dict[str, Any]]:
    """按 thread 内的 user/ai 轮次切尾：
    每遇到一个 user 事件算新一轮（配一个 ai 事件）。
    不足 target_turns 则返回全部。"""
    # 把 user 事件当作一轮的起点，统计 user 事件的序数
    turn_indices: List[int] = []
    for idx, ev in enumerate(events):
        if str(ev.get("initiator_kind") or "").lower() == "user":
            turn_indices.append(idx)
    if not turn_indices:
        # 没有 user 事件（纯 AI 输出）—— 最后一条 AI 事件算一轮
        return events[-1:] if events else []
    if len(turn_indices) <= target_turns:
        return events
    start_idx = turn_indices[-target_turns]
    return events[start_idx:]
