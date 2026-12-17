/**
 * 世界目录配置请求层。
 *   GET  /api/world/config
 *   POST /api/world/config   { world_dir }
 *   POST /api/world/rescan   { full }
 * rescan 可能较慢，单独放宽超时。
 */

const API_BASE = '/api'
const DEFAULT_TIMEOUT = 20000
const RESCAN_TIMEOUT = 120000

async function request(path, { method = 'GET', body, timeoutMs = DEFAULT_TIMEOUT } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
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
        invalidPath: response.status === 400,
        data: null,
        error: detail || `HTTP ${response.status}`,
      }
    }
    return { ok: true, status: response.status, data: payload || {}, error: null }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error(`[API ERROR] ${path}`, error)
    }
    return { ok: false, status: 0, invalidPath: false, data: null, error }
  } finally {
    clearTimeout(timer)
  }
}

export function fetchWorldConfig() {
  return request('/world/config')
}

export function saveWorldConfig(worldDir) {
  return request('/world/config', { method: 'POST', body: { world_dir: worldDir } })
}

export function rescanWorld(full = false) {
  return request('/world/rescan', {
    method: 'POST',
    body: { full: Boolean(full) },
    timeoutMs: RESCAN_TIMEOUT,
  })
}
