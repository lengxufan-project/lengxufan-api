/**
 * 世界树请求层（磁盘投影，不缓存结构）。
 *   GET  /api/world/tree
 *   POST /api/world/mkdir   { path }
 *   POST /api/world/move    { source, target_dir }
 *   POST /api/world/delete  { path, recursive? }
 *   GET  /api/world/changes?since=<ts>
 *   GET  /api/world/entity/<id>
 *   POST /api/world/sync                  （后端可能尚未注册）
 *   GET  /api/world/file?path=<rel_path>   （后端可能尚未注册）
 */

const API_BASE = '/api'
const TIMEOUT = 20000

async function request(path, { method = 'GET', body } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method,
      signal: controller.signal,
      ...(body
        ? {
            headers: {
              'Content-Type': 'application/json',
              Accept: 'application/json',
            },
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
    return {
      ok: true,
      status: response.status,
      notReady: false,
      data: payload || {},
      error: null,
    }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error(`[API ERROR] ${path}`, error)
    }
    return { ok: false, status: 0, notReady: false, data: null, error }
  } finally {
    clearTimeout(timer)
  }
}

export function fetchWorldTree() {
  return request('/world/tree')
}

export function createWorldDir(dirPath) {
  return request('/world/mkdir', { method: 'POST', body: { path: dirPath } })
}

export function moveWorldNode(source, targetDir) {
  return request('/world/move', {
    method: 'POST',
    body: { source, target_dir: targetDir },
  })
}

export function deleteWorldNode(path, recursive = false) {
  return request('/world/delete', {
    method: 'POST',
    body: { path, recursive },
  })
}

export function fetchWorldChanges(since) {
  const params = new URLSearchParams({ since: String(since) })
  return request(`/world/changes?${params.toString()}`)
}

export function fetchWorldEntity(entityId) {
  return request(`/world/entity/${encodeURIComponent(entityId)}`)
}

/** 同步本地最新修改；后端未注册时返回 notReady，前端只提示、不伪造成功。 */
export function syncWorld() {
  return request('/world/sync', { method: 'POST', body: {} })
}

/**
 * 按世界树相对路径读取原始 Markdown。
 * 该路由当前可能不存在（404/405）；调用方必须按 notReady 处理。
 */
export function fetchWorldFileMarkdown(filePath) {
  const params = new URLSearchParams({ path: String(filePath || '') })
  return request(`/world/file?${params.toString()}`)
}
