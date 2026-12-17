/**
 * AI 推责 / 甩锅信号的纯函数启发式。
 *
 * 优先级：
 *   1. 后端显式字段（payload.blame / deflect / responsibility_shift 等）优先；
 *   2. 否则对 action_type 与 payload 的键/值做关键字匹配（本地启发式）
 *      —— 这不是后端口径，UI 必须标注为启发式。
 * 只对 initiator_kind=ai 的事件生效。
 */

const KEYWORDS = [
  'blame',
  'blaming',
  'deflect',
  'deflection',
  'shift_blame',
  'push_blame',
  'push_responsibility',
  'responsibility_shift',
  '推责',
  '归咎',
  '甩锅',
  '推卸',
  '责任转移',
  '倒打一耙',
]

const EXPLICIT_KEYS = [
  'blame',
  'blame_flag',
  'deflect',
  'deflect_flag',
  'responsibility_shift',
  'attribution_shift',
  'blame_score',
]

const NEGATIVE_VALUES = new Set(['', 'false', 'none', 'null', '0', 'no', 'neutral', 'clear'])

function isExplicitFlag(value) {
  if (typeof value === 'boolean') return value
  if (typeof value === 'number') return value > 0
  if (typeof value === 'string') return !NEGATIVE_VALUES.has(value.trim().toLowerCase())
  return false
}

function matchKeyword(text) {
  const lower = String(text ?? '').toLowerCase()
  return KEYWORDS.find((keyword) => lower.includes(keyword.toLowerCase())) || null
}

/** 扫描 payload 的键、字符串值与字符串数组，收集命中的关键字。 */
function collectPayloadSignals(payload) {
  const signals = []
  Object.entries(payload).forEach(([key, value]) => {
    const keyHit = matchKeyword(key)
    if (keyHit) signals.push(`payload.${key} 键含「${keyHit}」`)

    if (typeof value === 'string') {
      const hit = matchKeyword(value)
      if (hit) signals.push(`payload.${key} 值含「${hit}」`)
    } else if (Array.isArray(value)) {
      value.forEach((item) => {
        if (typeof item !== 'string') return
        const hit = matchKeyword(item)
        if (hit) signals.push(`payload.${key}[] 含「${hit}」`)
      })
    }
  })
  return signals
}

export function detectBlameSignal(event) {
  const idle = { flagged: false, source: 'none', sourceLabel: '未命中', signals: [] }
  if (!event || event.initiatorKind !== 'ai') return idle

  const payload =
    event.payload && typeof event.payload === 'object' ? event.payload : {}

  for (const key of EXPLICIT_KEYS) {
    if (!Object.prototype.hasOwnProperty.call(payload, key)) continue
    return {
      flagged: isExplicitFlag(payload[key]),
      source: 'backend_field',
      sourceLabel: '后端字段',
      signals: [`payload.${key} = ${JSON.stringify(payload[key])}`],
    }
  }

  const signals = []
  const actionTypeHit = matchKeyword(event.actionType)
  if (actionTypeHit) signals.push(`action_type 含「${actionTypeHit}」`)
  signals.push(...collectPayloadSignals(payload))

  if (!signals.length) return idle

  return {
    flagged: true,
    source: 'heuristic',
    sourceLabel: '本地启发式',
    signals,
  }
}
