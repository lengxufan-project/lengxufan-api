import { useState } from 'react'
import { fetchEntities, fetchNovelOutline } from '@/api/codexApi'
import { fetchV2State } from '@/api/v2ChatApi'
import { useIdentityStore } from '@/features/Profile/stores/useIdentityStore'
import {
  buildCodexHtml,
  buildCodexMarkdown,
  codexFilename,
  downloadBlob,
} from '../utils/codexExportFormat'

const PAGE_SIZE = 200
const MAX_PAGES = 5

async function fetchAll(type) {
  const items = []
  let total
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const result = await fetchEntities({
      type,
      limit: PAGE_SIZE,
      offset: items.length,
    })
    if (!result.ok) throw new Error(result.error || `档案列表读取失败（${result.status}）`)
    const payload = result.data || {}
    const pageItems = Array.isArray(payload.items) ? payload.items : []
    items.push(...pageItems)
    total = payload.total ?? items.length
    if (!pageItems.length || items.length >= total) break
  }
  return items
}

/**
 * 一键导出设定集：并发拉取全量实体 + 可选大纲，再生成 Markdown / HTML。
 * 视图只调用本 hook；网络请求都经由 api 层。
 */
export default function useCodexExport() {
  const userId = useIdentityStore((state) => state.userId)
  const [state, setState] = useState({
    status: 'idle',
    count: 0,
    error: null,
  })

  const run = async (format) => {
    setState({ status: 'loading', count: 0, error: null })
    try {
      const allItems = await fetchAll('all')
      const characters = allItems.filter((item) => item.entity_type === 'character')
      const factions = allItems.filter((item) => item.entity_type === 'faction')

      const cognitionResults = await Promise.allSettled(
        characters.map((item) => fetchV2State(item.entity_id, userId)),
      )
      const cognitionMap = {}
      cognitionResults.forEach((result, index) => {
        const entity = characters[index]
        if (result.status === 'fulfilled' && result.value.ok) {
          cognitionMap[entity.entity_id] = result.value.data?.cognition || null
        }
      })

      const outlineResult = await fetchNovelOutline()
      const outline = outlineResult.ok ? outlineResult.data : null
      const payload = { characters, factions, cognitionMap, outline }

      if (format === 'html') {
        downloadBlob(
          buildCodexHtml(payload),
          codexFilename('html'),
          'text/html;charset=utf-8',
        )
      } else {
        downloadBlob(
          buildCodexMarkdown(payload),
          codexFilename('md'),
          'text/markdown;charset=utf-8',
        )
      }

      setState({ status: 'ready', count: allItems.length, error: null })
      return { ok: true, count: allItems.length }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : '导出失败，请稍后重试'
      setState({ status: 'error', count: 0, error: message })
      return { ok: false, error: message }
    }
  }

  return {
    ...state,
    exportMarkdown: () => run('md'),
    exportHtml: () => run('html'),
    reset: () => setState({ status: 'idle', count: 0, error: null }),
  }
}
