/**
 * v2 系统透视面板 —— 摘要 / 红线 / 流水线错误的纯派生。
 * 与图表无关，可独立测试；不依赖 React。
 */

import {
  formatConfidence,
  formatRecordTime,
  toConfidencePercent,
} from './v2InsightFormat'

const INITIATOR_META = {
  ai: { label: 'AI', tone: 'ai' },
  user: { label: 'USER', tone: 'user' },
  system: { label: 'SYSTEM', tone: 'neutral' },
  world: { label: 'WORLD', tone: 'neutral' },
}

export function resolveInitiator(kind) {
  return (
    INITIATOR_META[kind] || {
      label: String(kind || 'unknown').toUpperCase(),
      tone: 'neutral',
    }
  )
}

export function buildSummary(list, cognition, secrets) {
  const initiators = []
  const seen = new Set()
  list.forEach((event) => {
    const kind = event?.initiatorKind || 'unknown'
    if (seen.has(kind)) return
    seen.add(kind)
    initiators.push({ kind, ...resolveInitiator(kind) })
  })

  const topConfidence = Number(cognition?.topConfidence)
  return {
    eventCount: list.length,
    initiators,
    sealedCount: list.filter((event) => event?.sealed === true).length,
    topConfidenceText: formatConfidence(topConfidence),
    topConfidencePercent: toConfidencePercent(topConfidence),
    privateNoteCount: Number(secrets?.privateNoteCount) || 0,
  }
}

const REDLINE_STATES = {
  blocked: {
    tone: 'danger',
    headline: 'AI 回复中的秘密已替换',
    note: '来源：后端 secret_blocked = true（或 trace.secret_guard.blocked）；原文不落面板。',
  },
  clear: {
    tone: 'clear',
    headline: '本轮未检测到秘密泄漏',
    note: '来源：secret_blocked = false，且 trace.secret_guard 阶段齐全。',
  },
  drift: {
    tone: 'warn',
    headline: '契约漂移：后端未返回拦截字段，无法确认本轮是否安全',
    note: '缺失 secret_blocked / trace.secret_guard；缺失字段按契约漂移处理，不代表安全。',
  },
}

/**
 * 秘密红线三态：blocked / clear / drift。
 * 只有 guardTriggered === true 才算拦截；无法确认时一律落到 drift，绝不显示“安全”。
 * 旧 localStorage 记录缺少 guardTriggered / contractDrift，按 drift 容忍。
 */
export function buildRedline(secrets) {
  const userHasSecrets = secrets?.userHasSecrets === true
  const characterHasSecrets = secrets?.characterHasSecrets === true
  const privateNoteCount = Number(secrets?.privateNoteCount) || 0
  const hasSecretMarkers =
    userHasSecrets || characterHasSecrets || privateNoteCount > 0

  const guardKnown = typeof secrets?.guardTriggered === 'boolean'
  const guardTriggered = guardKnown ? secrets.guardTriggered : false
  const guardHits = Number(secrets?.guardHits) || 0
  const drift = secrets?.contractDrift
  const hasDriftObject = drift !== null && typeof drift === 'object'
  // 缺字段一律视为漂移：没有契约对象 → 两项都缺；有对象则按其标记。
  const secretBlockedDrift = hasDriftObject ? drift.secretBlocked === true : true
  const secretGuardDrift = hasDriftObject ? drift.secretGuard === true : true
  const driftDetected = !guardKnown || secretBlockedDrift || secretGuardDrift

  let state = 'drift'
  if (guardTriggered) state = 'blocked'
  else if (!driftDetected) state = 'clear'

  const meta = REDLINE_STATES[state]
  const driftFields = []
  if (!guardKnown || (hasDriftObject && drift.secretBlocked === true)) {
    driftFields.push('secret_blocked')
  }
  if (!hasDriftObject || drift.secretGuard === true) {
    driftFields.push('secret_guard')
  }

  return {
    state,
    tone: meta.tone,
    headline: meta.headline,
    note: meta.note,
    guardTriggered: guardKnown ? guardTriggered : null,
    guardHits,
    driftFields,
    hasSecretMarkers,
    userHasSecrets,
    characterHasSecrets,
    privateNoteCount,
  }
}

export function buildError(lastError) {
  if (!lastError) return null
  const at = Number(lastError.at)
  const occurredAt =
    Number.isFinite(at) && at > 0
      ? formatRecordTime(new Date(at).toISOString())
      : '—'

  return {
    headline: '内部流水线异常',
    message: String(lastError.message || '未知错误'),
    turnId: String(lastError.turnId || '—'),
    occurredAt,
  }
}
