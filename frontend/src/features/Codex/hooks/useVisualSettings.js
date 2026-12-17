import { useCallback, useEffect, useState } from 'react'
import { fetchEntities } from '@/api/codexApi'

export const VISUAL_FIELDS = [
  { key: 'scenery_description', label: '场景' },
  { key: 'clothing_description', label: '服装' },
  { key: 'item_description', label: '物品' },
]

export function readVisual(attributes, key) {
  const value = attributes?.[key]
  return typeof value === 'string' ? value.trim() : ''
}

/** 视觉设定数据源：一次拉全部实体（公开视图），不做额外数据层。 */
export default function useVisualSettings() {
  const [items, setItems] = useState([])
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setStatus('loading')
    setError(null)
    const result = await fetchEntities({ type: 'all', limit: 200 })
    if (!result.ok) {
      setStatus('error')
      setError(result.error || `HTTP ${result.status}`)
      return
    }
    setItems(Array.isArray(result.data?.items) ? result.data.items : [])
    setStatus('ready')
  }, [])

  useEffect(() => {
    Promise.resolve().then(load)
  }, [load])

  return { items, status, error, reload: load }
}
