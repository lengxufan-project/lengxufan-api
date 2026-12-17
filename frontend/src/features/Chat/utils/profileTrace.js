/**
 * 溯源数据读取层：只负责对象安全读取、容器节点查找与轮次选取。
 * 不包含任何字段格式化或 UI 语义。
 */

const isPlainObject = (value) =>
  value !== null && typeof value === 'object' && !Array.isArray(value)

function asText(value) {
  if (typeof value === 'string') return value.trim()
  if (typeof value === 'number' && Number.isFinite(value)) return String(value)
  return ''
}

function asObject(value) {
  return isPlainObject(value) ? value : {}
}

function readPath(source, path) {
  return path.split('.').reduce((current, key) => {
    if (!isPlainObject(current)) return undefined
    return current[key]
  }, source)
}

function readText(source, paths) {
  if (!isPlainObject(source)) return ''

  for (const path of paths) {
    const value = asText(readPath(source, path))
    if (value) return value
  }
  return ''
}

function nodeKey(node) {
  const explicit = asText(node?.key)
  if (explicit) return explicit

  const id = asText(node?.id)
  return id.includes('.') ? id.split('.').pop() : id
}

function findNode(trace, key, groupPrefix) {
  const groups = Array.isArray(trace?.groups) ? trace.groups : []

  for (const group of groups) {
    if (groupPrefix) {
      const groupId = asText(group?.id)
      const groupName = asText(group?.name)
      const matched =
        groupId === `group-${groupPrefix}` ||
        groupName.startsWith(`${groupPrefix}组`)
      if (!matched) continue
    }

    const nodes = Array.isArray(group?.nodes) ? group.nodes : []
    const node = nodes.find((item) => nodeKey(item) === key)
    if (node) return node
  }

  return null
}

function turnOrder(trace, turnId) {
  const source = asText(trace?.turnId) || asText(turnId)
  const numbers = source.match(/\d+/g)
  if (!numbers) return Number.NaN
  return Number(numbers[numbers.length - 1])
}

/**
 * 优先展示当前正在溯源的那一轮；否则取数字最大的轮次（最新一轮）。
 * 刷新后 traceData 的键顺序可能变化，因此不依赖对象插入顺序。
 */
function pickTrace(traceData, activeTurnId) {
  if (!isPlainObject(traceData)) return null

  if (activeTurnId && isPlainObject(traceData[activeTurnId])) {
    return traceData[activeTurnId]
  }

  const entries = Object.entries(traceData).filter(([, trace]) =>
    isPlainObject(trace),
  )
  if (!entries.length) return null

  const ordered = entries
    .map(([turnId, trace], index) => ({
      trace,
      index,
      order: turnOrder(trace, turnId),
    }))
    .sort((a, b) => {
      const aFinite = Number.isFinite(a.order)
      const bFinite = Number.isFinite(b.order)

      if (aFinite && bFinite && a.order !== b.order) return a.order - b.order
      if (aFinite !== bFinite) return aFinite ? 1 : -1
      return a.index - b.index
    })

  return ordered[ordered.length - 1].trace
}

export { asText, asObject, readText, findNode, pickTrace }
