/**
 * /api/v2/chat 响应归一化适配层。
 *
 * 后端契约以 routes/chat_v2_routes.py + orchestrator.handle_chat 为准：
 *   events.user / events.ai   对象（不是数组）；initiator、event_time、record_time、sealed 等
 *   cognition                 认知快照（belief.confidence、private_note_count）
 *   scene                     叙事时间与地点
 *   recalled_memories / memory 召回记忆与统计
 *
 * 本文件只做“后端字段 -> 前端稳定字段”的纯函数映射，不发起请求、不持有状态，
 * 供后续“系统透视面板”直接消费。
 *
 * 显式映射关系（后端 snake_case -> 前端 camelCase）：
 *   events.user / events.ai            -> events.user / events.ai（另汇总 events.list）
 *   event_time                          -> eventTime（叙事时间，无时区，每轮 +1 分钟）
 *   record_time                         -> recordTime（UTC 落库时间，带 +00:00）
 *   initiator / initiator_kind          -> initiator / initiatorKind
 *   ownership / sealed                  -> ownership / sealed
 *   cognition.active_beliefs            -> cognition.activeBeliefs
 *   active_beliefs[].confidence (0–0.95)-> confidence（保持同一区间，不做百分比换算）
 *   cognition.private_note_count        -> cognition.privateNoteCount / secrets.privateNoteCount
 *   user.has_secrets / character.has_secrets -> secrets.userHasSecrets / secrets.characterHasSecrets
 *   secret_blocked                      -> secrets.guardTriggered（缺失时 false，并置 contractDrift）
 *   trace[stage=secret_guard] blocked/hits -> secrets.guardTriggered / secrets.guardHits
 */

import { asArray, asNumber, asString, isObject } from './v2ChatUtils'
import {
  normalizeEntity,
  normalizeEvent,
  normalizeMemory,
  normalizeScene,
  normalizeSecrets,
  normalizeTrace,
} from './v2ChatNormalizers'

// 后端 confidence 区间是 0.0–0.95（不是 0–1），这里保持该上限，不做放大。
const CONFIDENCE_MAX = 0.95
const clampConfidence = (value) =>
  Math.min(CONFIDENCE_MAX, Math.max(0, value))

function normalizeAnchor(raw) {
  if (!isObject(raw)) return null
  return {
    anchorId: asString(raw.anchor_id),
    eventId: asString(raw.event_id),
    quote: asString(raw.quote),
    speaker: asString(raw.speaker),
    origin: asString(raw.origin, 'unknown'),
    recordedAt: asString(raw.recorded_at),
  }
}

function normalizeBelief(raw) {
  if (!isObject(raw)) return null
  const confidence = asNumber(raw.confidence)

  return {
    id: asString(raw.belief_id),
    subjectId: asString(raw.subject_id),
    predicate: asString(raw.predicate),
    value: asString(raw.value),
    // confidence ∈ [0, 0.95]，后端已做衰减；缺失时按 0 处理，面板不要误读为“已确认”。
    confidence: confidence === null ? 0 : clampConfidence(confidence),
    status: asString(raw.status, 'active'),
    isMisconception: raw.is_misconception === true,
    supersededBy: raw.superseded_by ?? null,
    halfLifeHours: asNumber(raw.half_life_hours),
    createdAt: asString(raw.created_at),
    updatedAt: asString(raw.updated_at),
    lastDecayedAt: asString(raw.last_decayed_at),
    evidence: asArray(raw.evidence).map(normalizeAnchor).filter(Boolean),
  }
}

/**
 * 把 /api/v2/state 只读快照整理成与 chat 响应一致的稳定结构。
 *
 * 后端字段：character / user / cognition_snapshot / recent_events / scene_state。
 * recent_events 最多 5 条且最新在前；缺少 user_id 或用户不存在时后端返回 404，
 * 由 api 层标记 notFound，不走这里。
 */
export function normalizeV2State(raw) {
  const source = isObject(raw) ? raw : {}
  const cognitionRaw = isObject(source.cognition_snapshot)
    ? source.cognition_snapshot
    : {}
  const activeBeliefs = asArray(cognitionRaw.active_beliefs)
    .map(normalizeBelief)
    .filter(Boolean)
  const misconceptions = asArray(cognitionRaw.misconceptions)
    .map(normalizeBelief)
    .filter(Boolean)
  const recentEvents = asArray(source.recent_events)
    .map(normalizeEvent)
    .filter(Boolean)

  return {
    version: asString(source.version, 'v2'),
    charId: asString(source.char_id),
    userId: asString(source.user_id),
    sessionId: asString(source.session_id),
    character: normalizeEntity(source.character),
    user: normalizeEntity(source.user),
    cognition: {
      subjectId: asString(cognitionRaw.subject_id),
      activeBeliefs,
      misconceptions,
      topConfidence: activeBeliefs.length
        ? Math.max(...activeBeliefs.map((item) => item.confidence))
        : 0,
      privateNoteCount: asNumber(cognitionRaw.private_note_count) ?? 0,
      generatedAt: asString(cognitionRaw.generated_at),
    },
    recentEvents,
    scene: normalizeScene(source.scene_state ?? source.scene),
  }
}

/** 把 v2 原始响应整理成稳定结构（纯 JSON，一次性完整响应）。 */
export function normalizeV2ChatResponse(raw) {
  const source = isObject(raw) ? raw : {}
  const eventsRaw = isObject(source.events) ? source.events : {}
  const cognitionRaw = isObject(source.cognition) ? source.cognition : {}
  const memoryRaw = isObject(source.memory) ? source.memory : {}

  const userEvent = normalizeEvent(eventsRaw.user)
  const aiEvent = normalizeEvent(eventsRaw.ai)
  const activeBeliefs = asArray(cognitionRaw.active_beliefs)
    .map(normalizeBelief)
    .filter(Boolean)
  const misconceptions = asArray(cognitionRaw.misconceptions)
    .map(normalizeBelief)
    .filter(Boolean)
  const privateNoteCount = asNumber(cognitionRaw.private_note_count) ?? 0

  const character = normalizeEntity(source.character)
  const user = normalizeEntity(source.user)
  const trace = normalizeTrace(source.trace)

  return {
    version: asString(source.version, 'v2'),
    reply: asString(source.reply),
    meta: {
      charId: asString(source.char_id),
      userId: asString(source.user_id),
      sessionId: asString(source.session_id),
      elapsedMs: asNumber(source.elapsed_ms),
    },
    character,
    user,
    events: {
      user: userEvent,
      ai: aiEvent,
      list: [userEvent, aiEvent].filter(Boolean),
    },
    cognition: {
      subjectId: asString(cognitionRaw.subject_id),
      activeBeliefs,
      misconceptions,
      topConfidence: activeBeliefs.length
        ? Math.max(...activeBeliefs.map((item) => item.confidence))
        : 0,
      privateNoteCount,
      generatedAt: asString(cognitionRaw.generated_at),
    },
    // guardTriggered / guardHits 来自后端 secret_blocked 与 trace.secret_guard；
    // 缺失时按 false / 0 兜底，并由 contractDrift 标记契约漂移。
    secrets: normalizeSecrets(source, trace, user, character, privateNoteCount),
    scene: normalizeScene(source.scene),
    recalledMemories: asArray(source.recalled_memories)
      .map(normalizeMemory)
      .filter(Boolean),
    memory: {
      stats: isObject(memoryRaw.stats) ? memoryRaw.stats : {},
      degraded: memoryRaw.degraded ?? null,
    },
    trace,
    elapsedMs: asNumber(source.elapsed_ms),
  }
}
