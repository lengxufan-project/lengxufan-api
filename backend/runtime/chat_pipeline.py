"""chat_pipeline：handle_chat 分阶段实现 + FeatureRegistry。

VirtualBeingOrchestrator.handle_chat() 是薄壳，实际逻辑都在这里。

设计：
- FeatureStage 定义一个可插拔阶段，depends_on 控制拓扑序。
- FeatureRegistry 维护所有已注册 stage，run(orch, ctx, mark) 按拓扑序执行。
- 单个 stage 抛异常只记 trace failure，不阻断整轮对话。
- trace 结构保持原有 "stage" + "elapsed_ms" + 摘要字段不变（由 orchestrator 外层 mark() 统一包装）。

run_chat_pipeline 已将各阶段拆到 stages.py，保持 trace stage 名称与顺序完全一致。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional, Sequence

from cognition import CognitionService  # noqa: F401
from entities import EntityService, EntityRecord, IdentityCore  # noqa: F401
from events import EventService  # noqa: F401
from features.character_life.service import get_character_life
from features.co_presence.propagate import discover_and_propagate as process_co_presence
from features.dialogue_context import build_recent_dialogue_block
from features.item_lifecycle.advance import advance_scene_items
from features.item_lifecycle.config_loader import load_config as _load_ilc_config
from features.knowledge_network.service import get_visible_edges_for
from features.plans.service import (
    check_expired_plans,
    extract_and_record_plan as process_plans,
    get_active_plans,
)
from features.preferences.service import (
    extract_and_record as process_preferences,
    get_preferences_notes,
)
from features.seed_entities.loader import load_seed_entities
from features.social_propagation.propagation import propagate_backward, propagate_forward
from features.user_lore.service import (
    get_user_lore_notes,
    process_user_lore,
)

from .context import ChatContext
from .hostility import DEFAULT_HOSTILITY
from .reply_fallback import default_reply_engine

logger = logging.getLogger(__name__)


# ============================================================
# FeatureStage + FeatureRegistry
# ============================================================

class FeatureStage:
    """可插拔阶段。depends_on 控制运行顺序（list of stage names）。"""

    __slots__ = ("name", "depends_on", "enabled", "run")

    def __init__(
        self,
        name: str,
        run: Callable[["_Host", ChatContext], Dict[str, Any]],
        *,
        depends_on: Optional[Sequence[str]] = None,
        enabled: bool = True,
    ):
        self.name = name
        self.run = run
        self.depends_on = list(depends_on or [])
        self.enabled = enabled


class FeatureRegistry:
    """按拓扑序执行注册 stage；单个异常不阻断。"""

    def __init__(self, stages: Optional[Sequence[FeatureStage]] = None):
        self._stages: Dict[str, FeatureStage] = {}
        if stages:
            for st in stages:
                self.register(st)

    def register(self, stage: FeatureStage) -> None:
        self._stages[stage.name] = stage

    def stage_names(self) -> List[str]:
        return list(self._stages.keys())

    def _topo_order(self) -> List[str]:
        """按 depends_on 拓扑排序；找不到依赖的 stage 放到末尾。"""
        ordered: List[str] = []
        visited: set = set()

        def _walk(name: str, stack: set) -> None:
            if name in visited:
                return
            if name in stack:
                # 循环依赖 → 跳过
                return
            stage = self._stages.get(name)
            if stage is None:
                return
            stack.add(name)
            for dep in stage.depends_on:
                _walk(dep, stack)
            stack.discard(name)
            visited.add(name)
            ordered.append(name)

        for name in self._stages:
            _walk(name, set())
        return ordered

    def run(
        self,
        host: "_Host",
        ctx: ChatContext,
        mark: Callable[..., None],
    ) -> None:
        for name in self._topo_order():
            stage = self._stages[name]
            if not stage.enabled:
                continue
            try:
                summary = stage.run(host, ctx) or {}
                summary.setdefault("stage", name)
                mark(**summary)
            except Exception as exc:
                logger.exception("[FeatureRegistry] stage=%s 异常：%s", name, exc)
                mark(stage=name, error=str(exc)[:200])


# ============================================================
# Host：一个轻量协议，让 stage 能访问 orchestrator 的服务
# ============================================================

class _Host:
    """orchestrator 在 chat pipeline 里的接口面。

    只暴露 pipeline 需要的属性；不继承 VirtualBeingOrchestrator
    避免循环引用。orchestrator.handle_chat() 把 self 包装成 _Host 传入。
    """

    def __init__(self, orch: Any) -> None:
        self.orch = orch

    @property
    def entities(self) -> EntityService:
        return self.orch._entities

    @property
    def events(self) -> EventService:
        return self.orch._events

    @property
    def cognition(self) -> CognitionService:
        return self.orch._cognition

    @property
    def memory(self) -> Any:
        return self.orch._memory

    @property
    def data_dir(self) -> str:
        return self.orch._data_dir

    @property
    def reply_engine(self) -> Any:
        return self.orch._reply_engine

    def consistency_gate(self, config: Any) -> Any:
        from features.memory_cognition.consistency_gate import ConsistencyGate
        if self.orch._consistency_gate is None:
            self.orch._consistency_gate = ConsistencyGate(config)
        return self.orch._consistency_gate


# ============================================================
# 各 stage 实现（FeatureRegistry 用）
# ============================================================

def _stage_user_lore(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    lore_result = process_user_lore(
        user_id=str(ctx.user_id or ""),
        message=ctx.message,
        user_event_id=ctx.user_event.event_id,
        char_entity_id=str(ctx.char_entity_id or "character"),
        char_name=ctx.char_life_name,
        entities=host.entities,
        cognition=host.cognition,
        memory=host.memory,
        events=host.events,
        data_dir=host.data_dir or None,
        current_seq=int(ctx.scene_state.get("tick") or 0),
    )
    return {
        "claims_seen": len(lore_result.get("claims_upserted", [])),
        "events_appended": lore_result.get("events_appended", []),
        "promoted_count": len(lore_result.get("promoted_to_provisional", [])),
    }


def _stage_preferences(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    pref_result = process_preferences(
        user_id=str(ctx.user_id or ""),
        char_entity_id=str(ctx.char_entity_id or "character"),
        message=ctx.message,
        user_event_id=ctx.user_event.event_id,
        events_service=host.events,
        memory=host.memory,
        data_dir=host.data_dir or None,
    )
    return {
        "extracted": len(pref_result.get("preferences_extracted", [])),
        "upserted": len(pref_result.get("preferences_upserted", [])),
        "newly_created": len(pref_result.get("newly_created", [])),
        "events_appended": pref_result.get("events_appended", []),
    }


def _stage_plans(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    plan_result = process_plans(
        user_id=str(ctx.user_id or ""),
        char_entity_id=str(ctx.char_entity_id or "character"),
        message=ctx.message,
        user_event_id=ctx.user_event.event_id,
        current_seq=int(ctx.scene_state.get("tick") or 0),
        events_service=host.events,
        data_dir=host.data_dir or None,
    )
    expired_ids = check_expired_plans(
        current_seq=int(ctx.scene_state.get("tick") or 0),
        events_service=host.events,
        data_dir=host.data_dir or None,
    )
    summary: Dict[str, Any] = {
        "created": len(plan_result.get("plans_created", [])),
        "status_changed": len(plan_result.get("status_changed", [])),
        "events_appended": plan_result.get("events_appended", []),
    }
    if expired_ids:
        summary["plans_expired"] = len(expired_ids)
    return summary


def _stage_co_presence(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    from .stages import _known_character_names

    # Phase 12C：private channel（私聊）不跑 co_presence 公开传播
    if getattr(ctx, "channel", "public") != "public":
        return {
            "found": 0,
            "edges_created": 0,
            "edges_skipped_dedup": 0,
            "events_appended": [],
            "skipped": True,
        }

    speaker_name = str((getattr(ctx, "user_view", {}) or {}).get("name") or "")
    char_name = str((getattr(ctx, "character_view", {}) or {}).get("name") or "")
    copresence_result = process_co_presence(
        scene_location=str(ctx.scene_state.get("location") or ""),
        speaker_entity_id=str(ctx.user_entity_id or ""),
        current_char_entity_id=str(ctx.char_entity_id or ""),
        user_entity_id=str(ctx.user_entity_id or ""),
        user_message=ctx.message,
        user_event_id=ctx.user_event.event_id,
        events_service=host.events,
        data_dir=host.data_dir or None,
        current_seq=int(ctx.scene_state.get("tick") or 0),
        present_entities=ctx.scene_state.get("present_entities"),
        known_names=_known_character_names(host),
        speaker_name=speaker_name,
        char_name=char_name,
    )
    return {
        "found": len(copresence_result.get("co_present_found", [])),
        "edges_created": len(copresence_result.get("edges_created", [])),
        "edges_skipped_dedup": len(copresence_result.get("edges_skipped_dedup", [])),
        "events_appended": copresence_result.get("events_appended", []),
    }


def _stage_item_lifecycle(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    ilc_config = _load_ilc_config()
    item_events = advance_scene_items(
        entity_service=host.entities,
        events_service=host.events,
        scene_location=ctx.scene_state.get("location"),
        now_narrative=ctx.scene_state.get("narrative_time"),
        thread_id=ctx.effective_thread,
        config=ilc_config,
    )
    return {
        "changed_count": len(item_events),
        "changes": [
            {"entity_id": e["entity_id"], "new_state": e["new_state"]}
            for e in item_events
        ],
    }


def _stage_pending_concern(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    """pending_concern forward stage —— 观察触发 + resolve 检测 + 过期。

    在 user_event 之后执行：
    1. expire_overdue（每轮清理）
    2. record_observation（char 观察 user + user 提到 char）
    3. maybe_resolve（从 message + scene_props 检测 resolve_signals）
    """
    from features.pending_concern.service import (
        expire_overdue as _pc_expire,
        maybe_resolve as _pc_resolve,
        record_observation as _pc_record,
    )

    turn = int(ctx.scene_state.get("tick") or 0)
    data_dir = host.data_dir or None
    char_id = str(ctx.char_entity_id or "")
    user_id = str(ctx.user_entity_id or "")
    user_event_id = ctx.user_event.event_id

    expired = _pc_expire(current_turn=turn, data_dir=data_dir)

    # 单次调用：speaker=user（说了这条消息的人），receiver=char（接收方）
    # record_observation 内部根据"我/你/无指代"解析正确的 observer/subject 方向
    obs_result = _pc_record(
        speaker_entity_id=user_id,
        receiver_entity_id=char_id,
        message=ctx.message,
        source_event_id=user_event_id,
        turn=turn,
        events_service=host.events,
        data_dir=data_dir,
    )

    # 从当前 scene 里拿 scene_props 供 maybe_resolve 使用
    from events.scene_rules import scene_visible_items, scene_forbidden_items, scene_environment
    try:
        sc_props = {
            "visible_items": scene_visible_items(ctx.resolved_location),
            "forbidden_items": scene_forbidden_items(ctx.resolved_location),
            "environment": scene_environment(ctx.resolved_location),
        }
    except Exception:
        sc_props = {}

    # resolve 检测 —— subject 为 char（observer 观察到 char 有变化）
    resolved_char_result = _pc_resolve(
        subject_entity_id=char_id,
        message=ctx.message,
        scene_props=sc_props,
        source_event_id=user_event_id,
        turn=turn,
        events_service=host.events,
        memory_service=host.memory,
        data_dir=data_dir,
    )
    # resolve 检测 —— subject 为 user
    resolved_user_result = _pc_resolve(
        subject_entity_id=user_id,
        message=ctx.message,
        scene_props=sc_props,
        source_event_id=user_event_id,
        turn=turn,
        events_service=host.events,
        memory_service=host.memory,
        data_dir=data_dir,
    )

    ctx.pending_concern_created = obs_result.get("created", 0)
    ctx.pending_concern_resolved_count = (
        len(resolved_char_result.get("resolved", []))
        + len(resolved_user_result.get("resolved", []))
    )

    return {
        "created": ctx.pending_concern_created,
        "resolved": ctx.pending_concern_resolved_count,
        "expired": expired,
        "resolve_signals_found": (
            len(resolved_char_result.get("resolution_details", []))
            + len(resolved_user_result.get("resolution_details", []))
        ),
        "resolved_observer": obs_result.get("resolved_observer", ""),
        "resolved_subject": obs_result.get("resolved_subject", ""),
    }


def _stage_social_identity(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    """social_identity forward stage —— 解析群体上下文 + 注入 prompt_context。

    在 scene 解析后跑（location 已有 resolved_location）。
    """
    from features.social_identity.service import (
        get_identity as _si_identity,
        render_identity_notes as _si_notes,
        resolve_context as _si_resolve,
    )

    turn = int(ctx.scene_state.get("tick") or 0)
    data_dir = host.data_dir or None
    char_id = str(ctx.char_entity_id or "")
    user_id = str(ctx.user_entity_id or "")

    # 两端都 resolve（各自的 current_group 独立存）
    res_char = _si_resolve(
        scene_location=str(ctx.resolved_location or ""),
        entity_id=char_id,
        turn=turn,
        events_service=host.events,
        data_dir=data_dir,
    )

    ctx.social_context_key = res_char["context_key"]
    ctx.social_identity_notes = _si_notes(
        entity_id=char_id,
        context_key=res_char["context_key"],
        user_entity_id=user_id,
        data_dir=data_dir,
    )
    identity = _si_identity(
        entity_id=char_id, context_key=res_char["context_key"], data_dir=data_dir,
    )

    return {
        "context": res_char["context_key"],
        "role": identity.get("role_label", ""),
        "label": res_char["label"],
        "strictness": res_char["behavior_strictness"],
        "changed": res_char["changed"],
        "notes_count": len(ctx.social_identity_notes),
    }


def _stage_drives(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    """drives forward stage —— 四驱力衰减 + 事件增减 + 阈值跨越事件。

    每轮：
    1. decay（衰减）—— 对 char 和 user 都跑
    2. 从本轮上下文推断 event_key → apply_satisfaction
    3. 把 drives_notes / drive_pressure 塞进 ctx 供后续 prompt_context 用
    """
    from features.drives.service import (
        apply_satisfaction as _d_apply,
        decay as _d_decay,
        get_drive_pressure as _d_pressure,
        get_drives as _d_get,
    )

    turn = int(ctx.scene_state.get("tick") or 0)
    data_dir = host.data_dir or None
    char_id = str(ctx.char_entity_id or "")
    user_id = str(ctx.user_entity_id or "")

    # 1) 衰减
    decay_char = _d_decay(entity_id=char_id, turn=turn, events_service=host.events, data_dir=data_dir)
    decay_user = _d_decay(entity_id=user_id, turn=turn, events_service=host.events, data_dir=data_dir)

    # 2) 事件映射 → apply_satisfaction（两端都要应用，因为互动是双向的）
    event_keys = _map_context_to_drive_event_keys(ctx)
    sat_results: List[Dict[str, Any]] = []
    thresholds_total = 0
    for ek in event_keys:
        r_char = _d_apply(entity_id=char_id, event_key=ek, turn=turn,
                          events_service=host.events, data_dir=data_dir)
        r_user = _d_apply(entity_id=user_id, event_key=ek, turn=turn,
                          events_service=host.events, data_dir=data_dir)
        sat_results.extend([r_char, r_user])
        thresholds_total += len(r_char.get("threshold_changes", [])) + len(r_user.get("threshold_changes", []))

    # 3) notes + pressure
    from features.drives.service import render_drives_notes as _d_notes
    ctx.drives_notes_char = _d_notes(entity_id=char_id, data_dir=data_dir)
    ctx.drive_pressure_char = _d_pressure(entity_id=char_id, data_dir=data_dir)

    return {
        "updated": True,
        "decay_char": {k: round(v, 2) for k, v in decay_char.get("decayed", {}).items()},
        "decay_user": {k: round(v, 2) for k, v in decay_user.get("decayed", {}).items()},
        "event_keys_applied": event_keys,
        "threshold_changes": thresholds_total,
        "drive_pressure_char": ctx.drive_pressure_char,
        "char_drives": {k: round(v, 1) for k, v in _d_get(char_id, data_dir=data_dir).items()},
    }


def _map_context_to_drive_event_keys(ctx) -> List[str]:
    """从本轮 ChatContext 抽取能映射到 drives.satisfaction/depletion 事件的键。

    只做保守规则合成，不调 LLM；尽量多命中，由 drives.json 白名单过滤。
    """
    keys: List[str] = []

    # hostility —— char 公开属性中的敌意值。
    # 优先读 ctx.character_state（若已填充），否则回退 character_view.public_attributes，
    # 都没有时按默认中性值 20 处理（不映射任何 drive 事件）。
    # 阈值带（修复 9D 异常）：
    #   - 高敌意 >= 60 → hostility_up（safety 负向）
    #   - 低敌意 < 20  → hostility_down + no_threat（safety 正向）
    #   - 20 ~ 59 中性/警惕 → 不映射任何事件（普通非敌对消息 safety 只走 decay）
    hostility = 20
    try:
        cstate = ctx.character_state if isinstance(ctx.character_state, dict) else {}
        raw = cstate.get("hostility")
        if raw is None:
            cview = getattr(ctx, "character_view", {}) or {}
            raw = (cview.get("public_attributes") or {}).get("hostility")
        if raw is not None:
            hostility = int(raw)
    except (TypeError, ValueError):
        hostility = 20
    if hostility >= 60:
        keys.append("hostility_up")
    elif hostility < 20:
        keys.append("hostility_down")
        keys.append("no_threat")
    # 20 <= hostility < 60：中性区间，不映射 drive 事件

    # scene
    location = str(ctx.resolved_location or "")
    if location:
        safe_keywords = ("家", "房间", "卧室", "客厅", "书房", "基地", "宿舍")
        unsafe_keywords = ("巷", "胡同", "废弃", "阴暗", "地下", "暗巷")
        if any(k in location for k in safe_keywords):
            keys.append("safe_scene")
        elif any(k in location for k in unsafe_keywords):
            keys.append("unsafe_scene")

    # contact / co_presence
    contact_state = str(getattr(ctx, "contact_state", "") or "")
    if contact_state in ("allowed", "initiated"):
        keys.append("contact_allowed")
        keys.append("co_presence")
    elif contact_state == "rejected":
        keys.append("contact_rejected")

    # behavior_intent
    action_keys = list(getattr(ctx, "behavior_action_keys", []) or [])
    intimate_actions = {"hug", "hold_hands", "kiss", "caress"}
    if any(a in intimate_actions for a in action_keys):
        keys.append("intimate_gesture")

    # knowledge_network
    network_edges = list(getattr(ctx, "char_network_edges", []) or [])
    if network_edges:
        keys.append("network_mentioned")

    # scene_props
    scene_props = getattr(ctx, "scene_props", {}) or {}
    visible_items = scene_props.get("visible_items") or []
    curiosity_hints = ["书", "杂志", "新物件", "新物品", "新画", "新花"]
    if any(h in str(v) for h in curiosity_hints for v in visible_items):
        keys.append("new_knowledge")

    # 去重保留顺序
    seen = set()
    deduped = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            deduped.append(k)
    return deduped


def _stage_knowledge_network_fwd(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    is_char_char = str(getattr(ctx, "dialog_type", "user_char") or "user_char") == "char_char"
    if is_char_char:
        # char-char：跳过 user 侧的 social_propagation forward（其语义是"user 声称"，
        # 不应把 char 发言当作用户声明去建 user_lore/heard_of）。仍取 target 角色的可见边。
        propagate_fwd_result: Dict[str, Any] = {
            "new_edges": [],
            "new_shadows": [],
            "mentions_count": 0,
            "shadow_events": [],
            "edge_events": [],
        }
    else:
        propagate_fwd_result = propagate_forward(
            user_message=ctx.message,
            char_entity_id=str(ctx.char_entity_id),
            user_entity_id=str(ctx.user_entity_id),
            user_event_id=ctx.user_event.event_id,
            events_service=host.events,
            data_dir=host.data_dir or None,
            entities=host.entities,
            current_seq=int(ctx.scene_state.get("tick") or 0),
        )
    char_network_edges = get_visible_edges_for(
        entity_id=str(ctx.char_entity_id),
        limit=8,
        data_dir=host.data_dir or None,
    )
    ctx.char_network_edges = char_network_edges
    return {
        "edges_seen": len(propagate_fwd_result.get("new_edges", [])),
        "shadows_seen": len(propagate_fwd_result.get("new_shadows", [])),
        "mentions": propagate_fwd_result.get("mentions_count", 0),
        "shadow_events": len(propagate_fwd_result.get("shadow_events", [])),
        "edge_events": len(propagate_fwd_result.get("edge_events", [])),
        "visible_edges_for_char": len(char_network_edges),
    }


def _stage_knowledge_network_bwd(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    _engine_name = getattr(ctx.engine, "__name__", type(ctx.engine).__name__)
    propagate_bwd_result = propagate_backward(
        ai_reply=ctx.reply,
        char_entity_id=str(ctx.char_entity_id),
        user_entity_id=str(ctx.user_entity_id),
        ai_event_id=ctx.ai_event.event_id,
        events_service=host.events,
        data_dir=host.data_dir or None,
        entities=host.entities,
        current_seq=int(ctx.scene_state.get("tick") or 0),
        reply_engine_name=_engine_name,
    )
    return {
        "edges_seen": len(propagate_bwd_result.get("new_edges", [])),
        "shadows_seen": len(propagate_bwd_result.get("new_shadows", [])),
        "mentions": propagate_bwd_result.get("mentions_count", 0),
        "shadow_events": len(propagate_bwd_result.get("shadow_events", [])),
        "edge_events": len(propagate_bwd_result.get("edge_events", [])),
    }


def _stage_seed_entities_noop(host: _Host, ctx: ChatContext) -> Dict[str, Any]:
    """占位：确保 import 链完整；chat pipeline 不直接 seed。"""
    dicts = load_seed_entities()
    records = [EntityRecord.from_dict(item) for item in dicts]
    created = 0
    for record in records:
        if not host.entities.has_entity(record.entity_id):
            host.entities._repository.upsert(record)
            created += 1
    return {"seeded_this_run": created}


def _apply_char_interaction(ctx: ChatContext, orch: Any, mark: Callable[..., None]) -> None:
    """char-char 对话的关系演化 + drives 满足（Phase 10D）。

    在 ai_event 与 co_presence char_reply 之后执行；仅 dialog_type=char_char。
    复用 relationship_stage_changed / drive_state_changed 事件，不新增事件类型。
    """
    from features.char_interaction.service import apply_interaction

    try:
        host = getattr(ctx, "host", None)
        events_service = getattr(host, "events", None) if host is not None else getattr(orch, "_events", None)
        data_dir = getattr(host, "data_dir", None) if host is not None else getattr(orch, "_data_dir", None)
        memory_service = getattr(orch, "_memory", None)
        scene_state = getattr(ctx, "scene_state", None) or {}
        turn = int(scene_state.get("tick") or 0)

        result = apply_interaction(
            char_a=str(getattr(ctx, "speaker_char_entity_id", "") or ""),
            char_b=str(getattr(ctx, "char_entity_id", "") or ""),
            speaker_msg=str(getattr(ctx, "message", "") or ""),
            target_reply=str(getattr(ctx, "reply", "") or ""),
            data_dir=data_dir,
            events_service=events_service,
            turn=turn,
            memory_service=memory_service,
        )
        mark(
            "char_interaction",
            applied=bool(result.get("applied")),
            signals_hit=list(result.get("signals_hit", []) or []),
            dominant=str(result.get("dominant", "")),
            intimacy_delta=int(result.get("intimacy_delta", 0)),
            trust_delta=round(float(result.get("trust_delta", 0)), 3),
            connection_satisfaction=round(float(result.get("connection_satisfaction", 0)), 3),
            conflict=bool(result.get("conflict")),
            score=round(float(result.get("score", 0)), 3),
            stage_changed=bool(result.get("stage_changed")),
            from_stage=result.get("from_stage"),
            to_stage=result.get("to_stage"),
        )
    except Exception as exc:
        logger.exception("[char_interaction] 异常：%s", exc)
        mark("char_interaction", applied=False, error=str(exc)[:200])


# ============================================================
# 默认 registry 构造
# ============================================================

def _default_registry() -> FeatureRegistry:
    return FeatureRegistry(
        stages=[
            FeatureStage("user_lore", _stage_user_lore, depends_on=["user_event"]),
            FeatureStage("preferences", _stage_preferences, depends_on=["user_event"]),
            FeatureStage("plans", _stage_plans, depends_on=["user_event"]),
            FeatureStage("co_presence", _stage_co_presence, depends_on=["user_event"]),
            FeatureStage("item_lifecycle", _stage_item_lifecycle, depends_on=["scene"]),
            FeatureStage("knowledge_network", _stage_knowledge_network_fwd, depends_on=["user_event"]),
            # bwd 独立注册，在 ai_event 之后执行
            FeatureStage(
                "knowledge_network_backward",
                _stage_knowledge_network_bwd,
                depends_on=["ai_event"],
            ),
        ]
    )


# ============================================================
# 主入口：run_chat_pipeline
# ============================================================

def run_chat_pipeline(orch: Any, **kwargs: Any) -> Dict[str, Any]:
    """VirtualBeingOrchestrator.handle_chat 的实际实现。

    保持返回结构、trace 字段名与旧版本完全一致。
    kwargs 就是 handle_chat 的原参数（user_id / char_id / message / ...）。
    """
    # 延迟 import 避免循环
    from .stages import (
        _advance_body_and_contacts,
        _append_ai_event,
        _append_user_event,
        _apply_consistency_gate,
        _apply_secret_guard,
        _build_response,
        _generate_reply,
        _observe_cognition,
        _prepare_entities_and_scene,
        _recall_memory_and_build_context,
        _run_backward_network,
        _run_co_presence_char_reply,
        _run_environment_sense,
        _run_proactive_recent,
        _run_world_tick,
        _write_memory_and_hostility,
    )

    message = str(kwargs.get("message") or "").strip()
    if not message:
        from .orchestrator import OrchestrationError
        raise OrchestrationError("message 不能为空", 400)
    if len(message) > 2000:
        from .orchestrator import OrchestrationError
        raise OrchestrationError("message 过长（最多 2000 字）", 413)

    started = time.perf_counter()
    trace: List[Dict[str, Any]] = []

    def mark(stage: str, **extra: Any) -> None:
        item = {
            "stage": stage,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
        }
        item.update(extra)
        trace.append(item)

    ctx = ChatContext()
    ctx.user_id = str(kwargs.get("user_id") or "demo")
    ctx.char_id = str(kwargs.get("char_id") or "lengxufan")
    ctx.message = message
    ctx.session_id = str(kwargs.get("session_id") or f"{ctx.char_id}:{ctx.user_id}")
    ctx.thread_id = str(kwargs.get("thread_id") or "main")
    ctx.location = kwargs.get("location")
    ctx.reply_engine = kwargs.get("reply_engine")
    # 10C-2 char-char 对话：dialog_type / speaker_char_id 由 handle_char_chat 显式传入。
    ctx.dialog_type = str(kwargs.get("dialog_type") or "user_char")
    ctx.speaker_char_id = str(kwargs.get("speaker_char_id") or "")
    ctx.speaker_type = "char" if ctx.dialog_type == "char_char" else "user"
    # Phase 12C：channel = public（默认，co_presence 公开传播）或 private（私聊，跳过 co_presence）。
    ctx.channel = str(kwargs.get("channel") or "public").strip().lower() or "public"
    if ctx.dialog_type == "char_char" and not kwargs.get("session_id"):
        ctx.session_id = f"{ctx.speaker_char_id}:{ctx.char_id}"
    # 显式触发点：调用方传入 simulate_absence_turns（>0）才模拟缺席期间的主动行为；
    # 不传（默认 0）则不触发，避免每次对话都跑。
    ctx.simulate_absence_turns = int(kwargs.get("simulate_absence_turns") or 0)
    # 显式触发点：调用方可传 environment_override（仅当配置 allow_external_override=true 时生效，否则被 service 忽略）。
    ctx.environment_override = kwargs.get("environment_override")
    # Phase 11A：用户第9人入场代号（可选；缺省时用户仍显示为来访者）
    ctx.user_codename = str(kwargs.get("user_codename") or "").strip()

    # ---- 阶段 1: 实体 & 场景 ----
    # simulate_absence 在 _prepare_entities_and_scene 内部、时间推进之前执行。
    _prepare_entities_and_scene(ctx, orch, mark)

    # ---- environment_sense：scene 解析后、prompt 构建前推进环境感知（语义化 notes 注入 ctx） ----
    _run_environment_sense(ctx, orch, mark)

    # ---- world_tick ----
    _run_world_tick(ctx, orch, mark)

    # ---- body_state + contact_percepts advance ----
    _advance_body_and_contacts(ctx, orch, mark)

    # ---- 写用户事件 ----
    _append_user_event(ctx, orch, mark)

    # ---- proactive_behavior：把缺席期间的主动行为摘要注入 context（语义化） ----
    # 仅在本轮 simulate_absence_turns > 0 时拉取；不写 events.jsonl。
    _run_proactive_recent(ctx, orch, mark)

    # ---- FeatureRegistry 执行：forward stages ----
    # char-char 对话（10C-2）：针对 user 的 feature（user_lore / preferences / plans /
    # pending_concern）全部 no-op——不读不写 user 侧数据。co_presence / drives /
    # item_lifecycle / knowledge_network 保留（knowledge_network 的 forward 传播在
    # _stage_knowledge_network_fwd 内部按 dialog_type 跳过 propagate，但仍取 target 可见边）。
    if ctx.dialog_type == "char_char":
        forward_stages = [
            FeatureStage("co_presence", _stage_co_presence),
            FeatureStage("item_lifecycle", _stage_item_lifecycle),
            FeatureStage("knowledge_network", _stage_knowledge_network_fwd),
            FeatureStage("drives", _stage_drives),
        ]
    else:
        forward_stages = [
            FeatureStage("user_lore", _stage_user_lore),
            FeatureStage("preferences", _stage_preferences),
            FeatureStage("plans", _stage_plans),
            FeatureStage("co_presence", _stage_co_presence),
            FeatureStage("item_lifecycle", _stage_item_lifecycle),
            FeatureStage("knowledge_network", _stage_knowledge_network_fwd),
            FeatureStage("pending_concern", _stage_pending_concern),
            FeatureStage("drives", _stage_drives),
        ]
    forward_registry = FeatureRegistry(forward_stages)
    forward_registry.run(ctx.host, ctx, mark)

    # ---- 阶段 2: 认知更新 ----
    _observe_cognition(ctx, orch, mark)

    # ---- 阶段 3: 召回 + context 构造 ----
    prompt_context = _recall_memory_and_build_context(ctx, orch, mark)

    # ---- 阶段 4: 生成 reply ----
    _generate_reply(ctx, orch, mark, prompt_context)

    # ---- 阶段 5: secret_guard ----
    _apply_secret_guard(ctx, orch, mark)

    # ---- 阶段 6: consistency_gate ----
    _apply_consistency_gate(ctx, orch, mark)

    # ---- 阶段 7: 写 AI 事件 ----
    _append_ai_event(ctx, orch, mark)

    # ---- knowledge_network backward ----
    _run_backward_network(ctx, mark)

    # ---- co_presence：当前 char 已定稿 reply 作为公开行为，传播给同场景其他在场 char ----
    # 必须在 ai_event 之后；与前向 user 消息传播分开，trace 复用 "co_presence"（phase=char_reply）。
    # Phase 12C：仅 channel=public 时执行；private channel（私聊）跳过 co_presence 公开传播。
    if getattr(ctx, "channel", "public") == "public":
        _run_co_presence_char_reply(ctx, orch, mark)
    else:
        mark("co_presence", phase="char_reply", skipped=True, channel=getattr(ctx, "channel", "private"))

    # ---- char_interaction：char-char 对话的关系演化 + drives 满足（Phase 10D）----
    # 仅 char-char 执行；user-char 不受影响。在 ai_event + co_presence char_reply 之后，
    # 与 char_reply 同级（不进 forward_registry），trace 新增 "char_interaction"。
    if ctx.dialog_type == "char_char":
        _apply_char_interaction(ctx, orch, mark)

    # ---- 阶段 8: hostility + memory 写回 ----
    _write_memory_and_hostility(ctx, orch, mark)

    # ---- reflection：每 N 轮触发一次高层反思 ----
    try:
        from features.reflection.service import (
            maybe_reflect as _ref_maybe,
            render_reflection_notes as _ref_notes,
        )
        # current_turn 估算：scene.tick 或简单累加
        scene_tick = int(getattr(ctx.scene_state, "tick", 0) or 0)
        if scene_tick == 0:
            scene_tick = len(getattr(orch, "_events", None).list_events(limit=0)) if orch._events else 1
        result = _ref_maybe(
            entity_id=ctx.char_entity_id,
            recent_events=orch._events.list_events(limit=10) if orch._events else [],
            recent_memories=[],
            current_turn=scene_tick,
            data_dir=orch._data_dir or None,
            events_service=getattr(orch, "_events", None),
            memory_service=getattr(orch, "_memory", None),
        )
        ctx.reflection_notes = _ref_notes(ctx.char_entity_id, data_dir=orch._data_dir or None)
        mark(
            "reflection",
            triggered=result.get("triggered", False),
            created=result.get("created", 0),
            faded=result.get("faded", 0),
        )
    except Exception:
        ctx.reflection_notes = []
        mark("reflection", triggered=False, created=0, faded=0)

    # ---- meta_cognition：每轮末尾合成一条 trace + drift 检查 + goal_stack 刷新 ----
    try:
        from features.meta_cognition.service import (
            build_post_trace as _mc_build,
            check_drift as _mc_drift,
            refresh_goal_stack as _mc_goal,
            render_meta_trace_notes as _mc_trace_notes,
            render_identity_note as _mc_id,
            render_goal_notes as _mc_goal_notes,
            load_meta_config as _mc_cfg,
        )
        mc_cfg = _mc_cfg()
        if mc_cfg.get("enabled", True):
            scene_tick = int(getattr(ctx.scene_state, "tick", 0) or 0)
            # 收集 plans（如果 plans stage 已跑）
            plans_list: list = []
            try:
                for p in (ctx.plans or []):
                    if isinstance(p, dict):
                        plans_list.append(p)
            except Exception:
                pass

            # 1) build_post_trace
            # 补充 drives 情绪标签（若可用）
            _drives_labels = []
            try:
                from features.drives.service import get_emotion_labels_from_drives as _d_labels
                _drives_labels = _d_labels(
                    entity_id=str(ctx.char_entity_id or ""),
                    data_dir=host.data_dir or None,
                )
            except Exception:
                pass

            _mc_build(
                entity_id=ctx.char_entity_id,
                ctx={
                    "behavior_intent_notes": ctx.behavior_intent_notes,
                    "reply": ctx.reply,
                    "hostility": (getattr(ctx.scene_state, "public_attributes", {}) or {}).get("hostility") if hasattr(ctx.scene_state, "public_attributes") else None,
                    "drives_emotion_labels": _drives_labels,
                },
                scene_location=getattr(ctx.scene_state, "location", "") or "",
                current_turn=scene_tick,
                cfg=mc_cfg,
            )

            # 2) check_drift（reply 和 identity 对比）
            drift_res = _mc_drift(
                reply_text=str(ctx.reply or ""),
                entity_id=ctx.char_entity_id,
                cfg=mc_cfg,
                events_service=getattr(orch, "_events", None),
                source_event_id=ctx.ai_event.event_id if getattr(ctx, "ai_event", None) else "",
            )

            # 3) goal_stack
            _mc_goal(
                entity_id=ctx.char_entity_id,
                plans=plans_list,
                max_goals=int(mc_cfg.get("goal_stack_max") or 5),
                cfg=mc_cfg,
                events_service=getattr(orch, "_events", None),
            )

            # 4) 渲染给 context
            ctx.meta_trace_notes = _mc_trace_notes(entity_id=ctx.char_entity_id, cfg=mc_cfg)
            ctx.narrative_identity = _mc_id(entity_id=ctx.char_entity_id, cfg=mc_cfg)
            ctx.goal_stack_notes = _mc_goal_notes(entity_id=ctx.char_entity_id, cfg=mc_cfg)

            mark(
                "meta_cognition",
                trace_created=True,
                drift_flag=bool(drift_res.get("drift_flag", False)),
                goals_active=len(ctx.goal_stack_notes),
                drift_event_appended=bool(drift_res.get("event_appended", False)),
            )
        else:
            mark("meta_cognition", trace_created=False, drift_flag=False, goals_active=0)
    except Exception:
        ctx.meta_trace_notes = []
        ctx.narrative_identity = ""
        ctx.goal_stack_notes = []
        mark("meta_cognition", trace_created=False, drift_flag=False, goals_active=0)

    # ---- 组装返回 ----
    return _build_response(ctx, orch, trace, started)
