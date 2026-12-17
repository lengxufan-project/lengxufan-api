"""meta_cognition：元认知持续层 — System 3 最小 MVP。

职责：
1) 每轮末尾 build_post_trace — 规则合成一条 trace（narrative_intent / emotional_state / drift_flag）；
2) check_drift — reply 里出现与 narrative_identity 的 values_keywords 冲突词时标 drift_flag=true；
3) goal_stack — 从 plans 同步 active goals，status 变化写 goal_status_changed 系统事件；
4) 写 meta_traces.jsonl（追加）+ goal_stack.json；
5) drift 首次出现写 meta_drift_detected 系统事件（白名单登记，重复不无限追加）。

不调 LLM；不读 secrets；不强行改写 reply，只记录。
"""
from features.meta_cognition.config_loader import load_meta_config, get_char_identity
from features.meta_cognition.store import MetaTraceStore, GoalStackStore
from features.meta_cognition.service import (
    build_post_trace,
    check_drift,
    render_meta_trace_notes,
    render_identity_note,
    render_goal_notes,
    refresh_goal_stack,
)

__all__ = [
    "load_meta_config",
    "get_char_identity",
    "MetaTraceStore",
    "GoalStackStore",
    "build_post_trace",
    "check_drift",
    "render_meta_trace_notes",
    "render_identity_note",
    "render_goal_notes",
    "refresh_goal_stack",
]
