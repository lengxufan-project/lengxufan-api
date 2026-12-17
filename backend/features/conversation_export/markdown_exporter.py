"""对话 Markdown 导出主逻辑（纯只读，无副作用）。

流程：
1. 解析 v2_data_dir（优先入参，其次 paths.V2_DATA_DIR）。
2. 读 events.jsonl 全部事件（行级容错），按 thread_id / session_id 过滤。
3. 读 memories.json / cognition.json / entities.json / scene.json，
   缺失则静默跳过对应段落。
4. 按事件原始顺序渲染 Markdown，追加记忆 / 认知可选段落。
5. 写入 EXPORT_DIR 下 conversation_YYYYMMDD_HHMMSS.md。
"""
from __future__ import annotations

import datetime as _dt
import json
import os
from typing import Any, Dict, List, Mapping, Optional

import paths

from .config_loader import load_config


def export_conversation_markdown(
    *,
    v2_data_dir: Optional[str] = None,
    out_dir: Optional[str] = None,
    thread_id: Optional[str] = None,
    session_id: Optional[str] = None,
    include_memories: Optional[bool] = None,
    include_cognition: Optional[bool] = None,
    char_id: Optional[str] = None,
) -> Dict[str, Any]:
    """只读导出对话为 Markdown。

    参数
    ----
    v2_data_dir: V2 数据根，默认 paths.V2_DATA_DIR
    out_dir: 覆盖输出目录，默认 paths.EXPORT_DIR
    thread_id: 过滤事件线程
    session_id: 过滤事件 session（payload.session_id 字段）
    include_memories: 覆盖开关；None 时走 config
    include_cognition: 覆盖开关
    char_id: 仅用于生成文件名，不读数据

    返回 dict：
        {markdown, file_path, written, event_count,
         memory_count, cognition_count, scene, thread_id, session_id}
    """
    cfg = load_config()
    data_dir = os.path.abspath(v2_data_dir or paths.V2_DATA_DIR)
    export_dir = os.path.abspath(out_dir or paths.EXPORT_DIR)

    final_inc_mem = (
        cfg["include_memories"] if include_memories is None else bool(include_memories)
    )
    final_inc_cog = (
        cfg["include_cognition"] if include_cognition is None else bool(include_cognition)
    )
    limit = cfg["default_event_limit"]

    events = _load_events(data_dir)
    events = _filter_events(events, thread_id=thread_id, session_id=session_id, limit=limit)

    memories = _load_json(os.path.join(data_dir, "memories.json"), default=[])
    cognitions = _load_json(os.path.join(data_dir, "cognition.json"), default={})
    entities = _load_json(os.path.join(data_dir, "entities.json"), default={})
    scene = _load_json(os.path.join(data_dir, "scene.json"), default={})

    markdown = _render_markdown(
        events=events,
        memories=memories if final_inc_mem else None,
        cognitions=cognitions if final_inc_cog else None,
        entities=entities,
        scene=scene,
        data_dir=data_dir,
        thread_id=thread_id,
        session_id=session_id,
    )

    os.makedirs(export_dir, exist_ok=True)
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_char = _safe_name(char_id or "conversation")
    filename = f"conversation_{safe_char}_{ts}.md" if safe_char != "conversation" else f"conversation_{ts}.md"
    file_path = os.path.join(export_dir, filename)
    with open(file_path, "w", encoding="utf-8") as fh:
        fh.write(markdown)

    return {
        "markdown": markdown,
        "file_path": file_path,
        "written": True,
        "event_count": len(events),
        "memory_count": len(memories) if isinstance(memories, list) else 0,
        "cognition_count": len(cognitions) if isinstance(cognitions, (list, Mapping)) else 0,
        "scene": scene,
        "thread_id": thread_id,
        "session_id": session_id,
        "included_memories": final_inc_mem,
        "included_cognition": final_inc_cog,
        "v2_data_dir": data_dir,
    }


# ---------- 内部 helper ----------

def _safe_name(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in str(name or ""))
    return cleaned.strip("_") or "conversation"


def _load_json(path: str, *, default: Any = None) -> Any:
    """读 JSON 文件，缺失或损坏返回 default。"""
    if not os.path.isfile(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


def _load_events(data_dir: str) -> List[Dict[str, Any]]:
    """按行读 events.jsonl；单行损坏跳过。"""
    path = os.path.join(data_dir, "events.jsonl")
    if not os.path.isfile(path):
        return []
    result: List[Dict[str, Any]] = []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    result.append(obj)
    except OSError:
        return []
    return result


def _filter_events(
    events: List[Dict[str, Any]],
    *,
    thread_id: Optional[str],
    session_id: Optional[str],
    limit: int,
) -> List[Dict[str, Any]]:
    if thread_id:
        events = [e for e in events if str(e.get("thread_id") or "") == thread_id]
    if session_id:
        events = [
            e for e in events
            if str((e.get("payload") or {}).get("session_id") or "") == session_id
        ]
    if limit > 0 and len(events) > limit:
        events = events[-limit:]
    return events


def _render_markdown(
    *,
    events: List[Dict[str, Any]],
    memories: Optional[Any],
    cognitions: Optional[Any],
    entities: Any,
    scene: Any,
    data_dir: str,
    thread_id: Optional[str],
    session_id: Optional[str],
) -> str:
    lines: List[str] = []
    lines.append("# 对话导出")
    lines.append("")
    lines.append(f"- 生成时间：{_dt.datetime.now().isoformat(timespec='seconds')}")
    lines.append(f"- 数据源：`{data_dir}`")
    if thread_id:
        lines.append(f"- 线程：`{thread_id}`")
    if session_id:
        lines.append(f"- 会话：`{session_id}`")
    lines.append(f"- 事件数：{len(events)}")
    lines.append("")

    # 场景快照
    if isinstance(scene, Mapping) and scene:
        lines.append("## 场景快照")
        lines.append("")
        for key in ("location", "narrative_time", "tick", "mainline_thread",
                    "mainline_status", "mainline_goal", "mainline_turns"):
            if key in scene:
                lines.append(f"- {key}: `{scene.get(key)}`")
        present = scene.get("present_entities")
        if present:
            names = []
            for item in present:
                if isinstance(item, Mapping):
                    names.append(str(item.get("name") or item.get("entity_id") or ""))
                else:
                    names.append(str(item))
            names = [n for n in names if n]
            if names:
                lines.append(f"- 在场者：{', '.join(names)}")
        lines.append("")

    # 事件流（用户 / AI 对话）
    lines.append("## 事件流")
    lines.append("")
    if not events:
        lines.append("_（无事件）_")
        lines.append("")
    else:
        for evt in events:
            lines.extend(_render_event(evt))
        lines.append("")

    # 记忆（可选）
    if memories is not None:
        lines.append("## 记忆摘要")
        lines.append("")
        if isinstance(memories, list) and memories:
            for item in memories:
                if not isinstance(item, Mapping):
                    continue
                anchor = item.get("source_anchor") if isinstance(item.get("source_anchor"), Mapping) else {}
                anchor = item.get("anchor") if isinstance(item.get("anchor"), Mapping) else anchor
                ev_id = str(anchor.get("event_id") or "")
                content = str(item.get("content") or "").replace("\n", " ").strip()
                if not content:
                    continue
                lines.append(f"- `{item.get('kind', '?')}` {content}  _(event={ev_id})_")
        else:
            lines.append("_（无记忆数据）_")
        lines.append("")

    # 认知（可选）
    if cognitions is not None:
        lines.append("## 认知快照")
        lines.append("")
        beliefs: List[Dict[str, Any]] = []
        if isinstance(cognitions, Mapping):
            beliefs = list(cognitions.get("active_beliefs") or [])
            misconceptions = list(cognitions.get("misconceptions") or [])
        elif isinstance(cognitions, list):
            beliefs = cognitions
            misconceptions = []
        else:
            beliefs = []
            misconceptions = []
        if beliefs:
            lines.append("**活跃信念**")
            for b in beliefs:
                if not isinstance(b, Mapping):
                    continue
                lines.append(f"- {b.get('value', '')} (置信度 {float(b.get('confidence', 0)):.0%})")
        if misconceptions:
            lines.append("")
            lines.append("**误解**")
            for m in misconceptions:
                if isinstance(m, Mapping):
                    lines.append(f"- {m.get('value', '')}")
        if not beliefs and not misconceptions:
            lines.append("_（无认知数据）_")
        lines.append("")

    return "\n".join(lines)


def _render_event(evt: Dict[str, Any]) -> List[str]:
    lines: List[str] = []
    initiator = str(evt.get("initiator") or "未知")
    kind = str(evt.get("initiator_kind") or "?").upper()
    action = str(evt.get("action") or "").strip()
    ev_time = str(evt.get("event_time") or "")
    seq = str(evt.get("sequence") or "")
    ev_id = str(evt.get("event_id") or "")
    thread = str(evt.get("thread_id") or "")
    lines.append(f"### [{kind}] {initiator}  (seq={seq}, thread=`{thread}`, t=`{ev_time}`)")
    lines.append("")
    # 多行 action 原样保留
    if action:
        for sub in action.splitlines():
            lines.append(f"> {sub}")
    else:
        lines.append("_（无正文）_")
    lines.append("")
    return lines
