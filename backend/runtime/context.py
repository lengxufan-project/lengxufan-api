"""ChatContext：handle_chat 的轻量上下文 dataclass。

目的：让 handle_chat 内部各阶段函数通过同一个 context 传参，
避免 20+ 个位置参数；同时作为 FeatureStage.run(ctx) 的唯一输入。

保持字段扁平可序列化，不直接暴露 EntityService / EventService 等复杂对象
（那些由 VirtualBeingOrchestrator 自己持有）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional


@dataclass
class ChatContext:
    """handle_chat 单次对话的可传递上下文。"""

    # ---- 输入 ----
    user_id: str = "demo"
    char_id: str = "lengxufan"
    message: str = ""
    session_id: str = ""
    thread_id: str = "main"
    location: Optional[str] = None
    reply_engine: Optional[Any] = None
    # 对话语义：user_char = 用户对角色（默认）；char_char = 角色对角色（10C-2）。
    dialog_type: str = "user_char"
    # char_char 时：说话者角色 id（target 是 char_id）。
    speaker_char_id: str = ""
    # Phase 12C：channel = public（默认，co_presence 公开传播）或 private（私聊，跳过 co_presence）。
    channel: str = "public"

    # ---- 实体 & 场景 ----
    char_entity_id: str = ""
    user_entity_id: str = ""
    character_view: Dict[str, Any] = field(default_factory=dict)
    user_view: Dict[str, Any] = field(default_factory=dict)
    # char_char 时：说话者角色实体。此时 user_entity_id / user_view 被复用为
    # 说话者角色（以驱动关系 pair、认知、co_presence 等现有逻辑），但语义上不是用户。
    speaker_char_entity_id: str = ""
    speaker_char_view: Dict[str, Any] = field(default_factory=dict)
    speaker_type: str = "user"  # "user" 或 "char"
    scene_state: Dict[str, Any] = field(default_factory=dict)
    effective_thread: str = "main"
    resolved_location: str = ""

    # ---- 事件 ----
    user_event: Optional[Any] = None
    ai_event: Optional[Any] = None

    # ---- 认知 & 记忆 ----
    cognition_snapshot: Dict[str, Any] = field(default_factory=lambda: {"active_beliefs": [], "misconceptions": []})
    memories: List[Any] = field(default_factory=list)
    recent_dialogue_block: str = ""

    # ---- character_life 加载结果 ----
    char_life: Dict[str, Any] = field(default_factory=dict)

    # ---- 各类 notes / 中间结果 ----
    char_life_name: str = ""
    user_lore_notes: List[Dict[str, Any]] = field(default_factory=list)
    preferences_notes: List[Dict[str, Any]] = field(default_factory=list)
    plans_notes: List[Dict[str, Any]] = field(default_factory=list)
    char_network_edges: List[Dict[str, Any]] = field(default_factory=list)
    expression_profile: Dict[str, Any] = field(default_factory=dict)
    scene_props: Dict[str, Any] = field(default_factory=dict)
    knowledge: Dict[str, Any] = field(default_factory=dict)
    character_state: Dict[str, Any] = field(default_factory=dict)
    body_notes: List[str] = field(default_factory=list)
    contact_notes: List[str] = field(default_factory=list)
    contact_ended_count: int = 0
    relationship_stage: Dict[str, Any] = field(default_factory=dict)
    social_context_key: str = ""
    social_identity_notes: List[Dict[str, Any]] = field(default_factory=list)
    proactive_actions_notes: List[Dict[str, Any]] = field(default_factory=list)
    environment_notes: str = ""
    behavior_intent_notes: List[str] = field(default_factory=list)
    subjective_notes: List[str] = field(default_factory=list)
    reflection_notes: List[str] = field(default_factory=list)
    meta_trace_notes: List[str] = field(default_factory=list)
    narrative_identity: str = ""
    goal_stack_notes: List[str] = field(default_factory=list)

    # ---- reply ----
    engine: Optional[Any] = None
    reply: str = ""
    secret_blocked: bool = False
    secret_hits: int = 0
    reply_error: str = ""

    # ---- 记忆写入信号 ----
    user_signal: Dict[str, Any] = field(default_factory=dict)
    ai_signal: Dict[str, Any] = field(default_factory=dict)
    degraded: int = 0

    # ---- hostility ----
    hostility_before: int = 0
    hostility_after: int = 0
    hostility_delta_val: int = 0
    hostility_signals: List[str] = field(default_factory=list)

    # ---- 通用扩展：各 stage 可往里塞 ----
    extras: Dict[str, Any] = field(default_factory=dict)
