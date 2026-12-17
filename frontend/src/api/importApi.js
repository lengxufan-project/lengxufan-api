/**
 * 导入中心请求层。
 * POST /api/import/parse_text { files:[{name,content}], use_llm? }
 * 限额：单请求 ≤10 文件、单文件 ≤20000 字符、总 ≤200000 字符（超限 413）。
 */

const API_BASE = '/api'
const TIMEOUT = 120000

/**
 * 按绝对路径读取（仅管理员）。
 * POST /api/import/from_path { path }
 * 404/405 → 路由不存在；403 → 路径不在允许范围内；其余状态原样返回，不伪造成功。
 */
export async function importPathFromServer(path) {
  try {
    const response = await fetch(`${API_BASE}/import/from_path`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ path }),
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
      const missingRoute = response.status === 404 || response.status === 405
      const forbidden = response.status === 403
      const detail =
        typeof payload === 'object' && payload
          ? payload.message || payload.error || JSON.stringify(payload)
          : String(payload || '')
      return {
        ok: false,
        status: response.status,
        missingRoute,
        forbidden,
        route: '/api/import/from_path',
        data: null,
        error: missingRoute
          ? `路由不存在：/api/import/from_path（HTTP ${response.status}）`
          : forbidden
            ? '该路径不在允许范围内'
            : detail || `HTTP ${response.status}`,
      }
    }
    return { ok: true, status: response.status, data: payload || {}, error: null }
  } catch (error) {
    console.error('[API ERROR] POST /api/import/from_path', error)
    return {
      ok: false,
      status: 0,
      missingRoute: false,
      forbidden: false,
      route: '/api/import/from_path',
      data: null,
      error:
        '无法连接后端；该能力依赖 /api/import/from_path（未确认存在），未做任何伪造写入。',
    }
  }
}

function numberOrDash(value) {
  return typeof value === 'number' ? String(value) : '—'
}

/** 把后端返回的四个计数字段转成统一的中文摘要（缺失字段显示 —，不补 0）。 */
export function describeImportResult(data) {
  const payload = data && typeof data === 'object' ? data : {}
  return [
    `新增 ${numberOrDash(payload.imported)}`,
    `跳过非文本 ${numberOrDash(payload.skipped_non_text)}`,
    `截断 ${numberOrDash(payload.truncated)}`,
    `实体总数 ${numberOrDash(payload.entities_total)}`,
  ].join(' · ')
}

export async function parseImportBatch(files, { useLlm = false, signal } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT)
  const abortFromCaller = () => controller.abort()
  if (signal) {
    if (signal.aborted) controller.abort()
    else signal.addEventListener('abort', abortFromCaller, { once: true })
  }

  try {
    const response = await fetch(`${API_BASE}/import/parse_text`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ files, use_llm: useLlm }),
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
        tooLarge: response.status === 413,
        data: null,
        error: detail || `HTTP ${response.status}`,
      }
    }
    return { ok: true, status: response.status, data: payload || {}, error: null }
  } catch (error) {
    if (!error?.name?.includes('Abort')) {
      console.error('[API ERROR] POST /api/import/parse_text', error)
    }
    return { ok: false, status: 0, tooLarge: false, data: null, error }
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', abortFromCaller)
  }
}
