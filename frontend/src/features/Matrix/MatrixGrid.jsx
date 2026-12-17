import CellCard from './CellCard'

/** 2x2 / 2x3 网格；格数更多时保持 3 列换行。 */
export default function MatrixGrid({ cells, onSelect }) {
  if (!cells.length) {
    return (
      <div className="flex min-h-[180px] flex-col items-center justify-center rounded-sm border border-dashed border-white/[0.08]">
        <p className="text-[11px] text-white/35">
          编辑维度后点击「生成矩阵」，这里会出现格子里程碑
        </p>
        <p className="mt-1 font-mono text-[9px] text-white/20">cell_count ≤ 24</p>
      </div>
    )
  }

  const columns = cells.length <= 4 ? 2 : 3

  return (
    <div
      className="grid gap-2"
      style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
    >
      {cells.map((cell, index) => (
        <CellCard
          key={cell.cell_id || `cell-${index}`}
          cell={cell}
          onSelect={onSelect}
        />
      ))}
    </div>
  )
}
