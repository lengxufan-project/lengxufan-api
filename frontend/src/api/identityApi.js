/**
 * 身份初始化请求层：POST /api/v2/identity。
 *
 * 后端在同一接口内幂等创建/更新 user 实体，并返回后续 /api/v2/chat
 * 与 /api/v2/state 应使用的 char_id、user_entity_id。
 * 这里不抛异常，调用方根据 ok 决定是否走本地兜底。
 */

const API_BASE = '/api'
const TIMEOUT = 20000

export async function initV2Identity({
  userId,
  charId = 'lengxufan',
  name,
  identity = '',
  persona = '',
  tags = null,
  timeoutMs = TIMEOUT,
}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)

  let httpStatus = null
  try {
    const response = await fetch(`${API_BASE}/v2/identity`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        user_id: userId,
        char_id: charId,
        name,
        identity,
        persona,
        tags,
      }),
      signal: controller.signal,
    })
    httpStatus = response.status

    const body = await response.text()
    let payload = null
    try {
      payload = body ? JSON.parse(body) : null
    } catch {
      payload = null
    }

    if (!response.ok) {
      const detail =
        payload && payload.error
          ? String(payload.error)
          : `HTTP ${response.status}`
      return {
        ok: false,
        status: response.status,
        code: payload?.code || null,
        availableCharIds: payload?.available_char_ids || [],
        data: null,
        raw: payload,
        error: new Error(detail),
      }
    }

    return {
      ok: true,
      status: response.status,
      code: null,
      availableCharIds: [],
      data: payload,
      raw: payload,
      error: null,
    }
  } catch (error) {
    if (error.name !== 'AbortError') {
      console.error('[API ERROR] POST /api/v2/identity 失败', error)
    }
    return {
      ok: false,
      status: httpStatus,
      code: null,
      availableCharIds: [],
      data: null,
      raw: null,
      error,
    }
  } finally {
    clearTimeout(timer)
  }
}
