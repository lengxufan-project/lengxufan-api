import { AlertTriangle, ArrowRight, FileWarning } from 'lucide-react'

function Count({ label, value }) {
  return (
    <div className="rounded-sm border border-white/[0.08] px-3 py-2">
      <p className="font-mono text-[8px] tracking-[0.12em] text-white/30">{label}</p>
      <p className="mt-0.5 text-lg font-medium text-white">{value}</p>
    </div>
  )
}

/** 导入结果页：计数 / 跳过原因 / issues / 解析模式。 */
export default function ImportResult({
  result,
  onOpenGraph,
  onOpenCodex,
}) {
  const skipped = result.skipped || []
  const issues = result.issues || []
  const failures = result.batchFailures || []
  const mode = result.parseMode === 'llm' ? '模型（LLM）' : result.parseMode === 'rule' ? '规则' : '未知'

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Count label="已接入实体" value={result.entities} />
        <Count label="已接入关系" value={result.relations} />
        <Count label="解析模式" value={mode} />
        <Count label="跳过 / 失败" value={skipped.length + failures.length} />
      </div>

      <p className="rounded-sm border border-emerald-300/20 bg-emerald-400/5 px-3 py-2 text-[11px] text-emerald-100/75">
        已写入世界数据库，你的 Markdown 源文件未被修改。
      </p>

      {failures.length > 0 && (
        <div className="rounded-sm border border-red-400/25 bg-red-500/5 px-3 py-2">
          <p className="flex items-center gap-1 text-[10px] text-red-200/80">
            <FileWarning size={11} strokeWidth={1.8} />
            整批失败文件（已继续后续批次）
          </p>
          <ul className="mt-1 space-y-0.5">
            {failures.map((item) => (
              <li key={item} className="text-[10px] text-white/50">
                {item}
              </li>
            ))}
          </ul>
        </div>
      )}

      {skipped.length > 0 && (
        <div className="rounded-sm border border-amber-300/20 bg-amber-400/5 px-3 py-2">
          <p className="text-[10px] text-amber-200/75">跳过原因</p>
          <ul className="mt-1 space-y-0.5">
            {skipped.map((item, index) => (
              <li key={`${item.name}-${index}`} className="text-[10px] text-white/50">
                {item.name || '未命名文件'}：{item.reason || '未说明原因'}
              </li>
            ))}
          </ul>
        </div>
      )}

      {issues.length > 0 && (
        <div className="rounded-sm border border-white/10 px-3 py-2">
          <p className="flex items-center gap-1 text-[10px] text-white/55">
            <AlertTriangle size={11} strokeWidth={1.8} />
            解析问题（{issues.length}）
          </p>
          <ul className="mt-1 space-y-0.5">
            {issues.map((issue, index) => (
              <li key={index} className="text-[10px] leading-relaxed text-white/45">
                {typeof issue === 'string'
                  ? issue
                  : `${issue.file || issue.name || '—'}：${issue.reason || issue.message || '—'}`}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        <button
          type="button"
          onClick={onOpenCodex}
          className="rounded-sm border border-white/12 px-3 py-1.5 text-[11px] text-white/65 hover:border-white/30"
        >
          去档案库
        </button>
        <button
          type="button"
          onClick={onOpenGraph}
          className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1.5 text-[11px] text-cyan-100"
        >
          去看关系图
          <ArrowRight size={11} strokeWidth={1.8} />
        </button>
      </div>
    </div>
  )
}
