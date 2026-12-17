import { create } from 'zustand'

/**
 * 当前对话角色。
 *
 * 选角（TerminalSelectView）与关系图（NodeDetail）都把完整人物对象写进这里，
 * 聊天壳与发送逻辑只读该 store，不再假设角色永远是冷旭帆。
 */

/** 把不同来源的人物对象收敛成聊天可用的最小结构。 */
export function normalizeActiveCharacter(input) {
  if (!input) return null

  const rawId = String(input.id || input.entityId || input.charId || '').trim()
  // 关系图实体 ID 形如 character:lengxufan，聊天接口只接受裸 char_id。
  const charId = rawId.includes(':') ? rawId.split(':').pop() : rawId
  if (!charId) return null

  return {
    ...input,
    id: charId,
    entityId: input.entityId || rawId,
    name: input.name || input.label || charId,
  }
}

export const useActiveCharacter = create((set) => ({
  character: null,
  setCharacter: (character) => set({ character: normalizeActiveCharacter(character) }),
  clearCharacter: () => set({ character: null }),
}))
