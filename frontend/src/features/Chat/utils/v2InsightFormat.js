/**
 * v2 系统透视面板 —— 纯格式化函数。
 * 不依赖 React / 不发请求，可独立测试。
 */

export const CONFIDENCE_CEILING = 0.95
export const CONFIDENCE_RANGE_LABEL = '0.00–0.95'

/** 把任意输入夹取到后端认知区间 [0, 0.95]。 */
export function normalizeConfidence(value) {
  const next = Number(value)
  if (!Number.isFinite(next)) return 0
  return Math.max(0, Math.min(CONFIDENCE_CEILING, next))
}

/**
 * confidence 百分比化：按 0.95 上限换算进度条长度。
 * 注意这不是“0–1 满值”，0.95 才是后端允许的最高置信。
 */
export function toConfidencePercent(value) {
  return Math.round((normalizeConfidence(value) / CONFIDENCE_CEILING) * 100)
}

export function formatConfidence(value) {
  return normalizeConfidence(value).toFixed(2)
}

/** 叙事时间：原样展示，不做时区换算。 */
export function formatEventTime(value) {
  const raw = String(value ?? '').trim()
  if (!raw) return '—'
  return raw.replace('T', ' ')
}

/** 落库时间：统一转成 UTC 展示，明确区别于叙事时间。 */
export function formatRecordTime(value) {
  const raw = String(value ?? '').trim()
  if (!raw) return '—'
  const date = new Date(raw)
  if (Number.isNaN(date.getTime())) return raw
  const iso = date.toISOString()
  return `${iso.slice(0, 10)} ${iso.slice(11, 19)} UTC`
}

/** 长 ID / 哈希的中间省略展示。 */
export function shortId(value, head = 10, tail = 5) {
  const raw = String(value ?? '')
  if (!raw) return '—'
  if (raw.length <= head + tail + 1) return raw
  return `${raw.slice(0, head)}…${raw.slice(-tail)}`
}

export function formatDuration(value) {
  const next = Number(value)
  if (!Number.isFinite(next) || next < 0) return '—'
  if (next < 1000) return `${Math.round(next)}ms`
  return `${(next / 1000).toFixed(2)}s`
}
