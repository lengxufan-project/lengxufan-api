const EXPECTED_FIELDS = [
  ['race', '种族'],
  ['gender', '性别'],
  ['moral_spectrum', '道德倾向'],
  ['faction', '所属势力'],
  ['resource_point', '资源点'],
  ['capability_tier', '能力档位'],
]

// 后端 workbench 解析层尚未上传的三项：缺失时明确显示“未接入”。
const NO_BACKEND_FIELDS = new Set(['moral_spectrum', 'faction', 'money'])

function fieldValue(key, attrs) {
  if (attrs[key] != null && attrs[key] !== '') return String(attrs[key])
  return NO_BACKEND_FIELDS.has(key) ? '未接入' : '未设置'
}

/** 自动生成的属性数据面板 + STATE 摘要。 */
export default function CodexAttributes({ entity, supplement }) {
  const attrs = entity?.public_attributes || {}
  const extraKeys = Object.keys(attrs).filter(
    (key) =>
      !EXPECTED_FIELDS.some(([expected]) => expected === key) && key !== 'money',
  )

  return (
    <aside className="space-y-3">
      <div className="rounded-sm border border-white/[0.08] px-3 py-2.5">
        <p className="mb-2 font-mono text-[8px] tracking-[0.14em] text-white/30">
          ATTRIBUTES
        </p>
        <dl className="space-y-1.5">
          {EXPECTED_FIELDS.map(([key, label]) => {
            const value = fieldValue(key, attrs)
            return (
              <div key={key} className="flex items-baseline justify-between gap-2">
                <dt className="shrink-0 text-[10px] text-white/40">{label}</dt>
                <dd
                  className={`truncate text-right text-[11px] ${
                    value === '未接入' ? 'text-amber-200/55' : 'text-white/75'
                  }`}
                >
                  {value}
                </dd>
              </div>
            )
          })}
          <div className="flex items-baseline justify-between gap-2">
            <dt className="shrink-0 text-[10px] text-white/40">金钱</dt>
            <dd className="text-right text-[11px] text-amber-200/55">未接入</dd>
          </div>
          {extraKeys.map((key) => (
            <div key={key} className="flex items-baseline justify-between gap-2">
              <dt className="min-w-0 truncate text-[10px] text-white/40">{key}</dt>
              <dd className="max-w-[55%] truncate text-right text-[11px] text-white/75">
                {String(attrs[key] ?? '未设置')}
              </dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 border-t border-white/[0.06] pt-2 font-mono text-[8px] leading-relaxed text-white/25">
          道德倾向 / 所属势力 / 金钱由 workbench 解析层提供，目前未上传；显示“未接入”时不代表数值为 0。
        </p>
      </div>

      {supplement && (
        <div className="rounded-sm border border-cyan-300/10 px-3 py-2.5">
          <p className="mb-1.5 font-mono text-[8px] tracking-[0.14em] text-cyan-200/40">
            STATE 摘要
          </p>
          <p className="text-[10px] text-white/55">
            地点 {supplement.scene?.location || '—'} · 时间{' '}
            {supplement.scene?.narrativeTime || '—'}
          </p>
          <p className="mt-1 text-[10px] text-white/45">
            活跃认知 {supplement.cognition?.activeBeliefs?.length || 0} 条 · 私密笔记{' '}
            {supplement.cognition?.privateNoteCount || 0}
          </p>
        </div>
      )}
    </aside>
  )
}
