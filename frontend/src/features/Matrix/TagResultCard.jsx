import { RefreshCw } from 'lucide-react'

const VISUAL_FIELDS = [
  ['scenery_description', '场景'],
  ['clothing_description', '服装'],
  ['item_description', '物品'],
]

function read(attributes, key) {
  const value = attributes?.[key]
  return typeof value === 'string' ? value.trim() : ''
}

/** 穿搭组合器结果卡：名称、描述、视觉三字段、seed、重掷。 */
export default function TagResultCard({ result, busy, onReroll, onOpenGraph }) {
  const payload = result.payload || {}
  const entity = payload.entity || {}
  const attributes = entity.public_attributes || {}
  const description =
    read(attributes, 'description') || payload.story?.summary || '未生成描述'

  return (
    <article className="rounded-sm border border-white/[0.09] bg-white/[0.02] p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate text-[13px] text-white/90">
            {entity.name || '未命名实体'}
          </h3>
          <p className="mt-0.5 font-mono text-[9px] text-white/35">
            {result.entityType === 'faction' ? '势力' : '角色'} · 已写入世界目录
          </p>
        </div>
        <span className="shrink-0 rounded-sm border border-emerald-300/30 px-1.5 py-[2px] font-mono text-[8px] text-emerald-200/70">
          已写入
        </span>
      </div>

      <p className="mt-2 text-[10px] leading-relaxed text-white/60">{description}</p>

      <dl className="mt-2 divide-y divide-white/[0.05] rounded-sm border border-white/[0.06]">
        {VISUAL_FIELDS.map(([key, label]) => {
          const value = read(attributes, key)
          return (
            <div key={key} className="flex items-start justify-between gap-3 px-2 py-1">
              <dt className="font-mono text-[9px] text-white/25">{label}</dt>
              <dd className={`text-right text-[10px] ${value ? 'text-white/60' : 'text-white/25'}`}>
                {value || '未设置'}
              </dd>
            </div>
          )
        })}
      </dl>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        <span className="font-mono text-[9px] text-white/30">
          seed: {payload.seed ?? '—'}
        </span>
        <button
          type="button"
          disabled={busy}
          onClick={onReroll}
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
          去看关系图
        </button>
      </div>
    </article>
  )
}
