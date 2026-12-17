import { HSC_CHARACTERS } from '@mock/hscData'
import { normalizeV2State } from './v2ChatContract'

/** 后端连不上时用 data/mock 角色表拼一份结构完整的兜底快照。 */
function buildMockState(charId, userId) {
  const character =
    HSC_CHARACTERS.find((item) => item.id === charId) || HSC_CHARACTERS[0]
  return normalizeV2State({
    version: 'mock',
    char_id: character.id,
    user_id: userId || 'local-user',
    character: {
      entity_id: `character:${character.id}`,
      entity_type: 'character',
      name: character.name,
      public_attributes: {
        code: character.code,
        tier: character.tier,
        role: character.role,
      },
    },
    user: {
      entity_id: `user:${userId || 'local-user'}`,
      entity_type: 'user',
      name: '陆银',
      public_attributes: {},
    },
    cognition_snapshot: {
      subject_id: `character:${character.id}`,
      active_beliefs: [],
      misconceptions: [],
      private_note_count: 0,
    },
    recent_events: [],
    scene_state: {
      location: character.role || '307室',
      narrative_time: '23:52',
      tick: 0,
      mainline_status: 'idle',
      mainline_turns: 0,
    },
  })
}

/**
 * /api/v2/state 只读快照请求层（与 v2ChatApi 同属一个 api 层，单独拆分避免单文件超 200 行）。
 *
 * 后端契约：GET /api/v2/state?char_id=&user_id=&session_id=&thread_id=
 *   - 纯只读，不推进场景钟，不写事件；
 *   - user_id 不存在时返回 404，且不会自动建号。
 */

const API_BASE = '/api'
const STATE_TIMEOUT = 15000

/**
 * 拉取只读状态快照。
 *
 * 返回：
 *   { ok, notFound, status, data, raw, error }
 * 404 单独标记 notFound 且不打印错误日志，由调用方引导到初始化流程，
 * 而不是显示红色异常。
 */
export async function fetchV2State(
  charId = 'lengxufan',
  userId,
  {
    sessionId,
    threadId,
    signal,
    timeoutMs = STATE_TIMEOUT,
  } = {},
) {
  const params = new URLSearchParams()
  if (charId) params.set('char_id', charId)
  if (userId) params.set('user_id', userId)
  if (sessionId) params.set('session_id', sessionId)
  if (threadId) params.set('thread_id', threadId)

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  const abortFromCaller = () => controller.abort()
  if (signal) {
    if (signal.aborted) controller.abort()
    else signal.addEventListener('abort', abortFromCaller, { once: true })
  }

  try {
    const response = await fetch(`${API_BASE}/v2/state?${params.toString()}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    })

    if (response.status === 404) {
      return {
        ok: false,
        notFound: true,
        status: 404,
        data: null,
        raw: null,
        error: null,
      }
    }

    if (!response.ok) {
      const body = await response.text()
      throw new Error(
        `/api/v2/state 请求失败：HTTP ${response.status} ${body.slice(0, 120)}`,
      )
    }

    const body = await response.text()
    const payload = body ? JSON.parse(body) : null
    return {
      ok: true,
      notFound: false,
      status: response.status,
      data: normalizeV2State(payload),
      raw: payload,
      error: null,
    }
  } catch (error) {
    if (!signal?.aborted) {
      console.error(
        '[API ERROR] GET /api/v2/state 失败，状态条将保留本地待发参数。',
        error,
      )
    }
    const abortedByCaller = Boolean(signal?.aborted)
    // 连不上 / 超时：API 层直接给 data/mock 兜底快照，页面永远不因空数据卡死。
    return {
      ok: false,
      notFound: false,
      status: 0,
      data: abortedByCaller ? null : buildMockState(charId, userId),
      raw: null,
      fallback: !abortedByCaller,
      error,
    }
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', abortFromCaller)
  }
}
