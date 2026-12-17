import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

/**
 * /api/v2/chat 归一化结果的可消费状态。
 *
 * records 以「对话轮次 turnId」为键，值为 v2ChatContract 归一化后的稳定结构：
 *   events（initiator / eventTime / recordTime）、cognition（confidence）、
 *   secrets（secret_blocked -> guardTriggered、trace.secret_guard -> guardHits，
 *   以及 hasSecrets / privateNoteCount / contractDrift）、scene、
 *   recalledMemories、trace 等。
 *
 * 后续“系统透视面板”直接读取 useV2ChatRecord(turnId) 或 useLatestV2ChatRecord()，
 * 不需要再理解后端 snake_case 字段。
 */

const STORAGE_KEY = 'lengxufan-v2-chat-store'

export const useV2ChatStore = create(
  persist(
    (set) => ({
      records: {},
      latestTurnId: null,
      lastError: null,

      recordTurn: (turnId, record) => {
        if (!turnId || !record) return
        set((state) => ({
          records: { ...state.records, [turnId]: record },
          latestTurnId: turnId,
          lastError: null,
        }))
      },

      recordError: (turnId, message) =>
        set({ lastError: { turnId, message, at: Date.now() } }),

      clear: () => set({ records: {}, latestTurnId: null, lastError: null }),
    }),
    {
      name: STORAGE_KEY,
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        records: state.records,
        latestTurnId: state.latestTurnId,
      }),
    },
  ),
)

/** 读取某一轮的 v2 归一化数据；未命中返回 null。 */
export function useV2ChatRecord(turnId) {
  return useV2ChatStore((state) =>
    turnId ? state.records[turnId] ?? null : null,
  )
}

/** 读取最近一轮的 v2 归一化数据；尚未对话时返回 null。 */
export function useLatestV2ChatRecord() {
  return useV2ChatStore((state) =>
    state.latestTurnId ? state.records[state.latestTurnId] ?? null : null,
  )
}
