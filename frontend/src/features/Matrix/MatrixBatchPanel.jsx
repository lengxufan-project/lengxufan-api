import { useState } from 'react'
import { AlertTriangle, Loader2, Square } from 'lucide-react'
import { useMatrixStore } from './stores/useMatrixStore'

function labelOf(cell, index) {
  return cell.title || cell.label || cell.key || `组合 ${index + 1}`
}

function descOf(cell) {
  return (cell.slices || [])
    .map((slice) => slice.label || slice.value || slice.name || '')
    .filter(Boolean)
    .join(' × ')
}

/** 生成前预览：可滚动勾选，只对勾选项生成；生成中可中止、禁止重复点击。 */
export default function MatrixBatchPanel() {
  const cells = useMatrixStore((state) => state.cells)
  const batch = useMatrixStore((state) => state.batch)
  const generateBatch = useMatrixStore((state) => state.generateBatch)
  const abortBatch = useMatrixStore((state) => state.abortBatch)
  const [selected, setSelected] = useState([])
  const [entityType, setEntityType] = useState('character')

  if (!cells.length) return null

  const toggle = (key) =>
    setSelected((previous) =>
      previous.includes(key) ? previous.filter((item) => item !== key) : [...previous, key],
    )

  const chosen = cells.filter((cell, index) => selected.includes(labelOf(cell, index)))

  return (
    <div className="rounded-sm border border-white/[0.08] px-2.5 py-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <p className="font-mono text-[8px] tracking-[0.14em] text-white/30">
          生成预览 · 勾选后批量生成
        </p>
        <button
          type="button"
          onClick={() => setSelected(cells.map((cell, index) => labelOf(cell, index)))}
          className="text-[9px] text-white/40 hover:text-white/70"
        >
          全选
        </button>
        <button
          type="button"
          onClick={() => setSelected([])}
          className="text-[9px] text-white/40 hover:text-white/70"
        >
          清空
        </button>
        <span className="ml-auto font-mono text-[9px] text-cyan-200/50">
          已勾选 {chosen.length} / {cells.length}
        </span>
      </div>

      <div className="mt-1.5 max-h-32 space-y-0.5 overflow-y-auto">
        {cells.map((cell, index) => {
          const label = labelOf(cell, index)
          return (
            <label key={label} className="flex cursor-pointer items-center gap-1.5 text-[10px] text-white/60">
              <input
                type="checkbox"
                checked={selected.includes(label)}
                onChange={() => toggle(label)}
                className="h-3 w-3 accent-cyan-400"
              />
              <span className="min-w-0 flex-1 truncate">{label}</span>
              <span className="shrink-0 truncate font-mono text-[8px] text-white/25">{descOf(cell)}</span>
            </label>
          )
        })}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <select
          value={entityType}
          onChange={(event) => setEntityType(event.target.value)}
          disabled={batch.running}
          className="rounded-sm border border-white/10 bg-transparent px-2 py-[3px] text-[10px] text-white/60 focus:outline-none"
        >
          <option value="character">角色</option>
          <option value="faction">势力</option>
        </select>
        <button
          type="button"
          disabled={!chosen.length || batch.running}
          onClick={() => generateBatch({ cells: chosen, entityType })}
          className="rounded-sm border border-cyan-300/30 bg-cyan-400/10 px-2 py-[3px] text-[10px] text-cyan-100/85 disabled:opacity-40"
        >
          批量生成（{chosen.length}）
        </button>
        {batch.running && (
          <button
            type="button"
            onClick={abortBatch}
            className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-[3px] text-[10px] text-white/55"
          >
            <Square size={9} strokeWidth={1.8} />
            中止
          </button>
        )}
        {batch.running && (
          <span className="inline-flex items-center gap-1 font-mono text-[9px] text-white/45">
            <Loader2 size={9} strokeWidth={1.8} className="animate-spin" />
            {batch.done}/{batch.total} · {batch.current}
          </span>
        )}
        {batch.aborted && !batch.running && (
          <span className="text-[9px] text-amber-200/60">已中止，保留已完成结果</span>
        )}
      </div>

      {batch.failures.length > 0 && (
        <ul className="mt-1.5 max-h-20 space-y-0.5 overflow-y-auto rounded-sm border border-red-400/20 px-2 py-1">
          {batch.failures.map((item, index) => (
            <li key={`${item}-${index}`} className="flex items-start gap-1 text-[9px] leading-relaxed text-red-200/70">
              <AlertTriangle size={8} strokeWidth={1.8} className="mt-[2px] shrink-0" />
              {item}
            </li>
          ))}
        </ul>
      )}

      <p className="mt-1.5 font-mono text-[8px] leading-relaxed text-white/20">
        生成成功后按 parent_hint 自动建目录并归档；点左栏「刷新」即可在树里看到。
      </p>
    </div>
  )
}
