"""chat pipeline 阶段函数 —— 每个阶段接收 (ctx, orch/host, mark)，直接 mark() 自身 trace 条目。

trace stage 名称、顺序、字段必须与原 run_chat_pipeline 完全一致。
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List

from entities import EntityNotFound, EntityService  # noqa: F401
from events.models import InitiatorKind
from events.mainline_rules import detect_task_start, is_mainline_complete, should_expire
from events.scene_rules import (
    detect_location_intent,
    info_channels_for,
    scene_environment,
    scene_forbidden_items,
    scene_visible_items,
)
from features.character_life.service import get_character_life
from features.dialogue_context import build_recent_dialogue_block
from features.body_state.service import advance_body_state as _advance_body
from features.body_state.service import get_body_notes as _body_notes
from features.contact_percepts.service import advance_contacts as _advance_contacts
from features.contact_percepts.service import get_contact_notes as _contact_notes
from features.relationship_stages.service import get_stage_semantic as _relationship_stage_semantic
from features.behavior_intent.service import process_user_message as _behavior_intent_process
from features.subjective_interpretation.service import (
    interpret as _si_interpret,
    render_subjective_notes as _si_notes,
)
from features.reflection.service import maybe_reflect as _reflection_maybe
from features.reflection.service import render_reflection_notes as _reflection_notes
from features.memory_cognition.config_loader import load_config as _load_mc_config
from features.memory_cognition.consistency_gate import ConsistencyGate
from features.memory_cognition.write_policy import compute_memory_signal
from features.plans.service import check_expired_plans
from features.preferences.service import get_preferences_notes
from features.seed_entities.loader import load_seed_entities
from features.user_lore.service import get_user_lore_notes
from features.world_tick.tick import maybe_emit_world_tick
from memory.knowledge_api import query_knowledge
from services.secret_guard import (
    RedactionResult,
    extract_reported_real_names,
    redact_secrets,
)

from .hostility import DEFAULT_HOSTILITY, _clamp_hostility, hostility_delta, hostility_view


def _run_proactive_absence(ctx: Any, orch: Any) -> None:
    """在时间推进前模拟角色缺席期间的主动行为（仅 simulate_absence_turns > 0 时）。

    写独立的 proactive_actions.jsonl（按 orch 数据目录），不写 events.jsonl。
    结果暂存 ctx.extras（proactive_created / proactive_base_turn），trace 由 _run_proactive_recent 统一打出。
    """
    turns = int(getattr(ctx, "simulate_absence_turns", 0) or 0)
    if turns <= 0:
        ctx.extras["proactive_created"] = 0
        ctx.extras["proactive_base_turn"] = 0
        return
    try:
        from features.proactive_behavior.service import simulate_absence

        snap: Dict[str, Any] = {}
        try:
            snap = orch._events.scene_snapshot() or {}
        except Exception:
            snap = {}
        base_turn = int(snap.get("tick") or 0)
        char_name = str((ctx.character_view or {}).get("name") or "")
        location = str(ctx.location or "").strip() or str(snap.get("location") or "")
        data_dir = getattr(orch, "_data_dir", None)
        res = simulate_absence(
            entity_id=str(ctx.char_entity_id or ""),
            turns=turns,
            data_dir=data_dir,
            base_turn=base_turn,
            char_name=char_name,
            location=location,
        )
        ctx.extras["proactive_created"] = int(res.get("actions_created", 0) or 0)
        ctx.extras["proactive_base_turn"] = base_turn
    except Exception:
        ctx.extras["proactive_created"] = 0
        ctx.extras["proactive_base_turn"] = 0


def _run_proactive_recent(ctx: Any, orch: Any, mark: Any) -> None:
    """user_event 之后、context 组装之前：拉取本轮缺席期间的主动行为摘要并注入 ctx。

    仅在本轮 simulate_absence_turns > 0 时拉取（避免每次对话都渲染）；语义化，无 action_id / 原始数字。
    """
    turns = int(getattr(ctx, "simulate_absence_turns", 0) or 0)
    notes: List[Dict[str, Any]] = []
    if turns > 0:
        try:
            from features.proactive_behavior.service import get_recent_proactive_actions

            data_dir = getattr(orch, "_data_dir", None)
            notes = get_recent_proactive_actions(
                entity_id=str(ctx.char_entity_id or ""),
                since_turn=int(ctx.extras.get("proactive_base_turn", 0) or 0),
                data_dir=data_dir,
                limit=5,
            )
        except Exception:
            notes = []
    ctx.proactive_actions_notes = notes
    mark(
        "proactive_behavior",
        simulated_turns=turns,
        actions_created=int(ctx.extras.get("proactive_created", 0) or 0),
        recent_actions_seen=len(notes),
    )


def _run_environment_sense(ctx: Any, orch: Any, mark: Any) -> None:
    """scene 解析后、prompt 构建前：推进环境感知并把语义化 notes 注入 ctx。

    trace: environment_sense（只给标签，不暴露精确数字）。
    environment_override 仅当配置 allow_external_override=true 时生效（由 service 门控，不访问网络）。
    """
    from features.environment_sense.service import (
        advance_environment,
        get_environment,
        render_environment_notes,
    )

    scene_state = ctx.scene_state or {}
    turn = int(scene_state.get("tick") or 0)
    data_dir = getattr(orch, "_data_dir", None)
    override = getattr(ctx, "environment_override", None)
    changed = False
    env: Dict[str, Any] = {}
    try:
        env, changed = advance_environment(
            scene_state=scene_state,
            turn=turn,
            data_dir=data_dir,
            override=override,
            events_service=getattr(orch, "_events", None),
            thread_id=str(getattr(ctx, "effective_thread", "main") or "main"),
        )
    except Exception:
        env = get_environment(scene_state, data_dir=data_dir, turn=turn)
        changed = False
    try:
        ctx.environment_notes = render_environment_notes(env)
    except Exception:
        ctx.environment_notes = ""
    mark(
        "environment_sense",
        weather=str(env.get("weather") or ""),
        temperature_band=str(env.get("temperature_band") or ""),
        changed=bool(changed),
        source=str(env.get("source") or "config"),
    )


def _prepare_entities_and_scene(ctx: Any, orch: Any, mark: Any) -> None:
    """阶段 1: 实体 & 场景 —— trace: entities, scene, world_tick"""
    from .chat_pipeline import _Host

    host = _Host(orch)
    # 将 host 挂到 ctx 上供后续阶段使用
    ctx.host = host

    # ---- entities ----
    ctx.char_entity_id = orch._resolve_char_entity_id(ctx.char_id)
    try:
        ctx.character_view = orch._entities.public_view(ctx.char_entity_id)
    except EntityNotFound as exc:
        raise orch._unknown_character_error(ctx.char_id) from exc

    is_char_char = str(getattr(ctx, "dialog_type", "user_char") or "user_char") == "char_char"
    if is_char_char:
        # char-char 对话（10C-2）：target = ctx.char_id；speaker = ctx.speaker_char_id。
        # 不创建 / 不依赖用户实体；把 speaker 角色复用到 user_entity_id / user_view 槽位，
        # 以驱动关系 pair（char-char）、认知、co_presence 等现有逻辑，但语义上不是用户。
        speaker_raw = str(ctx.speaker_char_id or "").strip()
        if not speaker_raw:
            from .orchestrator import OrchestrationError
            raise OrchestrationError("speaker_char_id 不能为空", 400)
        ctx.speaker_char_entity_id = orch._resolve_char_entity_id(speaker_raw)
        if not orch._entities.has_entity(ctx.speaker_char_entity_id):
            raise orch._unknown_character_error(speaker_raw)
        ctx.speaker_char_view = orch._entities.public_view(ctx.speaker_char_entity_id)
        ctx.user_entity_id = ctx.speaker_char_entity_id
        ctx.user_view = ctx.speaker_char_view
        ctx.speaker_type = "char"
        mark(
            "entities",
            character=ctx.character_view["name"],
            speaker=ctx.speaker_char_view["name"],
            dialog_type="char_char",
        )
    else:
        ctx.user_entity_id = orch._ensure_user_entity(ctx.user_id)
        ctx.user_view = orch._entities.public_view(ctx.user_entity_id)
        ctx.speaker_type = "user"
        mark("entities", character=ctx.character_view["name"], user=ctx.user_view["name"])

    # ---- proactive_absence：在时间推进之前模拟用户缺席期间的主动行为 ----
    # 写独立的 proactive_actions.jsonl，不写 events.jsonl；不触发时不做任何事。
    _run_proactive_absence(ctx, orch)

    # ---- scene ----
    scene = orch._events.advance_time(minutes=1)
    previous_location = scene.location
    ctx.resolved_location = (
        str(ctx.location or "").strip()
        or detect_location_intent(ctx.message)
        or previous_location
    )

    requested_thread = str(ctx.thread_id or "main")
    task_goal = detect_task_start(ctx.message)
    if task_goal:
        ctx.effective_thread = f"thread_{uuid.uuid4().hex[:12]}"
        scene = orch._events.update_mainline(
            thread_id=ctx.effective_thread,
            goal=task_goal,
            status="active",
            turns=0,
        )
    elif scene.mainline_status == "active":
        ctx.effective_thread = (
            requested_thread if requested_thread != "main" else scene.mainline_thread
        )
        completed = is_mainline_complete(ctx.message) or should_expire(scene.mainline_turns + 1)
        scene = orch._events.update_mainline(
            turns=scene.mainline_turns + 1,
            status="completed" if completed else "active",
            thread_id="main" if completed else scene.mainline_thread,
            goal=scene.mainline_goal,
        )
    else:
        ctx.effective_thread = requested_thread

    scene = orch._events.move_scene(
        ctx.resolved_location,
        present_entities=[ctx.character_view, ctx.user_view],
        info_channels=info_channels_for(ctx.resolved_location),
    )
    ctx.scene_state = scene.to_dict()
    mark(
        "scene",
        scene=ctx.scene_state,
        moved=ctx.resolved_location != previous_location,
        mainline_thread=ctx.effective_thread,
        mainline_status=scene.mainline_status,
        mainline_goal=scene.mainline_goal,
    )
    ctx.scene = scene

    # social_identity：scene 解析后推断群体上下文（供 behavior 边界 + prompt 注入）
    from .chat_pipeline import _stage_social_identity
    si = _stage_social_identity(ctx.host, ctx)
    mark(
        "social_identity",
        context=si.get("context"),
        role=si.get("role"),
        changed=bool(si.get("changed")),
    )


def _run_world_tick(ctx: Any, orch: Any, mark: Any) -> None:
    """world_tick 阶段 —— trace: world_tick"""
    ctx.char_life = get_character_life(ctx.char_id)
    tick_results = maybe_emit_world_tick(
        events_service=orch._events,
        scene_state=ctx.scene.to_dict(),
        char_id=ctx.char_id,
        thread_id=ctx.effective_thread,
        char_life=ctx.char_life,
    )
    if tick_results:
        mark(
            "world_tick",
            emitted=True,
            categories=[str(t.get("category")) for t in tick_results],
            summary=tick_results[0].get("summary", ""),
            source=tick_results[0].get("source", "fallback"),
        )
    else:
        mark("world_tick", emitted=False, categories=[], summary="", source="none")


def _advance_body_and_contacts(ctx: Any, orch: Any, mark: Any) -> None:
    """body_state advance + contact_percepts advance + 渲染 notes。trace: body_state, contact_percepts。"""
    data_dir = orch._data_dir or None
    minutes = 1.0

    # 1) body_state：时间推进后缓慢恢复/恶化
    char_id = str(ctx.char_entity_id or "")
    user_id = str(ctx.user_entity_id or "")

    weather_hint = ""
    weather = str(ctx.scene_state.get("weather") or "")
    if weather:
        weather_hint = weather

    char_body = {}
    user_body = {}
    char_body_notes: List[str] = []
    user_body_notes: List[str] = []

    try:
        if char_id:
            char_body = _advance_body(
                entity_id=char_id,
                minutes_elapsed=minutes,
                weather_hint=weather_hint,
                data_dir=data_dir,
            )
            char_body_notes = _body_notes(
                entity_id=char_id,
                weather_hint=weather_hint,
                data_dir=data_dir,
            )
    except Exception as exc:
        char_body_notes = [f"(body_state advance 异常: {exc})"]

    try:
        if user_id:
            user_body = _advance_body(
                entity_id=user_id,
                minutes_elapsed=minutes,
                weather_hint=weather_hint,
                data_dir=data_dir,
            )
            user_body_notes = _body_notes(
                entity_id=user_id,
                weather_hint=weather_hint,
                data_dir=data_dir,
            )
    except Exception:
        pass

    # 角色侧的 body_notes 注入 ctx（角色能感知自己的身体）
    ctx.body_notes = char_body_notes
    mark(
        "body_state",
        char_notes=len(char_body_notes),
        user_notes=len(user_body_notes),
        char_hr=int(char_body.get("heart_rate", 0)) if char_body else 0,
        char_fatigue=int(char_body.get("fatigue", 0)) if char_body else 0,
    )

    # 2) contact_percepts：时间推进后更新 duration
    try:
        ended_list = _advance_contacts(minutes_elapsed=minutes, data_dir=data_dir)
        ctx.contact_ended_count = len(ended_list)
    except Exception:
        ctx.contact_ended_count = 0
        ended_list = []

    # 角色侧的 contact_notes（只给接触双方）
    char_contact_notes: List[str] = []
    user_contact_notes: List[str] = []
    try:
        if char_id:
            char_contact_notes = _contact_notes(entity_id=char_id, data_dir=data_dir)
        if user_id:
            user_contact_notes = _contact_notes(entity_id=user_id, data_dir=data_dir)
    except Exception:
        pass

    ctx.contact_notes = char_contact_notes
    mark(
        "contact_percepts",
        char_notes=len(char_contact_notes),
        user_notes=len(user_contact_notes),
        contact_ended=len(ended_list),
    )

    # 3) relationship_stages：读取当前 pair 阶段（首次交互时自动落盘）
    try:
        char_profession = ""
        if isinstance(ctx.char_life, dict):
            char_profession = str(ctx.char_life.get("profession") or "").strip()
        semantic = _relationship_stage_semantic(
            char_id, user_id,
            data_dir=data_dir,
        )
        ctx.relationship_stage = semantic
        mark(
            "relationship_stage",
            semantic_stage=semantic.get("stage"),
            label=semantic.get("label"),
            persisted=semantic.get("persisted", False),
        )
    except Exception:
        ctx.relationship_stage = {}
        mark("relationship_stage", semantic_stage="stranger", label="陌生人", persisted=False)

    # 4) behavior_intent：从 user message 提取行为意图 → 推进关系 / 创建接触 / 生成拒绝 notes
    try:
        result = _behavior_intent_process(
            char_entity_id=char_id,
            user_entity_id=user_id,
            message=ctx.message,
            char_profession=char_profession,
            relationship_data_dir=data_dir,
            contact_data_dir=data_dir,
            events_service=getattr(orch, "_events", None),
            memory_service=getattr(orch, "_memory", None),
            social_context_key=getattr(ctx, "social_context_key", "") or "",
        )
        ctx.behavior_intent_notes = list(result.get("notes") or [])
        mark(
            "behavior_intent",
            intents=len(result.get("intents") or []),
            allowed=result.get("allowed", 0),
            refused=result.get("refused", 0),
            contacts_created=result.get("contacts_created", 0),
            action_keys=list(result.get("action_keys") or []),
        )
    except Exception:
        ctx.behavior_intent_notes = []
        mark("behavior_intent", intents=0, allowed=0, refused=0)


def _append_user_event(ctx: Any, orch: Any, mark: Any) -> None:
    """写"说话者"事件 —— trace: user_event。

    user_char：用户发言，走 append_user_message（initiator_kind=user, action_type=say）。
    char_char：说话者是另一个角色，initiator_kind 复用 ai（不新增枚举、不改 events.jsonl
              字段/哈希链），在 payload 标注 speaker_role=char / dialog_type=char_char 以区分。
    """
    is_char_char = str(getattr(ctx, "dialog_type", "user_char") or "user_char") == "char_char"
    if is_char_char:
        ctx.user_event = orch._events.append_event(
            initiator=ctx.speaker_char_view.get("name") or ctx.user_view["name"],
            initiator_kind=InitiatorKind.AI,
            action=ctx.message,
            action_type="say",
            thread_id=ctx.effective_thread,
            payload={
                "session_id": ctx.session_id,
                "speaker_role": "char",
                "dialog_type": "char_char",
                "speaker_char_entity_id": ctx.speaker_char_entity_id,
                "target_char_entity_id": ctx.char_entity_id,
            },
        )
    else:
        ctx.user_event = orch._events.append_user_message(
            initiator=ctx.user_view["name"],
            action=ctx.message,
            thread_id=ctx.effective_thread,
            payload={
                "session_id": ctx.session_id,
                "user_entity_id": ctx.user_entity_id,
                "char_entity_id": ctx.char_entity_id,
            },
        )
    mark("user_event", event_id=ctx.user_event.event_id, event_time=ctx.user_event.event_time)


def _observe_cognition(ctx: Any, orch: Any, mark: Any) -> None:
    """认知更新 —— trace: cognition"""
    host = ctx.host
    ctx.char_life_name = str(ctx.character_view.get("name") or "")
    ctx.cognition_snapshot = orch._cognition.observe(
        subject_id=ctx.user_entity_id,
        utterance=ctx.message,
        observable_facts=orch._observable_facts(ctx.user_view),
        anchor={
            "event_id": ctx.user_event.event_id,
            "quote": ctx.message,
            "speaker": ctx.user_view["name"],
            "origin": "user_message",
        },
    )
    mark(
        "cognition",
        active_beliefs=len(ctx.cognition_snapshot["active_beliefs"]),
        misconceptions=len(ctx.cognition_snapshot["misconceptions"]),
    )

    # subjective_interpretation：同一 subject 不同 profile 不同解读
    data_dir = orch._data_dir or None
    source_event_id = str(getattr(ctx, "user_event", None) and ctx.user_event.event_id or "")
    try:
        profile_key = str(ctx.char_id or "")  # 例如 lengxufan → 查 profiles.lengxufan
        _si_interpret(
            entity_id=ctx.char_entity_id,
            subject_text=ctx.message,
            source_event_id=source_event_id,
            profile_key=profile_key,
            data_dir=data_dir,
        )
        ctx.subjective_notes = _si_notes(ctx.char_entity_id, data_dir=data_dir)
        mark(
            "subjective_interpretation",
            notes_count=len(ctx.subjective_notes),
            profile=profile_key,
        )
    except Exception:
        ctx.subjective_notes = []
        mark("subjective_interpretation", notes_count=0)


def _recall_memory_and_build_context(ctx: Any, orch: Any, mark: Any) -> Dict[str, Any]:
    """召回 + context 构造 —— trace: memory_recall。返回构造好的 prompt_context dict。"""
    scene = ctx.scene
    char_public_attrs = dict(ctx.character_view.get("public_attributes") or {})
    try:
        hostility_int = int(char_public_attrs.get("hostility", DEFAULT_HOSTILITY))
    except (TypeError, ValueError):
        hostility_int = DEFAULT_HOSTILITY
    ctx.character_state = {
        "hostility": hostility_int,
        "speech_style": str(char_public_attrs.get("speech_style") or "").strip(),
        "char_name": ctx.character_view.get("name"),
    }

    ctx.memories = orch._memory.recall(ctx.message, limit=5)
    mark("memory_recall", recalled=len(ctx.memories))

    ctx.knowledge = query_knowledge(ctx.message)
    ctx.recent_dialogue_block = build_recent_dialogue_block(
        orch._events,
        thread_id=ctx.effective_thread,
        session_id=ctx.session_id,
        current_char_name=ctx.character_view["name"],
    )

    is_char_char = str(getattr(ctx, "dialog_type", "user_char") or "user_char") == "char_char"
    if is_char_char:
        # char-char 对话：针对 user 的 feature 全部 no-op——不读不写 user_lore / preferences。
        ctx.user_lore_notes = []
        ctx.preferences_notes = []
    else:
        ctx.user_lore_notes = get_user_lore_notes(
            user_id=str(ctx.user_id or ""),
            char_name=ctx.char_life_name,
            data_dir=orch._data_dir or None,
            current_seq=int(scene.tick or 0),
        )
        ctx.preferences_notes = get_preferences_notes(
            user_id=str(ctx.user_id or ""),
            entity_id=str(ctx.char_entity_id or "character"),
            data_dir=orch._data_dir or None,
        )
    ctx.plans_notes = None  # plans_notes 在 plans stage 中附加（char-char 时该 stage 被跳过）

    ctx.expression_profile = {}
    if isinstance(ctx.char_life, dict):
        expr = ctx.char_life.get("expression_profile")
        if isinstance(expr, dict):
            ctx.expression_profile = expr

    ctx.scene_props = {
        "visible_items": scene_visible_items(ctx.resolved_location),
        "forbidden_items": scene_forbidden_items(ctx.resolved_location),
        "environment": scene_environment(ctx.resolved_location),
    }

    # pending_concern notes：observer-only，只给 char 自己看（char 观察到 user 的关切）。
    # char-char 对话中 no-op（这是针对 user 的 feature）。
    if is_char_char:
        ctx.pending_concern_notes = []
    else:
        from features.pending_concern.service import render_concern_notes as _pc_notes
        try:
            ctx.pending_concern_notes = _pc_notes(
                observer_entity_id=str(ctx.char_entity_id or ""),
                turn=int(scene.tick or 0),
                data_dir=orch._data_dir or None,
            )
        except Exception:
            ctx.pending_concern_notes = []

    # Phase 11A：用户第9人入场语义（仅 user_char 且调用方传了 user_codename 时注入，不读 secrets）
    ninth_person_note = ""
    if str(getattr(ctx, "user_codename", "") or "").strip() and ctx.dialog_type != "char_char":
        ninth_person_note = (
            f"用户是第9人，代号={ctx.user_codename}，真名未知，是团队空缺名额的新队友。"
        )

    prompt_context: Dict[str, Any] = {
        "ninth_person_note": ninth_person_note,
        "character": ctx.character_view,
        "user": ctx.user_view,
        "speaker_type": ctx.speaker_type,
        "dialog_type": ctx.dialog_type,
        "speaker_char": ctx.speaker_char_view,
        "message": ctx.message,
        "beliefs": ctx.cognition_snapshot["active_beliefs"],
        "misconceptions": ctx.cognition_snapshot["misconceptions"],
        "memories": ctx.memories,
        "scene": ctx.scene_state,
        "knowledge_fact": (ctx.knowledge or {}).get("fact"),
        "recent_dialogue": ctx.recent_dialogue_block,
        "character_state": ctx.character_state,
        "expression_profile": ctx.expression_profile,
        "scene_props": ctx.scene_props,
        "user_lore_notes": ctx.user_lore_notes,
        "preferences_notes": ctx.preferences_notes,
        "network_notes": getattr(ctx, "char_network_edges", None),
        "body_notes": ctx.body_notes,
        "contact_notes": ctx.contact_notes,
        "relationship_stage": ctx.relationship_stage,
        "behavior_intent_notes": getattr(ctx, "behavior_intent_notes", []),
        "subjective_notes": getattr(ctx, "subjective_notes", []),
        "reflection_notes": getattr(ctx, "reflection_notes", []),
        "meta_trace_notes": getattr(ctx, "meta_trace_notes", []),
        "narrative_identity": getattr(ctx, "narrative_identity", ""),
        "goal_stack_notes": getattr(ctx, "goal_stack_notes", []),
        "pending_concern_notes": getattr(ctx, "pending_concern_notes", []),
        "drives_notes": getattr(ctx, "drives_notes_char", []),
        "drive_pressure": getattr(ctx, "drive_pressure_char", None),
        "social_identity_notes": getattr(ctx, "social_identity_notes", []),
        "proactive_actions_notes": getattr(ctx, "proactive_actions_notes", []),
        "environment_notes": getattr(ctx, "environment_notes", ""),
        "user_event": {
            "event_id": ctx.user_event.event_id,
            "event_time": ctx.user_event.event_time,
            "record_time": ctx.user_event.record_time,
        },
    }
    return prompt_context


def _generate_reply(ctx: Any, orch: Any, mark: Any, prompt_context: Dict[str, Any]) -> None:
    """生成 reply —— trace: reply (或 reply_error)"""
    from .reply_fallback import default_reply_engine

    ctx.engine = ctx.reply_engine or orch._reply_engine
    try:
        ctx.reply = str(ctx.engine(prompt_context) or "").strip()
    except Exception as exc:
        ctx.reply = ""
        ctx.reply_error = str(exc)[:160]
        mark("reply_error", error=ctx.reply_error)
    if not ctx.reply:
        ctx.reply = default_reply_engine(prompt_context)
    ctx.reply = ctx.reply[:2000]
    mark("reply", engine=getattr(ctx.engine, "__name__", type(ctx.engine).__name__))


def _apply_secret_guard(ctx: Any, orch: Any, mark: Any) -> None:
    """secret_guard —— trace: secret_guard"""
    secret_map = orch._redaction_secrets(ctx.char_entity_id, ctx.user_entity_id)
    for index, value in enumerate(extract_reported_real_names(ctx.message)):
        secret_map[f"user_message:real_name[{index}]"] = value
    if secret_map:
        redaction = redact_secrets(ctx.reply, secret_map)
        ctx.reply = redaction.text
        ctx.secret_blocked = redaction.blocked
        ctx.secret_hits = redaction.hits
    else:
        ctx.secret_blocked = False
        ctx.secret_hits = 0
    mark("secret_guard", blocked=ctx.secret_blocked, hits=ctx.secret_hits)


def _apply_consistency_gate(ctx: Any, orch: Any, mark: Any) -> None:
    """consistency_gate —— trace: consistency_gate"""
    host = ctx.host
    mc_config = _load_mc_config()
    gate = host.consistency_gate(mc_config)
    gate_result = gate.check(
        ctx.reply,
        ctx.cognition_snapshot["active_beliefs"],
        ctx.memories,
        character_view=ctx.character_view,
    )
    if not gate_result.passed:
        ctx.reply = gate_result.conservative_reply
    ctx.reply = str(ctx.reply) if ctx.reply is not None else "……"
    ctx._mc_config = mc_config  # 供后续 memory_write 复用
    mark("consistency_gate", **gate_result.trace_entry)


def _append_ai_event(ctx: Any, orch: Any, mark: Any) -> None:
    """写 AI 事件 —— trace: ai_event。

    char_char：target 角色的回复同样由 LLM 生成（initiator_kind 仍为 ai）；payload 加
              dialog_type=char_char 标注，causal_parent 串联到说话者角色的发言事件。
    """
    payload: Dict[str, Any] = {
        "session_id": ctx.session_id,
        "user_event_id": ctx.user_event.event_id,
        "belief_ids": [item["belief_id"] for item in ctx.cognition_snapshot["active_beliefs"]],
        "memory_ids": [item["memory_id"] for item in ctx.memories],
    }
    is_char_char = str(getattr(ctx, "dialog_type", "user_char") or "user_char") == "char_char"
    if is_char_char:
        payload["dialog_type"] = "char_char"
        payload["speaker_char_entity_id"] = ctx.speaker_char_entity_id
        payload["target_char_entity_id"] = ctx.char_entity_id
    ctx.ai_event = orch._events.append_ai_reply(
        initiator=ctx.character_view["name"],
        action=ctx.reply,
        thread_id=ctx.effective_thread,
        causal_parent=ctx.user_event.event_id,
        payload=payload,
    )
    mark("ai_event", event_id=ctx.ai_event.event_id, sealed=ctx.ai_event.sealed)


def _run_backward_network(ctx: Any, mark: Any) -> None:
    """knowledge_network backward —— trace: knowledge_network_backward"""
    from .chat_pipeline import _stage_knowledge_network_bwd, _Host
    # 复用原 stage 函数；host 已挂 ctx.host
    bwd_summary = _stage_knowledge_network_bwd(ctx.host, ctx)
    mark("knowledge_network_backward", **bwd_summary)


def _known_character_names(host: Any) -> List[str]:
    """从实体服务取全部已知角色名，供 co_presence 抽人名时匹配（最长优先）。"""
    try:
        views = host.entities.public_views() or []
    except Exception:
        return []
    names: List[str] = []
    for v in views:
        eid = str((v or {}).get("entity_id") or "")
        if not eid.startswith("character:"):
            continue
        nm = str((v or {}).get("name") or "").strip()
        if nm and nm not in names:
            names.append(nm)
    return names


def _run_co_presence_char_reply(ctx: Any, orch: Any, mark: Any) -> None:
    """把当前 char 已定稿的 reply 作为公开行为，传播给同场景其他在场 char。

    必须在 ai_event 之后（reply 定稿、ctx.ai_event 已生成）调用；与 user 消息的
    前向 co_presence 传播分开，trace 复用 "co_presence" stage 名，标记 phase="char_reply"。
    只对同场景传播；不同地点不传播；重复按 source_event_id(ai_event) dedup。

    trace 字段语义：
    - char_speaker_hits：本次为在场第三方新建的 char-char heard_of 边总数（= edges_created）。
    - char_listener_hits：在场第三方数量（= co_present_found，即"听者"个数）。
    """
    from features.co_presence.propagate import discover_and_propagate

    reply = str(getattr(ctx, "reply", "") or "").strip()
    ai_event = getattr(ctx, "ai_event", None)
    if not reply or ai_event is None:
        mark("co_presence", phase="char_reply", char_speaker_hits=0, char_listener_hits=0,
             found=0, edges_created=0)
        return

    scene_state = getattr(ctx, "scene_state", None) or {}
    location = str(scene_state.get("location") or "")
    present = scene_state.get("present_entities")
    host = getattr(ctx, "host", None)
    events_service = getattr(host, "events", None) if host is not None else getattr(orch, "_events", None)
    data_dir = getattr(host, "data_dir", None) if host is not None else getattr(orch, "_data_dir", None)

    char_name = str((getattr(ctx, "character_view", {}) or {}).get("name") or "")
    known_names = _known_character_names(host) if host is not None else []

    try:
        result = discover_and_propagate(
            scene_location=location,
            speaker_entity_id=str(ctx.char_entity_id or ""),
            current_char_entity_id=str(ctx.char_entity_id or ""),
            user_entity_id=str(ctx.user_entity_id or ""),
            user_message=reply,
            user_event_id=str(getattr(ai_event, "event_id", "") or ""),
            events_service=events_service,
            data_dir=data_dir,
            current_seq=int(scene_state.get("tick") or 0),
            present_entities=present,
            known_names=known_names,
            speaker_name=char_name,
            char_name=char_name,
        )
    except Exception:
        result = {"co_present_found": [], "edges_created": []}

    found = len(result.get("co_present_found", []))
    created = len(result.get("edges_created", []))
    mark(
        "co_presence",
        phase="char_reply",
        char_speaker_hits=created,   # 新建的 heard_of 边总数
        char_listener_hits=found,     # 在场第三方数（听者个数）
        found=found,
        edges_created=created,
        edges_skipped_dedup=len(result.get("edges_skipped_dedup", [])),
    )


def _write_memory_and_hostility(ctx: Any, orch: Any, mark: Any) -> None:
    """hostility + memory 写回 —— trace: memory_write, hostility"""
    scene_after_early = ctx.scene.to_dict()
    mc_config = getattr(ctx, "_mc_config", _load_mc_config())

    ctx.hostility_delta_val, ctx.hostility_signals = hostility_delta(ctx.message, scene_after_early)
    ctx.user_signal = compute_memory_signal(
        message=ctx.message,
        reply=ctx.reply,
        active_beliefs=ctx.cognition_snapshot["active_beliefs"],
        mainline_status=ctx.scene.mainline_status,
        location=ctx.scene.location,
        hostility_delta=ctx.hostility_delta_val,
        hostility_signals=ctx.hostility_signals,
        config=mc_config,
    )
    ai_delta, ai_signals = hostility_delta(ctx.reply, scene_after_early)
    ctx.ai_signal = compute_memory_signal(
        message=ctx.reply,
        reply=ctx.reply,
        active_beliefs=ctx.cognition_snapshot["active_beliefs"],
        mainline_status=ctx.scene.mainline_status,
        location=ctx.scene.location,
        hostility_delta=ai_delta,
        hostility_signals=ai_signals,
        config=mc_config,
    )

    user_importance = 0.7 if orch._has_identity_claim(ctx.cognition_snapshot) else 0.55
    orch._memory.remember(
        content=ctx.message,
        anchor={
            "event_id": ctx.user_event.event_id,
            "quote": ctx.message,
            "speaker": ctx.user_view["name"],
            "origin": "user_message",
        },
        importance=user_importance,
        kind="episodic",
        tags=("user_message",),
        arousal=ctx.user_signal["arousal"],
        salience=ctx.user_signal["salience"],
    )
    orch._memory.remember(
        content=ctx.reply,
        anchor={
            "event_id": ctx.ai_event.event_id,
            "quote": ctx.reply,
            "speaker": ctx.character_view["name"],
            "origin": "ai_reply",
        },
        importance=0.4,
        kind="dialogue",
        tags=("ai_reply",),
        arousal=ctx.ai_signal["arousal"],
        salience=ctx.ai_signal["salience"],
    )
    ctx.degraded = orch._memory.degrade()
    mark(
        "memory_write",
        degraded=ctx.degraded,
        user_arousal=round(ctx.user_signal["arousal"], 3),
        user_salience=round(ctx.user_signal["salience"], 3),
        ai_arousal=round(ctx.ai_signal["arousal"], 3),
        ai_salience=round(ctx.ai_signal["salience"], 3),
        signals=ctx.user_signal["signals"],
    )

    # ---- hostility ----
    scene_after = orch._events.scene_snapshot()
    hostility_result = orch._apply_hostility(
        entity_id=ctx.char_entity_id,
        view=ctx.character_view,
        message=ctx.message,
        scene=scene_after,
    )
    ctx.hostility_before = hostility_result["before"]
    ctx.hostility_after = hostility_result["after"]
    ctx.character_view = hostility_result["view"]
    ctx.final_scene = scene_after
    mark(
        "hostility",
        before=ctx.hostility_before,
        after=ctx.hostility_after,
        delta=hostility_result["delta"],
        signals=hostility_result["signals"],
    )


def _build_response(ctx: Any, orch: Any, trace: Any, started: float) -> Dict[str, Any]:
    """组装最终返回值。"""
    cognition_after = orch._cognition.snapshot(ctx.user_entity_id)
    resp: Dict[str, Any] = {
        "version": "v2",
        "reply": ctx.reply,
        "secret_blocked": ctx.secret_blocked,
        "char_id": ctx.char_id,
        "user_id": ctx.user_id,
        "session_id": ctx.session_id,
        "dialog_type": ctx.dialog_type,
        "character": ctx.character_view,
        "user": ctx.user_view,
    }
    if str(ctx.dialog_type or "user_char") == "char_char":
        resp["speaker_char"] = ctx.speaker_char_view
        resp["speaker_char_id"] = ctx.speaker_char_id
    resp.update({
        "events": {
            "user": ctx.user_event.to_dict(),
            "ai": ctx.ai_event.to_dict(),
        },
        "cognition": cognition_after,
        "recalled_memories": ctx.memories,
        "memory": {
            "stats": orch._memory.stats(),
            "degraded": ctx.degraded,
        },
        "scene": ctx.final_scene,
        "trace": trace,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
    })
    return resp
