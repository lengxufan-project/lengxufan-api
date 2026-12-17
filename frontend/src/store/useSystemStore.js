import { create } from 'zustand'
import { playerData } from '@mock/playerData'

/**
 * 全局系统状态
 *
 * auxiliaryEnabled 统一驱动：
 * - ChatView 顶栏的【SYSTEM ASSIST】微型开关
 * - BattleHUD 侦测面板与 MessageList 意图解析提示
 *
 * 大厅（HubHUD）已不再使用此状态，避免同一开关在多处出现。
 *
 * 默认值来自 playerData.systems，当前没有真实接口时始终是本地兜底；
 * 真实接口接入后，只需在启动阶段调用 setAuxiliaryEnabled 同步服务端状态即可。
 */
export const useSystemStore = create((set) => ({
  auxiliaryEnabled: playerData?.systems?.auxiliaryEnabled ?? false,

  setAuxiliaryEnabled: (enabled) => set({ auxiliaryEnabled: Boolean(enabled) }),

  toggleAuxiliary: () =>
    set((state) => ({ auxiliaryEnabled: !state.auxiliaryEnabled })),
}))
