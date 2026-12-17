import { useRef, useState } from 'react'
import { AUTO_REPLIES } from '@mock/chatData'
import { sendChatV2 } from '@/api/v2ChatApi'
import { useChatStore } from '../stores/useChatStore'
import { useV2ChatStore } from '../stores/useV2ChatStore'
import { useV2StateStore } from '../stores/useV2StateStore'
import { useActiveCharacter } from '../stores/useActiveCharacter'
import { useIdentityStore } from '../../Profile/stores/useIdentityStore'
import { markTypewriter } from './typewriterSession'

function currentTime() {
  return new Date().toTimeString().slice(0, 5)
}

/**
 * 用 v2 归一化数据生成消息动作说明。
 * v2 没有 emotion/relationship，改用认知置信度与场景信息。
 */
function describeV2Action(data) {
  if (!data) return ''
  const parts = []
  const top = data.cognition?.activeBeliefs?.[0]
  if (top) {
    const label =
      top.predicate === 'identity_claim' ? '身份自称' : top.predicate || '认知'
    parts.push(`认知 · ${label} ${Math.round(top.confidence * 100)}%`)
  }
  if (data.scene?.location) parts.push(`场景 · ${data.scene.location}`)
  return parts.join(' / ')
}

/**
 * 把 /api/v2/chat 的归一化响应拼成 /api/v2/state 同形快照。
 *
 * 事实差异：后端 v2 chat 响应并没有顶层 state 字段（只有 character / user /
 * events / cognition / scene 等），所以这里按 state 的结构组装，
 * 再写入 useV2StateStore，保证透视面板读的是本轮之后的数据。
 */
function snapshotFromChat(data) {
  if (!data) return null
  return {
    version: data.version,
    charId: data.meta?.charId || '',
    userId: data.meta?.userId || '',
    sessionId: data.meta?.sessionId || '',
    character: toBackendCharacter(data.character),
    user: data.user,
    cognition: data.cognition,
    recentEvents: data.events?.list ?? [],
    scene: data.scene,
  }
}

/**
 * 快照统一使用后端真实字段 `public_attributes`。
 * v2ChatApi 的响应会先被归一成 camelCase，这里在写入快照前转回后端命名，
 * 避免快照里同时存在两套字段。
 */
function toBackendCharacter(character) {
  if (!character) return character
  const next = { ...character }
  const publicAttributes = next.public_attributes || next.publicAttributes || {}
  delete next.publicAttributes
  next.public_attributes = publicAttributes
  return next
}

/**
 * 发送消息逻辑：输入/typing 状态 + v2 非流式请求 + 本地降级。
 * 与 ChatView 的渲染和事件分发完全分离。
 *
 * V1 溯源已剥离：trace 的生成与写入由 V2 模块（useV2ChatStore）负责，
 * 不再依赖 chatApi.buildTraceFromState 或 mock.buildTurnTrace。
 */
export default function useChatSender(messages) {
  const addMessage = useChatStore((s) => s.addMessage)
  const recordV2Turn = useV2ChatStore((s) => s.recordTurn)
  const recordV2Error = useV2ChatStore((s) => s.recordError)
  const userId = useIdentityStore((s) => s.userId)
  const identityCharId = useIdentityStore((s) => s.charId)
  const identityName = useIdentityStore((s) => s.name)
  const activeCharacter = useActiveCharacter((s) => s.character)
  // 玩家点谁就聊谁：优先选中角色的 ID，未选角时退回身份档案。
  const charId = activeCharacter?.id || identityCharId || 'lengxufan'
  const characterName = activeCharacter?.name || '冷旭帆'
  const pendingLocation = useV2StateStore((s) => s.pendingLocation)
  const clearPendingLocation = useV2StateStore((s) => s.clearPendingLocation)
  const applyStateSnapshot = useV2StateStore((s) => s.applySnapshot)
  const loadV2State = useV2StateStore((s) => s.loadState)

  const [input, setInput] = useState('')
  const [typing, setTyping] = useState(false)
  const [streamText, setStreamText] = useState('')
  // 全息 Toast：v2 请求失败时短暂亮起「信号丢失」，3 秒后本地 Mock 回复接管
  const [signalLost, setSignalLost] = useState(false)
  const replyCounter = useRef(0)

  const send = async (overrideText) => {
    const rawInput = overrideText ?? input
    // 用户消息 text 必须是字符串；任何非原始 string（对象/数组/NaN）都算脏数据
    // 记录 console.error 并回退为空字符串，避免 [object Object] 进入 store。
    let text
    if (typeof rawInput === 'string') {
      text = rawInput.trim()
    } else {
      console.error('[useChatSender] 收到非字符串用户输入，已降级为空字符串。type=', typeof rawInput, 'value=', rawInput)
      text = ''
    }
    if (!text || typing) return

    // 依据当前已有轮次数生成新 turnId（初始已有 turn-1/2/3）
    const turnNo = new Set(messages.map((message) => message.turnId)).size + 1
    const turnId = `turn-${turnNo}`

    addMessage({
      id: `m${Date.now()}`,
      turnId,
      role: 'user',
      name: identityName || '陆银',
      text, // 已被上面三重防御保证是 trim 过的原始字符串
      time: currentTime(),
    })
    setInput('')
    setTyping(true)
    setStreamText('')

    const controller = new AbortController()
    // v2 只有一次性完整响应，无 SSE；streamText 保持为空，仅由 typing 状态兜底
    const result = await sendChatV2(text, {
      charId,
      userId,
      // 移动菜单只更新本地待发参数，真正的 location 在这里随下一轮发送。
      location: pendingLocation || undefined,
      signal: controller.signal,
    })

    // 待发地点只消费一次；无论成功失败都清除，避免重复带到后续轮次。
    if (pendingLocation) clearPendingLocation()

    const replyTime = currentTime()

    // 用户主动中断：不再补一条 Mock 回复，直接结束本轮
    if (result.aborted) {
      setTyping(false)
      setStreamText('')
      return
    }

    if (result.ok && result.reply) {
      if (result.data) {
        recordV2Turn(turnId, result.data)

        // 本轮响应立即成为右侧透视面板的最新快照；
        // 后端 v2 chat 没有顶层 state，因此按 state 结构组装后写入。
        applyStateSnapshot(snapshotFromChat(result.data))
      }

      // 再异步拉一次 /api/v2/state 对齐服务端权威快照（读取当前选中角色）。
      loadV2State({ charId, userId })

      const aiId = `m${Date.now() + 1}`
      // 仅在聊天视图落消息时登记"可吐字"资格；失败降级与历史恢复都不登记。
      if (useChatStore.getState().currentView === 'chat') markTypewriter(aiId)

      addMessage({
        id: aiId,
        turnId,
        role: 'ai',
        characterId: charId,
        name: characterName,
        text: result.reply,
        action: describeV2Action(result.data),
        time: replyTime,
      })
    } else {
      // 后端未启动 / 请求失败：先亮起「信号丢失」全息 Toast，
      // 3 秒后由本地 Mock 回复接管，绝不把用户卡在 typing 态。
      recordV2Error(
        turnId,
        result.error instanceof Error ? result.error.message : 'v2 chat 请求失败',
      )
      setSignalLost(true)
      // API 层已返回 data/mock 兜底回复；只有它缺失时才再用本地内置回复。
      const apiFallback = result.reply
        ? {
            text: result.reply,
            action: result.fallbackAction || '本地推演 · 离线兜底',
          }
        : null
      const reply =
        apiFallback || AUTO_REPLIES[replyCounter.current % AUTO_REPLIES.length]
      replyCounter.current += 1
      await new Promise((resolve) => setTimeout(resolve, 3000))

      addMessage({
        id: `m${Date.now() + 1}`,
        turnId,
        role: 'ai',
        characterId: charId,
        name: characterName,
        text: reply.text,
        action: reply.action,
        time: replyTime,
      })
      setSignalLost(false)
    }

    setTyping(false)
    setStreamText('')
  }

  return { input, setInput, typing, streamText, signalLost, send }
}
