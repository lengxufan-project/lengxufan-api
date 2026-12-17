import { create } from 'zustand'
import { fetchV2State } from '@/api/v2ChatApi'
import { useIdentityStore } from '../../Profile/stores/useIdentityStore'
import { useActiveCharacter } from './useActiveCharacter'

/**
 * /api/v2/state 只读快照的前端状态。
 *
 * 视图不直接 fetch：顶栏状态条与透视抽屉都通过本 store 读取。
 * 404 表示角色或用户实体尚未建立（新用户），按 notFound 静默处理并引导初始化，
 * 不作为红色错误；身份初始化成功后由发送流程刷新。
 * char_id 与 user_id 统一取自 useIdentityStore，避免前端硬编码造成口径分裂。
 */
const DEFAULT_CHAR_ID = 'lengxufan'
const DEFAULT_USER_ID = 'demo'

export const useV2StateStore = create((set, get) => ({
  snapshot: null,
  status: 'idle', // idle | loading | ready | fallback | notready | error
  notFound: false,
  error: null,
  // 移动菜单选中的地点：只更新本地待发参数，由下一轮发送流程消费。
  pendingLocation: null,

  /**
   * 写入一份指定快照。
   * 发送流程在 /api/v2/chat 成功后立即调用，让透视面板读到本轮之后的数据，
   * 而不是等到初始化时那一次 /api/v2/state。
   */
  applySnapshot: (snapshot) => {
    if (!snapshot) return
    set({ snapshot, status: 'ready', notFound: false, error: null })
  },

  loadState: async (options = {}) => {
    if (get().status === 'loading') return
    set({ status: 'loading' })

    const identity = useIdentityStore.getState()
    const active = useActiveCharacter.getState().character
    const userId = options.userId || identity.userId || DEFAULT_USER_ID
    // 角色 ID 优先取玩家真实选中的角色，避免永远读取初始化角色。
    const charId =
      options.charId || active?.id || identity.charId || DEFAULT_CHAR_ID
    const result = await fetchV2State(charId, userId)

    if (result.ok) {
      set({
        snapshot: result.data,
        status: 'ready',
        notFound: false,
        error: null,
      })
      return
    }

    if (result.notFound) {
      set({ snapshot: null, status: 'notready', notFound: true, error: null })
      return
    }

    // 接口连不上：保留本轮刚写入的真实快照；没有时才用 data/mock 兜底。
    if (result.fallback && result.data) {
      set({
        snapshot: get().snapshot || result.data,
        status: 'fallback',
        notFound: false,
        error:
          result.error instanceof Error
            ? result.error.message
            : '已切换本地兜底快照',
      })
      return
    }

    set({
      status: 'error',
      notFound: false,
      error:
        result.error instanceof Error
          ? result.error.message
          : '状态快照暂不可用',
    })
  },

  setPendingLocation: (location) =>
    set({ pendingLocation: String(location || '').trim() || null }),

  clearPendingLocation: () => set({ pendingLocation: null }),

  reset: () =>
    set({
      snapshot: null,
      status: 'idle',
      notFound: false,
      error: null,
      pendingLocation: null,
    }),
}))
