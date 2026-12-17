import { useState } from 'react'
import { Plus, X } from 'lucide-react'

/** 单个标签组：多选 chips + 追加 / 删除自定义选项。 */
export default function TagGroupRow({
  group,
  options,
  selected,
  custom,
  onToggle,
  onAdd,
  onRemove,
}) {
  const [draft, setDraft] = useState('')

  const add = () => {
    onAdd(group.key, draft)
    setDraft('')
  }

  return (
    <section className="rounded-sm border border-white/[0.07] bg-white/[0.015] p-2">
      <p className="font-mono text-[9px] tracking-[0.14em] text-white/35">
        {group.label}
      </p>
      <div className="mt-1 flex flex-wrap gap-1">
        {options.map((option) => {
          const active = selected.includes(option)
          const removable = (custom[group.key] || []).includes(option)
          return (
            <span
              key={option}
              className={`inline-flex items-center gap-1 rounded-sm border px-1.5 py-[2px] text-[10px] ${
                active
                  ? 'border-cyan-300/45 bg-cyan-400/10 text-cyan-100'
                  : 'border-white/10 text-white/45 hover:border-white/25'
              }`}
            >
              <button type="button" onClick={() => onToggle(group.key, option)}>
                {option}
              </button>
              {removable && (
                <button
                  type="button"
                  aria-label={`删除自定义选项 ${option}`}
                  onClick={() => onRemove(group.key, option)}
                  className="text-white/30 hover:text-red-300/70"
                >
                  <X size={8} strokeWidth={1.9} />
                </button>
              )}
            </span>
          )
        })}
      </div>
      <div className="mt-1 flex items-center gap-1">
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') add()
          }}
          placeholder="新增选项"
          maxLength={24}
          className="min-w-0 flex-1 rounded-sm border border-white/[0.08] bg-transparent px-1.5 py-[2px] text-[9px] text-white/60 placeholder:text-white/20 focus:border-cyan-300/35 focus:outline-none"
        />
        <button
          type="button"
          onClick={add}
          aria-label="追加自定义选项"
          className="text-white/25 hover:text-white/60"
        >
          <Plus size={10} strokeWidth={1.9} />
        </button>
      </div>
    </section>
  )
}
