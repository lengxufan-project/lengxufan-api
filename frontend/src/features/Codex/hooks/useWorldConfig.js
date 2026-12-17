import { useCallback, useEffect, useState } from 'react'
import {
  fetchWorldConfig,
  rescanWorld,
  saveWorldConfig,
} from '@/api/worldConfigApi'

/** 世界目录：配置读取 / 保存 / 一键同步。目录本身是后端配置项，不走浏览器选择器。 */
export default function useWorldConfig() {
  const [config, setConfig] = useState(null)
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState(null)

  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState(null)

  const [rescanning, setRescanning] = useState(false)
  const [scanResult, setScanResult] = useState(null)
  const [scanError, setScanError] = useState(null)

  const load = useCallback(async () => {
    setStatus('loading')
    setError(null)
    const result = await fetchWorldConfig()
    if (!result.ok) {
      setStatus('error')
      setError(result.error || `HTTP ${result.status}`)
      return
    }
    setConfig(result.data || {})
    setStatus('ready')
  }, [])

  useEffect(() => {
    Promise.resolve().then(load)
  }, [load])

  const save = async (worldDir) => {
    setSaving(true)
    setSaveError(null)
    const result = await saveWorldConfig(worldDir)
    setSaving(false)
    if (!result.ok) {
      setSaveError(
        result.invalidPath
          ? `路径无效：${result.error}`
          : result.error || `HTTP ${result.status}`,
      )
      return false
    }
    setConfig(result.data || {})
    return true
  }

  const scan = async (full) => {
    setRescanning(true)
    setScanError(null)
    setScanResult(null)
    const result = await rescanWorld(full)
    setRescanning(false)
    if (!result.ok) {
      setScanError(result.error || `HTTP ${result.status}`)
      return
    }
    setScanResult(result.data || {})
  }

  return {
    config,
    status,
    error,
    reload: load,
    saving,
    saveError,
    save,
    rescanning,
    scanResult,
    scanError,
    scan,
  }
}
