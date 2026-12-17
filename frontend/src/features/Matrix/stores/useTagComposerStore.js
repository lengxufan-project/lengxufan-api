import { create } from 'zustand'
import { composeMatrix, generateFromMatrix } from '@/api/matrixApi'
import { createWorldDir, moveWorldNode } from '@/api/worldTreeApi'
import { useGraphStore } from '@/features/Graph/stores/useGraphStore'
import { useTreeStore } from '@/features/Tree/stores/useTreeStore'
import { normalizeDimensions } from '../utils/matrixDefaults'
import {
  EMPTY_SELECTION,
  buildDimensions,
  readCustomOptions,
  selectedTotal,
  writeCustomOptions,
} from '../utils/tagPools'

/**
 * 穿搭式组合器：勾选标签 → compose 交叉组合 → 取首个组合生成实体。
 * 不做本地乐观写入；结果以接口返回为准。
 */
export const useTagComposerStore = create((set, get) => ({
  selection: EMPTY_SELECTION,
  custom: readCustomOptions(),
  entityType: 'faction',
  busy: false,
  error: null,
  results: [],
  comboCount: 0,

  toggle: (groupKey, option) =>
    set((state) => {
      const current = state.selection[groupKey] || []
      const next = current.includes(option)
        ? current.filter((item) => item !== option)
        : [...current, option]
      return { selection: { ...state.selection, [groupKey]: next } }
    }),

  addOption: (groupKey, value) => {
    const name = String(value || '').trim()
    if (!name) return
    const custom = get().custom
    const extras = custom[groupKey] || []
    if (extras.includes(name)) return
    const next = { ...custom, [groupKey]: [...extras, name] }
    writeCustomOptions(next)
    set({ custom: next })
  },

  removeOption: (groupKey, value) => {
    const custom = get().custom
    const next = {
      ...custom,
      [groupKey]: (custom[groupKey] || []).filter((item) => item !== value),
    }
    writeCustomOptions(next)
    set((state) => ({
      custom: next,
      selection: {
        ...state.selection,
        [groupKey]: (state.selection[groupKey] || []).filter((item) => item !== value),
      },
    }))
  },

  setEntityType: (entityType) => set({ entityType }),

  composeAndGenerate: async ({ seed } = {}) => {
    const { selection, entityType } = get()
    if (selectedTotal(selection) === 0) {
      set({ error: '至少从一个组里选一项' })
      return
    }
    set({ busy: true, error: null })
    const dimensions = normalizeDimensions(buildDimensions(selection))
    const composed = await composeMatrix(dimensions)
    if (!composed.ok) {
      set({
        busy: false,
        error: composed.error || `组合失败（HTTP ${composed.status}）`,
      })
      return
    }
    const cells = composed.data?.cells || []
    if (!cells.length) {
      set({ busy: false, error: '当前勾选未形成有效组合' })
      return
    }
    const cell = cells[0]
    const generated = await generateFromMatrix({
      slices: cell.slices || [],
      entityType,
      seed,
      dryRun: false,
      tensionKey: cell.tension_key,
    })
    if (!generated.ok) {
      set({
        busy: false,
        error: generated.error || `生成失败（HTTP ${generated.status}）`,
      })
      return
    }
    const payload = generated.data || {}
    // 按 parent_hint 自动归属到对应文件夹（如 [走私] → [犯罪]）
    const hint = payload.parent_hint || payload.entity?.parent_hint
    const markdownPath = payload.entity?.markdown_path || payload.markdown_path
    let archiveError = null
    if (hint && markdownPath) {
      await createWorldDir(hint)
      const moved = await moveWorldNode(markdownPath, hint)
      if (!moved.ok) archiveError = `已生成但归档到 ${hint} 失败：${moved.error || `HTTP ${moved.status}`}`
    }

    set((state) => ({
      busy: false,
      error: archiveError,
      comboCount: cells.length,
      results: [
        {
          key: `${payload.seed ?? 'seed'}-${Date.now()}`,
          payload,
          slices: cell.slices || [],
          entityType,
        },
        ...state.results,
      ],
    }))
    try {
      await useTreeStore.getState().load()
      await useGraphStore.getState().refresh()
    } catch {
      // 刷新失败不影响结果展示
    }
  },

  reroll: () =>
    get().composeAndGenerate({ seed: Math.floor(Date.now() / 1000) }),
}))
