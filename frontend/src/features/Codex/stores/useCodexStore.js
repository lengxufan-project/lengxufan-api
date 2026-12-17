import { create } from 'zustand'
import {
  createEntity,
  fetchEntities,
  fetchEntityMarkdown,
  updateEntity,
} from '@/api/codexApi'
import { fetchV2State } from '@/api/v2ChatApi'
import { useIdentityStore } from '@/features/Profile/stores/useIdentityStore'

/**
 * 设定集数据层：列表 / 正文 / 只读 state 补充摘要。
 * 视图只读 store，不直接 fetch。
 */
const DEFAULT_USER_ID = 'demo'

function unwrapEntity(payload) {
  if (!payload || typeof payload !== 'object') return null
  return payload.entity || payload.item || payload
}

export const useCodexStore = create((set, get) => ({
  activeType: 'character',
  query: '',
  items: [],
  total: 0,
  listLoading: false,
  listError: null,

  selected: null,
  markdown: '',
  markdownLoading: false,
  markdownError: null,
  supplement: null,
  supplementError: null,

  setType: (type) => {
    set({ activeType: type, selected: null, markdown: '', supplement: null })
    if (type === 'character' || type === 'faction') get().loadList(type)
  },
  setQuery: (query) => set({ query }),

  loadList: async (type = get().activeType, limit = 50) => {
    set({ listLoading: true, listError: null })
    const result = await fetchEntities({ type, q: get().query, limit })
    if (!result.ok) {
      set({
        listLoading: false,
        listError: result.error || '档案列表读取失败',
        items: [],
        total: 0,
      })
      return result
    }
    const payload = result.data || {}
    set({
      listLoading: false,
      listError: null,
      items: Array.isArray(payload.items) ? payload.items : [],
      total: payload.total ?? 0,
    })
    return result
  },

  selectEntity: async (entity) => {
    if (!entity) return
    set({
      selected: entity,
      markdown: '',
      markdownError: null,
      markdownLoading: true,
      supplement: null,
      supplementError: null,
    })

    const userId = useIdentityStore.getState().userId || DEFAULT_USER_ID
    const [markdownResult, stateResult] = await Promise.all([
      fetchEntityMarkdown(entity.entity_id),
      fetchV2State(entity.entity_id, userId),
    ])

    if (get().selected?.entity_id !== entity.entity_id) return

    set({
      markdownLoading: false,
      markdown:
        markdownResult.ok && typeof markdownResult.data === 'string'
          ? markdownResult.data
          : '',
      markdownError: markdownResult.ok
        ? null
        : markdownResult.error || '档案正文读取失败',
      supplement: stateResult.ok ? stateResult.data : null,
      supplementError: stateResult.ok
        ? null
        : stateResult.notFound
          ? null // 该实体没有对应 user/state 时静默降级
          : stateResult.error?.message || '补充摘要不可用',
    })
  },

  createEntity: async ({ name, entityType, publicAttributes, createFaction = false }) => {
    const result = await createEntity({ name, entityType, publicAttributes, createFaction })
    if (result.ok) {
      const entity = unwrapEntity(result.data)
      await get().loadList(entityType === 'faction' ? 'faction' : 'character')
      if (entity?.entity_id) get().selectEntity(entity)
    }
    return result
  },

  updateEntity: async (entityId, publicAttributes) => {
    const result = await updateEntity(entityId, publicAttributes)
    if (result.ok) {
      await get().loadList()
      const entity = unwrapEntity(result.data)
      if (entity?.entity_id) get().selectEntity(entity)
    }
    return result
  },
}))
