import { create } from 'zustand'
import { fetchGraphEntities, fetchGraphRelations } from '@/api/graphApi'

/**
 * 关系图数据源。实体失败 → 整体 error；关系失败 → 仍展示实体，附提示。
 */
export const useGraphStore = create((set, get) => ({
  entities: [],
  relations: [],
  status: 'idle',
  error: null,
  relationWarning: null,

  async load() {
    if (get().status === 'loading') return
    set({ status: 'loading', error: null, relationWarning: null })
    const [entitiesRes, relationsRes] = await Promise.all([
      fetchGraphEntities({ limit: 200 }),
      fetchGraphRelations({ limit: 200 }),
    ])

    if (!entitiesRes.ok) {
      set({
        status: 'error',
        error: entitiesRes.error || `HTTP ${entitiesRes.status}`,
      })
      return
    }

    const items = entitiesRes.data?.items
    set({
      entities: Array.isArray(items) ? items : [],
      relations: relationsRes.ok && Array.isArray(relationsRes.data?.items)
        ? relationsRes.data.items
        : [],
      status: 'ready',
      relationWarning: relationsRes.ok
        ? null
        : `关系接口未就绪（${relationsRes.error || `HTTP ${relationsRes.status}`}）`,
    })
  },

  /** 生成实体后由其他模块调用，重新拉取实体与关系。 */
  async refresh() {
    set({ status: 'idle' })
    await get().load()
  },
}))
