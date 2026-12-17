/**
 * 理念矩阵请求层。
 *   POST /api/world/matrix/compose   { dimensions }
 *   POST /api/world/generate_from_matrix { slices, entity_type, seed?, use_llm?, dry_run?, tension_key? }
 * cell_count > 24 时后端返回 400，这里标记 tooManyCells。
 */

const API_BASE = '/api'
const TIMEOUT = 30000

async function request(path, body) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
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
        tooManyCells: response.status === 400,
        data: null,
        error: detail || `HTTP ${response.status}`,
      }
    }
    return { ok: true, status: response.status, data: payload || {}, error: null }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error(`[API ERROR] ${path}`, error)
    }
    return { ok: false, status: 0, tooManyCells: false, data: null, error }
  } finally {
    clearTimeout(timer)
  }
}

export function composeMatrix(dimensions) {
  return request('/world/matrix/compose', { dimensions })
}

export function generateFromMatrix({
  slices,
  entityType = 'character',
  seed,
  useLlm = false,
  dryRun = false,
  tensionKey,
}) {
  return request('/world/generate_from_matrix', {
    slices,
    entity_type: entityType,
    seed,
    use_llm: useLlm,
    dry_run: dryRun,
    tension_key: tensionKey,
  })
}
