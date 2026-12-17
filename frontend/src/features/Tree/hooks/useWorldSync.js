import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchWorldChanges, syncWorld } from '@/api/worldTreeApi'

export const POLL_MS = 5000

/**
 * 三方同步状态：可选 5 秒轮询 /api/world/changes，默认关闭。
 * 立即同步走 POST /api/world/sync；该路由可能尚未注册，
 * 404/405 时只标记 notReady 并回调上层提示，不伪造成功。
 */

function countChanges(data) {
  if (!data || typeof data !== 'object') return null
  for (const key of ['changed_count', 'changedCount', 'total', 'count']) {
    if (typeof data[key] === 'number') return data[key]
  }
  let total = 0
  let found = false
  for (const key of ['changed', 'added', 'updated', 'removed', 'files']) {
    if (Array.isArray(data[key])) {
      total += data[key].length
      found = true
    }
  }
  return found ? total : null
}
export default function useWorldSync(onSynced) {
  const [autoDetect, setAutoDetect] = useState(false)
  const [status, setStatus] = useState('synced')
  const [changedCount, setChangedCount] = useState(0)
  const [syncing, setSyncing] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const sinceRef = useRef(null)

  const poll = useCallback(async () => {
    const response = await fetchWorldChanges(sinceRef.current)
    if (!response.ok) {
      setStatus('error')
      setError(response.error || `HTTP ${response.status}`)
      return
    }
    sinceRef.current = Math.floor(Date.now() / 1000)
    const files = response.data?.files
    const count = Array.isArray(files) ? files.length : 0
    setChangedCount(count)
    setStatus(count > 0 ? 'changed' : 'synced')
  }, [])

  useEffect(() => {
    if (!autoDetect) return undefined
    sinceRef.current = Math.floor(Date.now() / 1000)
    const timer = setInterval(poll, POLL_MS)
    return () => clearInterval(timer)
  }, [autoDetect, poll])

  const toggleAuto = (next) => {
    sinceRef.current = Math.floor(Date.now() / 1000)
    setAutoDetect(next)
    setStatus('synced')
    setChangedCount(0)
    setError(null)
  }

  const sync = async () => {
    setSyncing(true)
    setError(null)
    const response = await syncWorld()
    setSyncing(false)
    if (!response.ok) {
      if (response.notReady) {
        setStatus('notReady')
        setResult(null)
        setChangedCount(0)
        setError('同步能力待后端上线')
        await onSynced?.({ ok: false, notReady: true, error: '同步能力待后端上线' })
        return
      }
      const message = response.error?.message || response.error || `HTTP ${response.status}`
      setStatus('error')
      setError(message)
      await onSynced?.({ ok: false, notReady: false, error: message })
      return
    }
    const data = response.data || {}
    const nextChanged = countChanges(data)
    setResult(data)
    setStatus('synced')
    setChangedCount(0)
    sinceRef.current = Math.floor(Date.now() / 1000)
    await onSynced?.({ ok: true, notReady: false, changedCount: nextChanged, data })
  }

  return {
    autoDetect,
    toggleAuto,
    status,
    changedCount,
    syncing,
    result,
    error,
    sync,
  }
}
