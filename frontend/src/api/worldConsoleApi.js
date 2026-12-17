/**
 * 创世终端新增请求（后端正在实现，未就绪时返回 404/405，不在前端造数据）。
 *   POST /api/world/decompose    { word }
 *   POST /api/world/open_folder  {}
 */

const API_BASE = '/api'
const TIMEOUT = 30000

async function request(path, { method = 'GET', body } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method,
      signal: controller.signal,
      ...(body
        ? {
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify(body),
          }
        : {}),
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
        notReady: response.status === 404 || response.status === 405,
        data: null,
        error: detail || `HTTP ${response.status}`,
      }
    }
    return { ok: true, status: response.status, notReady: false, data: payload || {}, error: null }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error(`[API ERROR] ${path}`, error)
    }
    return { ok: false, status: 0, notReady: false, data: null, error }
  } finally {
    clearTimeout(timer)
  }
}

export function decomposeConcept(word) {
  return request('/world/decompose', { method: 'POST', body: { word } })
}

export function openWorldFolder() {
  return request('/world/open_folder', { method: 'POST', body: {} })
}
