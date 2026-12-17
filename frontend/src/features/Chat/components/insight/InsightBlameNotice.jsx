import { TriangleAlert } from 'lucide-react'

/**
 * AI 推责 / 甩锅提示。
 * 后端字段命中时标注“后端字段”；否则明确标注“本地启发式，非后端口径”。
 */
export default function InsightBlameNotice({ blame }) {
  if (!blame?.flagged) return null

  const fromBackend = blame.source === 'backend_field'

  return (
    <div className="mt-1.5 rounded-sm border border-amber-400/30 bg-amber-500/[0.06] px-2 py-1">
      <p className="flex items-center gap-1 font-mono text-[7px] tracking-[0.08em] text-amber-200/85">
        <TriangleAlert size={8} strokeWidth={1.7} />
        疑似推责 / 甩锅 · {blame.sourceLabel}
      </p>
      <p className="mt-0.5 font-mono text-[6px] leading-relaxed text-amber-200/45">
        命中：{blame.signals.join('；')}。
        {fromBackend ? '来源为后端显式字段。' : '本地关键字启发式，非后端口径。'}
      </p>
    </div>
  )
}
