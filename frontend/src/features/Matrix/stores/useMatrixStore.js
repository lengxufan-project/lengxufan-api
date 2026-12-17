import { create } from 'zustand'
import { composeMatrix, generateFromMatrix } from '@/api/matrixApi'
import { createWorldDir, moveWorldNode } from '@/api/worldTreeApi'
import { useGraphStore } from '@/features/Graph/stores/useGraphStore'
import { useTreeStore } from '@/features/Tree/stores/useTreeStore'

const emptyBatch = { running: false, total: 0, done: 0, current: '', failures: [], aborted: false }

function hintOf(payload) {
  return payload?.parent_hint || payload?.entity?.parent_hint || payload?.folder_hint || ''
}

function markdownPathOf(payload) {
  return payload?.entity?.markdown_path || payload?.markdown_path || ''
}

/**
 * 理念矩阵数据层：组合矩阵 / 生成实体 / 保留多版本结果。
 * 不写聊天事件链，也不在前端伪造实体或关系。
 */
export const useMatrixStore = create((set, get) => ({
  cells: [],
  cellCount: 0,
  composing: false,
  composeError: null,

  generating: false,
  generateError: null,
  versions: [],

  batch: emptyBatch,

  compose: async (dimensions) => {
    set({ composing: true, composeError: null })
    const result = await composeMatrix(dimensions)
    if (!result.ok) {
      set({
        composing: false,
        composeError: result.error || `组合失败（HTTP ${result.status}）`,
        cells: [],
        cellCount: 0,
      })
      return result
    }
    const payload = result.data || {}
    set({
      composing: false,
      cells: Array.isArray(payload.cells) ? payload.cells : [],
      cellCount: payload.cell_count ?? 0,
    })
    return result
  },

  generate: async ({ slices, entityType = 'character', seed, dryRun = false, tensionKey }) => {
    set({ generating: true, generateError: null })
    const result = await generateFromMatrix({
      slices,
      entityType,
      seed,
      dryRun,
      tensionKey,
    })
    if (!result.ok) {
      set({ generating: false, generateError: result.error || `生成失败（HTTP ${result.status}）` })
      return result
    }
    const payload = result.data || {}
    set((state) => ({
      generating: false,
      versions: [
        { key: `${payload.seed ?? 'seed'}-${Date.now()}`, payload, slices, entityType, dryRun },
        ...state.versions,
      ],
    }))
    // 非预览才可能落库；刷新复用 graphApi 的实体/关系数据。
    if (!dryRun) {
      try {
        await useGraphStore.getState().refresh()
      } catch {
        // 关系图刷新失败不影响生成结果展示
      }
    }
    return result
  },

  batchAborted: false,
  abortBatch: () => set({ batchAborted: true }),
  resetBatch: () => set({ batch: emptyBatch, batchAborted: false }),

  /** 批量生成勾选格子：逐条失败不中断，parent_hint 自动建目录并归档。 */
  generateBatch: async ({ cells, entityType = 'character' }) => {
    if (get().batch.running) return
    set({
      batch: { ...emptyBatch, running: true, total: cells.length },
      batchAborted: false,
    })
    const folders = new Set()
    for (let index = 0; index < cells.length; index += 1) {
      if (get().batchAborted) {
        set((state) => ({ batch: { ...state.batch, aborted: true } }))
        break
      }
      const cell = cells[index]
      set((state) => ({ batch: { ...state.batch, current: cell.title || cell.key || `#${index + 1}` } }))
      const result = await generateFromMatrix({
        slices: cell.slices || [],
        entityType,
        dryRun: false,
        tensionKey: cell.tension_key,
      })
      if (!result.ok) {
        const label = cell.title || cell.key || `#${index + 1}`
        set((state) => ({
          batch: {
            ...state.batch,
            failures: [...state.batch.failures, `${label}：${result.error || `HTTP ${result.status}`}`],
          },
        }))
        continue
      }
      const payload = result.data || {}
      set((state) => ({
        versions: [
          {
            key: `${payload.seed ?? 'seed'}-${Date.now()}-${index}`,
            payload,
            slices: cell.slices || [],
            entityType,
            dryRun: false,
          },
          ...state.versions,
        ],
        batch: { ...state.batch, done: state.batch.done + 1 },
      }))

      const hint = hintOf(payload)
      const markdownPath = markdownPathOf(payload)
      if (hint && markdownPath) {
        if (!folders.has(hint)) {
          folders.add(hint)
          await createWorldDir(hint)
        }
        const moved = await moveWorldNode(markdownPath, hint)
        if (!moved.ok) {
          set((state) => ({
            batch: {
              ...state.batch,
              failures: [
                ...state.batch.failures,
                `${cell.title || index}：已生成但归档到 ${hint} 失败（${moved.error || `HTTP ${moved.status}`}）`,
              ],
            },
          }))
        }
      }
    }
    set((state) => ({ batch: { ...state.batch, running: false, current: '' } }))
    try {
      await useTreeStore.getState().load()
      await useGraphStore.getState().refresh()
    } catch {
      // 刷新失败不影响已落盘结果
    }
  },

  resetVersions: () => set({ versions: [], generateError: null }),
}))
