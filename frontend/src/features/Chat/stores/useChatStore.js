import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'
import { chatData } from '@mock/chatData'
import { mergeMessages, mergeTraceData } from '../utils/chatMerge'

/**
 * 心智推演中台 —— Chat 功能状态机
 *
 * 视图 currentView：'chat' | 'history' | 'trace' | 'annotate'
 *   chat     纯净聊天界面（默认）
 *   history  轮次记录页
 *   trace    某一轮对话的深度溯源（AI 思考链路 + 用户意图标注）
 *   annotate 双击用户气泡后的全屏意图批注视图
 *
 * activeTurnId：当前被溯源/批注的那一轮 ID
 * annotateMsgId：当前正在批注的轮次 ID
 * messages    ：对话流
 * traceData   ：按 turnId 索引的溯源数据（含 user_intent）
 * lastView    ：进入 trace/annotate 前的视图，供“返回”跳回原处
 * activeProfile：人物档案抽屉 null | 'ai' | 'user'
 *
 * status：'idle' | 'loading' | 'ready' | 'fallback'
 * dataSource：'api' | 'mock'
 *
 * 持久化：messages / traceData / stateSnapshot / dataSource 写入 localStorage。
 * 页面刷新时先由 persist 同步恢复缓存（立即可见），随后 initialize()
 * 再请求 /api/state，把后端最新状态合并进来。
 */

const STORAGE_KEY = 'lengxufan-chat-store'

export const useChatStore = create(
  persist(
    (set, get) => ({
      currentView: 'chat',
      activeTurnId: null,
      messages: chatData.messages,
      traceData: chatData.traceData,
      lastView: 'chat',

      // 人物档案抽屉：null | 'ai' | 'user'
      activeProfile: null,
      // 当前批注的轮次 ID
      annotateMsgId: null,

      // 系统透视右侧抽屉（瞬时状态，不持久化）
      insightOpen: false,
      insightTurnId: null,

      // 后端连接状态与最近一次快照
      status: 'idle',
      dataSource: 'mock',
      stateSnapshot: null,
      apiError: null,
      initialized: false,

      /**
       * 应用启动时调用一次。
       *
       * V1 fetchInitialData 已剥离：后端 /api/state 路由已归档（state_routes），
       * 不再请求后端。persist 会先用 localStorage 缓存完成 hydration，
       * 这里只标记初始化完成，不再覆盖已恢复的状态。
       */
      initialize: () => {
        const { initialized } = get()
        if (initialized) return
        set({ status: 'ready', initialized: true })
      },

      // 每次对话完成后的最新快照，用于下一轮的 delta 对比
      applyStateSnapshot: (snapshot) => set({ stateSnapshot: snapshot }),

      setView: (view) => set({ currentView: view }),

      // 打开 / 关闭人物档案抽屉
      setProfile: (role) => set({ activeProfile: role }),

      // 打开系统透视抽屉；turnId 为空时抽屉消费 useV2ChatStore 最新一轮
      openInsight: (turnId = null) =>
        set({ insightOpen: true, insightTurnId: turnId }),
      closeInsight: () => set({ insightOpen: false }),

      // 点击 AI 气泡 / 历史轮次：记录 turnId 并切到溯源视图（记住来处）
      openTrace: (turnId, fromView = 'chat') =>
        set({ activeTurnId: turnId, currentView: 'trace', lastView: fromView }),

      // 双击用户气泡：进入全屏意图批注视图
      openAnnotate: (turnId) =>
        set({
          annotateMsgId: turnId,
          activeTurnId: turnId,
          currentView: 'annotate',
          lastView: 'chat',
        }),

      // 溯源/批注页“返回”：回到进入之前的视图
      back: () =>
        set((s) => ({
          currentView: s.lastView || 'chat',
          activeTurnId: null,
          annotateMsgId: null,
        })),

      // 追加一条消息（用户 / AI 气泡共用）—— persist 会自动落盘
      // 入口防御：message.text 必须是 string，否则记录 error 并降级为空字符串，
      // 避免 [object Object] 这类脏数据被持久化到 localStorage。
      addMessage: (message) => {
        const safeText =
          typeof message?.text === 'string'
            ? message.text
            : (() => {
                console.error('[useChatStore.addMessage] message.text 非字符串，已降级为空。role=', message?.role, 'type=', typeof message?.text)
                return ''
              })()
        const sanitized = { ...message, text: safeText }
        // 用户气泡渲染前置断言，便于开发时第一时间发现脏数据
        if (typeof window !== 'undefined') {
          console.assert(
            typeof sanitized.text === 'string',
            '[addMessage] 最终 text 不是 string！',
            sanitized,
          )
        }
        set((s) => ({ messages: [...s.messages, sanitized] }))
      },

      // 为新增轮次写入对应的溯源数据—— persist 会自动落盘
      setTrace: (turnId, trace) =>
        set((s) => ({ traceData: { ...s.traceData, [turnId]: trace } })),

      // 更新某一轮对话的用户意图标注（双击气泡批注 / 溯源页编辑 → 全链路展示）
      // intent 为结构化对象 { surface, motive, inference }
      updateUserIntent: (turnId, intent) =>
        set((s) => ({
          traceData: {
            ...s.traceData,
            [turnId]: { ...(s.traceData[turnId] || {}), user_intent: intent },
          },
        })),
    }),
    {
      name: STORAGE_KEY,
      version: 1,
      storage: createJSONStorage(() => localStorage),

      // 只持久化业务数据；视图、抽屉、loading/initialized 等瞬时状态不落盘，
      // 否则刷新后会卡在 loading 或重新弹出档案抽屉。
      partialize: (state) => ({
        messages: state.messages,
        traceData: state.traceData,
        dataSource: state.dataSource,
        stateSnapshot: state.stateSnapshot,
      }),
    },
  ),
)
