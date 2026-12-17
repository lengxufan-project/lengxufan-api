import { Loader2, Sparkles } from 'lucide-react'
import TagGroupRow from './TagGroupRow'
import TagResultCard from './TagResultCard'
import { useTagComposerStore } from './stores/useTagComposerStore'
import {
  TAG_GROUPS,
  optionsOf,
  selectedTotal,
  summaryOf,
} from './utils/tagPools'

/** 穿搭式组合器：四组标签多选 → compose → generate_from_matrix。 */
export default function TagComposer({ onOpenGraph }) {
  const selection = useTagComposerStore((state) => state.selection)
  const custom = useTagComposerStore((state) => state.custom)
  const entityType = useTagComposerStore((state) => state.entityType)
  const busy = useTagComposerStore((state) => state.busy)
  const error = useTagComposerStore((state) => state.error)
  const results = useTagComposerStore((state) => state.results)
  const comboCount = useTagComposerStore((state) => state.comboCount)
  const toggle = useTagComposerStore((state) => state.toggle)
  const addOption = useTagComposerStore((state) => state.addOption)
  const removeOption = useTagComposerStore((state) => state.removeOption)
  const setEntityType = useTagComposerStore((state) => state.setEntityType)
  const composeAndGenerate = useTagComposerStore((state) => state.composeAndGenerate)
  const reroll = useTagComposerStore((state) => state.reroll)

  const total = selectedTotal(selection)
  const summary = summaryOf(selection)

  return (
    <section className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto rounded-sm border border-white/[0.07] p-3">
      <div>
        <p className="font-mono text-[9px] tracking-[0.18em] text-white/35">
          TAG COMPOSER // 穿搭式组合器
        </p>
        <p className="mt-1 text-[10px] leading-relaxed text-white/40">
          每组可多选；多选会在该组内形成交叉组合，本次生成取第一个组合。
        </p>
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        {TAG_GROUPS.map((group) => (
          <TagGroupRow
            key={group.key}
            group={group}
            options={optionsOf(group, custom)}
            selected={selection[group.key] || []}
            custom={custom}
            onToggle={toggle}
            onAdd={addOption}
            onRemove={removeOption}
          />
        ))}
      </div>

      <p className="rounded-sm border border-white/[0.06] px-2.5 py-1.5 font-mono text-[9px] text-white/40">
        {total > 0 ? `组合摘要：${summary}` : '至少从一个组里选一项'}
      </p>

      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1">
          {['faction', 'character'].map((type) => (
            <button
              key={type}
              type="button"
              onClick={() => setEntityType(type)}
              className={`rounded-sm border px-2 py-[3px] text-[10px] ${
                entityType === type
                  ? 'border-cyan-300/45 text-cyan-100'
                  : 'border-white/10 text-white/40'
              }`}
            >
              {type === 'faction' ? '势力' : '角色'}
            </button>
          ))}
        </div>
        <button
          type="button"
          disabled={busy || total === 0}
          onClick={() => composeAndGenerate()}
          className="inline-flex items-center gap-1.5 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1 text-[10px] text-cyan-100 disabled:opacity-40"
        >
          {busy ? (
            <Loader2 size={11} strokeWidth={1.8} className="animate-spin" />
          ) : (
            <Sparkles size={11} strokeWidth={1.8} />
          )}
          {busy ? '推演中…' : '推演生成'}
        </button>
        {comboCount > 1 && (
          <span className="font-mono text-[8px] text-amber-200/55">
            共 {comboCount} 个组合，已生成第一个
          </span>
        )}
      </div>

      {error && (
        <p className="rounded-sm border border-red-400/20 px-2 py-1 text-[10px] text-red-300/75">
          {error}
        </p>
      )}

      {results.length > 0 && (
        <div className="space-y-2">
          <p className="font-mono text-[9px] tracking-[0.16em] text-white/30">
            RESULTS // {results.length}
          </p>
          {results.map((result) => (
            <TagResultCard
              key={result.key}
              result={result}
              busy={busy}
              onReroll={reroll}
              onOpenGraph={onOpenGraph}
            />
          ))}
        </div>
      )}
    </section>
  )
}
