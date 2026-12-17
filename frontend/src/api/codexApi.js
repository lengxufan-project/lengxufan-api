/**
 * 设定集（Codex）请求层。
 *
 * 冻结契约：
 *   GET  /api/v2/entities?type=character|faction|all&q=&limit=50&offset=0
 *   GET  /api/v2/entities/<entity_id>/markdown        → text/markdown
 *   POST /api/v2/entities  { name, entity_type, public_attributes } → 201 / 409
 *   PUT  /api/v2/entities/<entity_id>  { public_attributes }
 *   GET  /api/world/events?limit=20&offset=0&rule_id=
 *   POST /api/rules/evaluate
 *
 * 所有函数不抛异常，返回 { ok, status, data/error }；409 单独标记 conflict，
 * 400（如势力类型未接入）保留后端消息，供 UI 如实提示。
 */

const API_BASE = '/api'
const TIMEOUT = 20000

async function request(path, options = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
    })
    const text = await response.text()
    let payload = null
    if (text) {
      try {
        payload = JSON.parse(text)
      } catch {
        payload = text
      }
    }
    if (!response.ok) {
      const detail =
        typeof payload === 'object' && payload
          ? payload.message || payload.error || JSON.stringify(payload)
          : String(payload || '')
      return {
        ok: false,
        status: response.status,
        conflict: response.status === 409,
        data: null,
        raw: payload,
        error: detail || `HTTP ${response.status}`,
      }
    }
    return {
      ok: true,
      status: response.status,
      conflict: false,
      data: payload,
      raw: payload,
      error: null,
    }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error(`[API ERROR] ${path}`, error)
    }
    return { ok: false, status: 0, conflict: false, data: null, error }
  } finally {
    clearTimeout(timer)
  }
}

export function fetchEntities({
  type = 'character',
  q = '',
  limit = 50,
  offset = 0,
} = {}) {
  const params = new URLSearchParams({
    type,
    limit: String(limit),
    offset: String(offset),
  })
  if (q) params.set('q', q)
  return request(`/v2/entities?${params.toString()}`)
}

export function fetchEntityMarkdown(entityId) {
  return request(`/v2/entities/${encodeURIComponent(entityId)}/markdown`)
}

export function createEntity({ name, entityType, publicAttributes, createFaction = false }) {
  return request('/v2/entities', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({
      name,
      entity_type: entityType,
      public_attributes: publicAttributes,
      ...(createFaction ? { create_faction: true } : {}),
    }),
  })
}

export function updateEntity(entityId, publicAttributes) {
  return request(`/v2/entities/${encodeURIComponent(entityId)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ public_attributes: publicAttributes }),
  })
}

export function fetchWorldEvents({ limit = 20, offset = 0, ruleId } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })
  if (ruleId) params.set('rule_id', ruleId)
  return request(`/world/events?${params.toString()}`)
}

export function evaluateRules() {
  return request('/rules/evaluate', {
    method: 'POST',
    headers: { Accept: 'application/json' },
  })
}

/** 可选接口；失败时导出流程静默跳过，不影响主导出。 */
export function fetchNovelOutline() {
  return request('/export/novel_outline')
}
