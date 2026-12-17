/** /api/v2/chat 归一化用的通用类型守卫与字段读取工具。 */

export const isObject = (value) =>
  value !== null && typeof value === 'object' && !Array.isArray(value)

export const asArray = (value) => (Array.isArray(value) ? value : [])

export const asString = (value, fallback = '') =>
  typeof value === 'string'
    ? value
    : value === null || value === undefined
      ? fallback
      : String(value)

export const asNumber = (value) => {
  if (value === null || value === undefined || value === '') return null
  const num = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(num) ? num : null
}
