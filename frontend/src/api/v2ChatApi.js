import { AUTO_REPLIES } from '@mock/chatData'
import { normalizeV2ChatResponse } from './v2ChatContract'

/**
 * /api/v2/chat 请求层。
 *
 * 后端契约（以 routes/chat_v2_routes.py + orchestrator.handle_chat 为准）：
 *   - 仅支持一次性 JSON 响应，没有 v2 SSE / chunk 路由；
 *   - 请求体：message（必填）、char_id、user_id、session_id、thread_id、location；
 *   - 免登录，不要求 Bearer；
 *   - 完整性/隔离异常统一 500「内部流水线异常」，不存在流式中断语义。
 *
 * 因此这里只实现非流式路径；中断/超时用 AbortController 控制，失败由调用方降级。
 */

const API_BASE = '/api'
const DEFAULT_TIMEOUT = 90000

/**
 * 发送一条消息到 /api/v2/chat。
 *
 * 返回：
 *   { ok, reply, data, raw, aborted, timedOut, error }
 * 该函数不会抛异常；调用方根据 ok 决定是否使用本地 Mock 兜底。
 */
export async function sendChatV2(
  message,
  {
    charId = 'lengxufan',
    userId,
    sessionId,
    threadId,
    location,
    signal,
    timeoutMs = DEFAULT_TIMEOUT,
  } = {},
) {
  const text = String(message ?? '').trim()
  if (!text) {
    return { ok: false, reply: '', data: null, error: new Error('message 不能为空') }
  }

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  const abortFromCaller = () => controller.abort()
  if (signal) {
    if (signal.aborted) controller.abort()
    else signal.addEventListener('abort', abortFromCaller, { once: true })
  }

  let httpStatus = null
  try {
    const response = await fetch(`${API_BASE}/v2/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        message: text,
        char_id: charId,
        ...(userId ? { user_id: userId } : {}),
        ...(sessionId ? { session_id: sessionId } : {}),
        ...(threadId ? { thread_id: threadId } : {}),
        ...(location ? { location } : {}),
      }),
      signal: controller.signal,
    })

    if (!response.ok) {
      httpStatus = response.status
      const body = await response.text()
      let detail = `HTTP ${response.status}`
      try {
        const parsed = body ? JSON.parse(body) : null
        if (parsed && parsed.error) detail = parsed.error
      } catch {
        if (body) detail = body.slice(0, 160)
      }
      throw new Error(`/api/v2/chat 请求失败：${detail}`)
    }

    const body = await response.text()
    let payload
    try {
      payload = body ? JSON.parse(body) : null
    } catch {
      throw new Error(`/api/v2/chat 返回的不是合法 JSON：${body.slice(0, 160)}`)
    }

    const data = normalizeV2ChatResponse(payload)
    if (!data.reply) throw new Error('/api/v2/chat 未返回 reply')

    return {
      ok: true,
      status: response.status,
      reply: data.reply,
      data,
      raw: payload,
      aborted: false,
      timedOut: false,
      error: null,
    }
  } catch (error) {
    const isAbort = error.name === 'AbortError'
    const timedOut = isAbort && !signal?.aborted
    if (!signal?.aborted) {
      console.error(
        `[API ERROR] POST /api/v2/chat 失败，聊天将回退到本地 Mock 回复${
          isAbort ? '（请求已中断/超时）' : ''
        }。`,
        error,
      )
    }
    const abortedByCaller = isAbort && Boolean(signal?.aborted)
    // 连不上 / 超时：由 API 层直接返回 data/mock 兜底回复，调用方不再自造内容。
    const fallback = abortedByCaller
      ? null
      : AUTO_REPLIES[Math.floor(Math.random() * AUTO_REPLIES.length)]
    return {
      ok: false,
      status: httpStatus,
      reply: fallback?.text || '',
      fallbackAction: fallback?.action || '',
      data: null,
      raw: null,
      aborted: abortedByCaller,
      timedOut,
      fallback: Boolean(fallback),
      error,
    }
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', abortFromCaller)
  }
}

/** sendV2Chat 只是既有 sendChatV2 的薄封装，不另建请求入口。 */
export const sendV2Chat = sendChatV2

/** 只读状态快照：与 chat 同属一个 api 层，实现在 v2StateApi（拆分以控制文件长度）。 */
export { fetchV2State } from './v2StateApi'
