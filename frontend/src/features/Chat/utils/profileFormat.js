import { asText, readText } from './profileTrace'

/**
 * 档案字段格式化层：只负责把原始值转成可展示文本 / 百分比。
 */

function toPercent(value) {
  if (value === null || value === undefined || value === '') return null

  const num = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(num)) return null

  const percent = num <= 1 ? num * 100 : num
  return Math.min(100, Math.max(0, Math.round(percent)))
}

function parsePercent(text) {
  const match = asText(text).match(/信任(?:度)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*%?/)
  if (!match) return null
  return toPercent(match[1])
}

function formatAbility(data) {
  const fields = [
    ['observation', '观察力'],
    ['empathy', '共情'],
    ['action', '行动力'],
  ]

  const parts = fields
    .map(([key, label]) => {
      const value = asText(data?.[key])
      return value ? `${label} ${value}` : ''
    })
    .filter(Boolean)

  if (parts.length) return parts.join(' / ')
  return readText(data, ['ability', 'level', 'tier'])
}

function formatTopics(value) {
  if (!Array.isArray(value)) return ''

  return value
    .map((item) => (Array.isArray(item) ? item[0] : item))
    .map(asText)
    .filter(Boolean)
    .join('、')
}

function formatItems(data) {
  const items = Array.isArray(data?.items) ? data.items : null
  if (items) {
    return items.map(asText).filter(Boolean).join('、')
  }
  return readText(data, ['item', 'items', 'holding', 'owned'])
}

export { toPercent, parsePercent, formatAbility, formatTopics, formatItems }
