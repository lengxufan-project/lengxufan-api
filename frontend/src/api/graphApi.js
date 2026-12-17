/**
 * 关系图请求层。
 *   GET /api/v2/entities?type=all&limit=&offset=
 *   GET /api/v2/relations?limit=&offset=
 * 后端由另一条线并行实现；字段不符时以冻结契约为准，UI 侧尽力兼容常见命名。
 */

const API_BASE = '/api'
const TIMEOUT = 20000

async function request(path) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      headers: { Accept: 'application/json' },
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
        data: null,
        error: detail || `HTTP ${response.status}`,
      }
    }
    return { ok: true, status: response.status, data: payload || {}, error: null }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error(`[API ERROR] ${path}`, error)
    }
    return { ok: false, status: 0, data: null, error }
  } finally {
    clearTimeout(timer)
  }
}

export function fetchGraphEntities({ limit = 200, offset = 0 } = {}) {
  return request(`/v2/entities?type=all&limit=${limit}&offset=${offset}`)
}

export function fetchGraphRelations({ limit = 200, offset = 0 } = {}) {
  return request(`/v2/relations?limit=${limit}&offset=${offset}`)
}
