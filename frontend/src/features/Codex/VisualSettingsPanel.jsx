import { useState } from 'react'
import { Copy, Loader2 } from 'lucide-react'
import useVisualSettings, { VISUAL_FIELDS, readVisual } from './hooks/useVisualSettings'

function blockText(entity) {
  const attributes = entity.public_attributes
  const lines = [`# ${entity.name || '未命名'}`]
  VISUAL_FIELDS.forEach((field) => {
    const value = readVisual(attributes, field.key)
    if (value) lines.push(`【${field.label}】${value}`)
  })
  return lines.join('\n')
}

/** 档案库「视觉设定」页：按实体汇总场景 / 服装 / 物品描述，支持复制。 */
export default function VisualSettingsPanel() {
  const { items, status, error, reload } = useVisualSettings()
  const [feedback, setFeedback] = useState(null)

  const copy = async (text, token) => {
    try {
      await navigator.clipboard.writeText(text)
      setFeedback(`ok:${token}`)
    } catch {
      setFeedback(`fail:${token}`)
    }
  }

  const hasAny = items.some((entity) =>
    VISUAL_FIELDS.some((field) => readVisual(entity.public_attributes, field.key)),
  )

  if (status === 'loading') {
    return (
      <div className="flex items-center gap-2 p-6 text-white/40">
        <Loader2 size={13} strokeWidth={1.8} className="animate-spin" />
        <span className="font-mono text-[10px]">正在读取视觉设定…</span>
      </div>
    )
  }

  if (status === 'error') {
    return (
      <div className="p-6">
        <p className="text-[11px] text-red-300/75">读取失败：{error}</p>
        <button type="button" onClick={reload} className="mt-2 rounded-sm border border-white/15 px-3 py-1 text-[10px] text-white/60">
          重试
        </button>
      </div>
    )
  }

  if (!hasAny) {
    return (
      <div className="p-6">
        <p className="text-[11px] text-white/45">
          尚无视觉设定，可在实体创建向导或矩阵生成中补充
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-4 p-4">
      {items.map((entity) => {
        const attributes = entity.public_attributes
        const filled = VISUAL_FIELDS.some((field) => readVisual(attributes, field.key))
        if (!filled) return null
        const token = entity.entity_id
        return (
          <section key={token} className="rounded-sm border border-white/[0.08] p-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="truncate text-[12px] text-white/85">{entity.name || '未命名实体'}</h3>
              <button
                type="button"
                onClick={() => copy(blockText(entity), token)}
                className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-[2px] text-[9px] text-white/50 hover:border-white/30"
              >
                <Copy size={9} strokeWidth={1.7} />
                复制整个区块
              </button>
            </div>

            <dl className="mt-2 divide-y divide-white/[0.05]">
              {VISUAL_FIELDS.map((field) => {
                const value = readVisual(attributes, field.key)
                return (
                  <div key={field.key} className="flex items-start justify-between gap-3 py-1">
                    <dt className="w-10 shrink-0 font-mono text-[9px] text-white/25">
                      {field.label}
                    </dt>
                    <dd className={`flex-1 text-[10px] leading-relaxed ${value ? 'text-white/60' : 'text-white/25'}`}>
                      {value || '未设置'}
                    </dd>
                    <button
                      type="button"
                      disabled={!value}
                      onClick={() => copy(value, `${token}:${field.key}`)}
                      className="shrink-0 text-white/30 hover:text-white/60 disabled:opacity-20"
                      aria-label={`复制${field.label}描述`}
                    >
                      <Copy size={10} strokeWidth={1.7} />
                    </button>
                  </div>
                )
              })}
            </dl>

            {feedback && feedback.endsWith(token) && (
              <p className="mt-1 font-mono text-[9px] text-white/35">
                {feedback.startsWith('ok:') ? '已复制到剪贴板' : '复制失败，请手动选择文本'}
              </p>
            )}
          </section>
        )
      })}
    </div>
  )
}
