import { useState } from 'react'
import { AlertTriangle, ArrowRight, Check, Loader2 } from 'lucide-react'
import { describeImportResult, importPathFromServer } from '@/api/importApi'

/**
 * 数据接入 · 绝对路径输入。
 *
 * 明确边界：
 * - 前端不打开任何本地文件 / 文件夹选择器（无 input[type=file]、无 webkitdirectory）；
 * - 路径只作为文本提交给后端 /api/import/from_path，由后端按绝对路径读取；
 * - 后端没有该路由时，界面显示明确失败原因，不伪造“接入成功”。
 */
export default function ImportDropzone({ onResult, disabled = false }) {
  const [path, setPath] = useState('')
  const [phase, setPhase] = useState('idle')
  const [message, setMessage] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    const target = path.trim()
    if (!target || disabled || phase === 'running') return

    setPhase('running')
    setMessage('')
    const result = await importPathFromServer(target)
    if (!result.ok) {
      setPhase('error')
      setMessage(result.error || '后端未响应')
      return
    }

    setPhase('done')
    setMessage(`接入完成：${describeImportResult(result.data)}`)
    onResult?.(result.data || {})
  }

  return (
    <form onSubmit={submit} className="rounded-sm border border-cyan-300/15 bg-cyan-400/[0.02] p-3">
      <p className="font-mono text-[8px] tracking-[0.18em] text-cyan-200/50">
        PATH INGEST // 绝对路径读取
      </p>
      <p className="mt-1 text-[10px] leading-relaxed text-white/40">
        仅管理员可用。前端不读取本地文件，只提交绝对路径给后端
        <span className="font-mono text-cyan-200/60"> /api/import/from_path</span>。
      </p>

      <div className="mt-2 flex items-center gap-2">
        <input
          value={path}
          onChange={(event) => {
            setPath(event.target.value)
            if (phase !== 'running') setPhase('idle')
          }}
          placeholder="例如 D:/World_Data/设定库"
          disabled={disabled || phase === 'running'}
          className="min-w-0 flex-1 rounded-sm border border-white/12 bg-transparent px-2.5 py-1.5 font-mono text-[11px] text-white/80 placeholder:text-white/22 focus:border-cyan-300/40 focus:outline-none disabled:opacity-40"
        />
        <button
          type="submit"
          disabled={!path.trim() || disabled || phase === 'running'}
          className="inline-flex items-center gap-1.5 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1.5 font-mono text-[10px] tracking-[0.14em] text-cyan-100 disabled:opacity-40"
        >
          {phase === 'running' ? (
            <Loader2 size={11} strokeWidth={1.8} className="animate-spin" />
          ) : (
            <ArrowRight size={11} strokeWidth={1.8} />
          )}
          数据接入
        </button>
      </div>

      {message && (
        <p
          className={`mt-2 flex items-start gap-1.5 rounded-sm border px-2 py-1.5 text-[10px] leading-relaxed ${
            phase === 'error'
              ? 'border-amber-300/30 bg-amber-400/[0.04] text-amber-100/70'
              : 'border-cyan-300/20 bg-cyan-400/[0.04] text-cyan-100/70'
          }`}
        >
          {phase === 'error' ? (
            <AlertTriangle size={11} strokeWidth={1.8} className="mt-[1px] shrink-0" />
          ) : (
            <Check size={11} strokeWidth={1.8} className="mt-[1px] shrink-0" />
          )}
          {message}
        </p>
      )}
    </form>
  )
}
