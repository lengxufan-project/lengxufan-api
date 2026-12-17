import { useEffect, useState } from 'react'
import { fetchEntityMarkdown } from '@/api/codexApi'

/** 反向链接扫描上限：避免一次对话式打开就打出上百个请求。 */
const SCAN_CAP = 16

function escapeRegExp(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function snippetOf(markdown, name) {
  const pattern = new RegExp(`\\[\\[\\s*${escapeRegExp(name)}(?:\\s*\\|)?`, 'i')
  const lines = String(markdown).split(/\r?\n/)
  for (const line of lines) {
    if (!pattern.test(line)) continue
    const text = line.trim()
    return text.length > 90 ? `${text.slice(0, 90)}…` : text
  }
  return ''
}

/**
 * 反向链接：基于当前已加载实体集合（最多 SCAN_CAP 篇）扫描 `[[名称]]`。
 * 只调用既有 GET /api/v2/entities/<id>/markdown，不新增端点、不伪造数据。
 */
export default function useBacklinks(entity, items) {
  const [state, setState] = useState({
    status: 'idle',
    entries: [],
    scanned: 0,
    total: 0,
  })

  const entityId = entity?.entity_id
  const entityName = entity?.name
  const itemsKey = (items || []).map((item) => item.entity_id).join('|')

  useEffect(() => {
    let cancelled = false

    if (!entityId || !entityName) {
      // 同样放进微任务，避免在 effect 内同步 setState
      Promise.resolve().then(() => {
        if (!cancelled) setState({ status: 'idle', entries: [], scanned: 0, total: 0 })
      })
      return () => {
        cancelled = true
      }
    }
    const candidates = (items || [])
      .filter((item) => item.entity_id !== entityId && item.name)
      .slice(0, SCAN_CAP)

    // 放进微任务里，避免在 effect 内同步 setState（react-hooks/set-state-in-effect）
    Promise.resolve().then(async () => {
      if (cancelled) return
      setState({
        status: candidates.length ? 'loading' : 'ready',
        entries: [],
        scanned: 0,
        total: (items || []).length,
      })

      const rows = await Promise.all(
        candidates.map(async (item) => {
          const result = await fetchEntityMarkdown(item.entity_id)
          if (!result.ok || typeof result.data !== 'string') return null
          const snippet = snippetOf(result.data, entityName)
          if (!snippet) return null
          return { id: item.entity_id, name: item.name, snippet }
        }),
      )
      if (cancelled) return
      setState({
        status: 'ready',
        entries: rows.filter(Boolean),
        scanned: candidates.length,
        total: (items || []).length,
      })
    })

    return () => {
      cancelled = true
    }
    // itemsKey 用于避免 items 数组身份变化造成的重复扫描
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entityId, entityName, itemsKey])

  return state
}
