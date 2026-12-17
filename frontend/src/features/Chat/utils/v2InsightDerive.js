/**
 * v2 系统透视面板 —— 事件卡片与根模型的纯派生。
 * 输入 useV2ChatStore 的归一化记录，输出可直接渲染的模型；可独立测试。
 */

import { buildCognitionModel } from './v2CognitionDerive'
import { detectBlameSignal } from './v2BlameHeuristic'
import {
  buildError,
  buildRedline,
  buildSummary,
  resolveInitiator,
} from './v2KernelStatusDerive'
import {
  formatDuration,
  formatEventTime,
  formatRecordTime,
  shortId,
} from './v2InsightFormat'

function buildPayloadTags(payload) {
  if (!payload || typeof payload !== 'object') return []
  const tags = []
  if (Array.isArray(payload.belief_ids)) tags.push(`belief ×${payload.belief_ids.length}`)
  if (Array.isArray(payload.memory_ids)) tags.push(`memory ×${payload.memory_ids.length}`)
  if (payload.user_event_id) tags.push(`parent ${shortId(payload.user_event_id, 8, 4)}`)
  if (payload.session_id) tags.push(payload.session_id)
  return tags
}

/** 双时态：两条时间轴各自标注语义，避免被当成同一时间。 */
function buildTimeColumns(event) {
  return [
    {
      code: 'EVENT_TIME',
      label: '叙事时间',
      semantic: '无时区 · 场景推进器',
      value: formatEventTime(event.eventTime),
    },
    {
      code: 'RECORD_TIME',
      label: '落库时间',
      semantic: 'UTC · 真实写入',
      value: formatRecordTime(event.recordTime),
    },
  ]
}

export function buildEventCard(event, index) {
  if (!event) return null
  const initiator = resolveInitiator(event.initiatorKind)
  const ownership = event.ownership || 'append_only'
  const ownershipLabel =
    ownership === 'ai_locked'
      ? 'AI 归属锁'
      : ownership === 'append_only'
        ? '仅追加'
        : ownership

  return {
    key: event.id || `event-${index}`,
    initiatorLabel: initiator.label,
    initiatorTone: initiator.tone,
    initiatorName: event.initiator || '—',
    initiatorKind: event.initiatorKind || 'unknown',
    sequence: event.sequence,
    action: event.action || '',
    actionType: event.actionType || 'unknown',
    ownership,
    ownershipLabel,
    ownershipTone: ownership === 'ai_locked' ? 'ai' : 'neutral',
    sealed: event.sealed === true,
    timeColumns: buildTimeColumns(event),
    threadId: event.threadId || '—',
    sceneId: event.sceneId || '—',
    causalParentShort: event.causalParent
      ? shortId(event.causalParent, 8, 4)
      : 'ROOT',
    eventIdShort: shortId(event.id, 10, 5),
    recordHashShort: shortId(event.recordHash, 8, 6),
    payloadTags: buildPayloadTags(event.payload),
    blame: detectBlameSignal(event),
  }
}

function buildMeta(record, state) {
  return {
    charId: record?.meta?.charId || state?.charId || '—',
    userId: record?.meta?.userId || state?.userId || '—',
    sessionId: record?.meta?.sessionId || state?.sessionId || '—',
    elapsedLabel: formatDuration(record?.meta?.elapsedMs ?? record?.elapsedMs),
  }
}

function buildScene(scene) {
  if (!scene) return null
  return {
    sceneId: scene.sceneId || '—',
    location: scene.location || '—',
    narrativeTime: formatEventTime(scene.narrativeTime),
    tick: scene.tick ?? '—',
    eventCount: scene.eventCount ?? '—',
    mainlineThread: scene.mainlineThread || '—',
    mainlineGoal: scene.mainlineGoal || '',
    mainlineActive:
      scene.mainlineStatus === 'active' && Boolean(scene.mainlineGoal),
  }
}

/**
 * 组合透视图模型。
 *
 * state 是 /api/v2/state 的只读快照（可能为 null），record 是最近一轮
 * useV2ChatStore 记录。事件优先展示 state.recent_events（后端保证最新 5 条、
 * 最新在前）；没有快照时退化为本轮两条事件。
 */
export function buildInsightModel(record, lastError, latestTurnId, state) {
  const recentEvents = Array.isArray(state?.recentEvents)
    ? state.recentEvents
    : []
  const turnEvents = Array.isArray(record?.events?.list)
    ? record.events.list
    : []
  const list = recentEvents.length ? recentEvents : turnEvents
  const cognition = buildCognitionModel(state?.cognition || record?.cognition)
  const scene = state?.scene || record?.scene || null
  const secrets = record?.secrets
  // 最近一次失败时，record 仍是上一成功轮次的数据。
  const staleSuccess = Boolean(
    record && lastError && latestTurnId && latestTurnId !== lastError.turnId,
  )
  return {
    hasRecord: Boolean(record || state),
    hasTurn: Boolean(record),
    fromState: Boolean(state),
    staleSuccess,
    eventTitle: recentEvents.length
      ? '最近事件 · STATE'
      : staleSuccess
        ? '上一成功轮次'
        : '本轮事件',
    meta: buildMeta(record, state),
    scene: buildScene(scene),
    summary: buildSummary(list, cognition, secrets),
    events: list.map(buildEventCard).filter(Boolean),
    cognition,
    redline: buildRedline(secrets),
    error: buildError(lastError),
  }
}
