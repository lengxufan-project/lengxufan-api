/**
 * Chat store 的合并纯逻辑：本地缓存与后端数据的增量合并。
 * 不持有任何状态，只做数据变换。
 *
 * V1 applyStateToTrace 已剥离：后端 /api/state 快照不再可用（state_routes 已归档），
 * trace 的动态字段更新由 V2 模块负责。
 */

const isPlainObject = (value) =>
  value !== null && typeof value === 'object' && !Array.isArray(value)

function messageKey(message) {
  if (message?.id !== undefined && message?.id !== null) return String(message.id)
  return `${message?.turnId || ''}|${message?.role || ''}|${message?.text || ''}`
}

/**
 * 合并本地缓存消息与后端消息：
 * 保留本地时间线，同 ID 消息用后端字段增量覆盖，后端新增消息追加到尾部。
 */
function mergeMessages(cachedMessages, incomingMessages) {
  const local = Array.isArray(cachedMessages) ? cachedMessages : []
  const incoming = Array.isArray(incomingMessages) ? incomingMessages : []

  if (!incoming.length) return local
  if (!local.length) return incoming

  const merged = [...local]
  const indexByKey = new Map(
    merged.map((message, index) => [messageKey(message), index]),
  )

  incoming.forEach((message) => {
    const key = messageKey(message)
    const index = indexByKey.get(key)

    if (index === undefined) {
      indexByKey.set(key, merged.length)
      merged.push(message)
      return
    }

    merged[index] = { ...merged[index], ...message }
  })

  return merged
}

/**
 * 合并本地缓存溯源与后端溯源：
 * 同 turnId 以本地为准（保留用户意图批注），后端新增轮次补入。
 *
 * V1 applyStateToTrace 已剥离：后端 /api/state 快照不再可用，
 * snapshot 参数保留签名但不再消费。
 */
function mergeTraceData(cachedTraceData, incomingTraceData, snapshot) {
  const local = isPlainObject(cachedTraceData) ? cachedTraceData : {}
  const incoming = isPlainObject(incomingTraceData) ? incomingTraceData : {}
  // 同 turnId：incoming 先写，local 后覆盖，保证用户批注不被后端覆盖。
  return { ...incoming, ...local }
}

export { mergeMessages, mergeTraceData }
