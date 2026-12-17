import { FlaskConical, RefreshCw } from 'lucide-react'

const PARSE_LABELS = { llm: '模型', rule: '规则', template: '模板' }

function attributeRows(entity) {
  const attributes = entity?.public_attributes
  if (!attributes || typeof attributes !== 'object') return []
  return Object.entries(attributes).filter(([, value]) => {
    return value === null || ['string', 'number', 'boolean'].includes(typeof value)
  })
}

/** 生成结果卡：名称、原型、属性、故事、冲突理由、seed、预览/写入标记、重掷。 */
export default function MatrixResultCard({ version, onReroll, onOpenGraph, busy }) {
  const payload = version.payload || {}
  const entity = payload.entity || {}
  const story = payload.story || null
  const rows = attributeRows(entity)
  const isPreview = version.dryRun

  return (
    <article className="rounded-sm border border-white/[0.09] bg-white/[0.02] p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate text-[13px] text-white/90">{entity.name || '未命名实体'}</h3>
          <p className="mt-0.5 font-mono text-[9px] text-white/35">
            原型：{payload.archetype?.label || '未标注'} ·{' '}
            {PARSE_LABELS[payload.parse_mode] || payload.parse_mode || '未知'}
          </p>
        </div>
        <span
          className={`shrink-0 rounded-sm border px-1.5 py-[2px] font-mono text-[8px] ${
            isPreview
              ? 'border-amber-300/30 text-amber-200/70'
              : 'border-emerald-300/30 text-emerald-200/70'
          }`}
        >
          {isPreview ? '预览 · 未落库' : '已写入'}
        </span>
      </div>

      {rows.length > 0 ? (
        <dl className="mt-2 divide-y divide-white/[0.05] rounded-sm border border-white/[0.06]">
          {rows.map(([key, value]) => (
            <div key={key} className="flex items-start justify-between gap-3 px-2 py-1">
              <dt className="font-mono text-[9px] text-white/25">{key}</dt>
              <dd className="text-right text-[10px] text-white/60">{String(value)}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="mt-2 text-[10px] text-white/30">无公开属性</p>
      )}

      <div className="mt-2 space-y-1">
        {story ? (
          <>
            <p className="text-[10px] leading-relaxed text-white/55">{story.summary}</p>
            <p className="text-[10px] leading-relaxed text-rose-200/60">
              冲突理由：{story.conflict_reason || '无原因记录'}
            </p>
          </>
        ) : (
          <p className="text-[10px] text-white/30">本次未生成故事摘要</p>
        )}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        <span className="font-mono text-[9px] text-white/30">
          seed: {payload.seed ?? '—'}
        </span>
        <button
          type="button"
          disabled={busy}
          onClick={() => onReroll(version)}
          className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-[3px] text-[9px] text-white/60 hover:border-white/30 disabled:opacity-40"
        >
          <RefreshCw size={9} strokeWidth={1.8} />
          重掷
        </button>
        <button
          type="button"
          onClick={onOpenGraph}
          className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/25 px-2 py-[3px] text-[9px] text-cyan-200/70"
        >
          <FlaskConical size={9} strokeWidth={1.8} />
          去看关系图
        </button>
      </div>

      <p className="mt-1.5 text-[9px] leading-relaxed text-white/30">
        重掷会新建一个实体，不会覆盖上一个；多个版本会并排保留。
      </p>
    </article>
  )
}
