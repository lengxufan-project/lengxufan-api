import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

/**
 * 双身份「视角切换」。
 *
 * 明确边界：这是界面分级，不是安全边界。任何用户都可以直接调用接口；
 * UI 文案只说“视角切换”，不使用“受保护 / 需要破解 / 加密”等措辞。
 * role 持久化到 localStorage，默认 player；旧版本的 user 会在迁移时归一为 player。
 */
export const useUserStore = create(
  persist(
    (set, get) => ({
      role: 'player',
      name: '观察者',
      faction: '未接入',
      credits: 0,
      reputation: 0,
      // 已解锁的 Codex entity_id；为空时不做额外条目锁定。
      unlocked: [],

      setRole: (role) =>
        set({ role: role === 'admin' ? 'admin' : 'player' }),
      toggleRole: () =>
        set({ role: get().role === 'admin' ? 'player' : 'admin' }),
      setIdentity: (payload) => set((state) => ({ ...state, ...payload })),
      unlock: (entityId) =>
        set((state) => ({
          unlocked: state.unlocked.includes(entityId)
            ? state.unlocked
            : [...state.unlocked, entityId],
        })),
    }),
    {
      name: 'lengxufan-user-role',
      version: 2,
      storage: createJSONStorage(() => localStorage),
      migrate: (persisted) => ({
        ...persisted,
        role: persisted?.role === 'admin' ? 'admin' : 'player',
      }),
      // 只持久化视角，其余身份数据由后续真实来源填充。
      partialize: (state) => ({ role: state.role, unlocked: state.unlocked }),
    },
  ),
)
