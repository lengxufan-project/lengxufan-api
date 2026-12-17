import { useRef, useState } from 'react'
import { parseImportBatch } from '@/api/importApi'
import { buildBatches, countOf } from '../utils/importBatches'

/**
 * 导入执行器：顺序发送批次、累计结果、可中止；单批失败只记录，不中断整轮。
 */
export default function useImportRun() {
  const [phase, setPhase] = useState('idle')
  const [progress, setProgress] = useState({ batch: 0, total: 0 })
  const [result, setResult] = useState(null)
  const [aborted, setAborted] = useState(false)
  const controllerRef = useRef(null)

  const reset = () => {
    setPhase('idle')
    setResult(null)
    setAborted(false)
    setProgress({ batch: 0, total: 0 })
  }

  const abort = () => controllerRef.current?.abort()

  const run = async (files, ignored) => {
    const { batches, skipped } = buildBatches(files)
    const skippedAll = [...skipped]
    if (ignored > 0) {
      skippedAll.push({
        name: '被忽略的文件',
        reason: `非 md/markdown/txt 共 ${ignored} 个`,
      })
    }

    setPhase('running')
    setAborted(false)
    setProgress({ batch: 0, total: batches.length })
    controllerRef.current = new AbortController()

    let entities = 0
    let relations = 0
    let parseMode = ''
    const issues = []
    const batchFailures = []

    for (let index = 0; index < batches.length; index += 1) {
      if (controllerRef.current.signal.aborted) break
      setProgress({ batch: index + 1, total: batches.length })
      const response = await parseImportBatch(batches[index], {
        signal: controllerRef.current.signal,
      })
      if (!response.ok) {
        const names = batches[index].map((file) => file.name).join('、')
        batchFailures.push(`${names}：${response.error || `HTTP ${response.status}`}`)
        continue
      }
      const payload = response.data || {}
      entities += countOf(payload.imported?.entities, payload.items?.entities)
      relations += countOf(payload.imported?.relations, payload.items?.relations)
      if (payload.parse_mode) parseMode = payload.parse_mode
      if (Array.isArray(payload.skipped)) skippedAll.push(...payload.skipped)
      if (Array.isArray(payload.issues)) issues.push(...payload.issues)
    }

    setAborted(controllerRef.current.signal.aborted)
    setResult({
      entities,
      relations,
      skipped: skippedAll,
      issues,
      parseMode: parseMode || 'rule',
      batchFailures,
    })
    setPhase('done')
  }

  return { phase, progress, result, aborted, run, abort, reset }
}
