import { create } from 'zustand'
import { evaluateRules, fetchWorldEvents } from '@/api/codexApi'

/**
 * 世界事件流数据层。
 *
 * 与聊天事件链独立：这里消费 /api/world/events 与 /api/rules/evaluate，
 * 不写 useV2ChatStore，也不伪造事件。
 */
export const useWorldEventsStore = create((set, get) => ({
  items: [],
  total: 0,
  loading: false,
  evaluating: false,
  error: null,
  lastEvaluation: null,

  loadEvents: async () => {
    set({ loading: true, error: null })
    const result = await fetchWorldEvents({ limit: 20 })
    if (!result.ok) {
      set({ loading: false, error: result.error || '事件流读取失败' })
      return result
    }
    const payload = result.data || {}
    set({
      loading: false,
      items: Array.isArray(payload.items) ? payload.items : [],
      total: payload.total ?? 0,
    })
    return result
  },

  evaluate: async () => {
    set({ evaluating: true, error: null, lastEvaluation: null })
    const result = await evaluateRules()
    if (!result.ok) {
      set({ evaluating: false, error: result.error || '规则推演失败' })
      return result
    }
    const payload = result.data || {}
    set({ evaluating: false, lastEvaluation: payload })
    await get().loadEvents()
    return result
  },
}))
