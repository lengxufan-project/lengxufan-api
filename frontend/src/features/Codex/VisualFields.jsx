const VISUAL_INPUTS = [
  { key: 'scenery', label: '场景描述', placeholder: '如：潮湿的地下档案室' },
  { key: 'clothing', label: '服装描述', placeholder: '如：磨损的深色风衣' },
  { key: 'item', label: '物品描述', placeholder: '如：一枚无刻字铜钥' },
]

const inputClass =
  'mt-1 w-full rounded-sm border border-cyan-300/20 bg-transparent px-2.5 py-1.5 text-sm text-white outline-none focus:border-cyan-300/50'

/** 向导的可选视觉字段（单行文本，前端也禁止换行）。 */
export default function VisualFields({ values, onChange }) {
  return (
    <div className="space-y-2">
      <p className="font-mono text-[9px] tracking-[0.12em] text-cyan-200/55">
        视觉设定（可选，单行）
      </p>
      {VISUAL_INPUTS.map((field) => (
        <label key={field.key} className="block">
          <span className="font-mono text-[8px] tracking-[0.1em] text-white/35">
            {field.label}
          </span>
          <input
            value={values[field.key] ?? ''}
            placeholder={field.placeholder}
            maxLength={200}
            onChange={(event) =>
              onChange(field.key, event.target.value.replace(/\r?\n/g, ' '))
            }
            className={inputClass}
          />
        </label>
      ))}
      <p className="font-mono text-[8px] leading-relaxed text-white/30">
        写入 public_attributes：scenery_description / clothing_description /
        item_description，均为单行。
      </p>
    </div>
  )
}
