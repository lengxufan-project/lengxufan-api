/** 单个矩阵格：标题、占位说明、张力红点（不放大红色块）。 */
export default function CellCard({ cell, onSelect }) {
  const tension = cell.tension
  const hasTension = typeof tension === 'string' ? tension.length > 0 : Boolean(tension)

  return (
    <button
      type="button"
      onClick={() => onSelect(cell)}
      className="group flex min-h-[86px] flex-col rounded-sm border border-white/[0.07] bg-white/[0.015] p-2.5 text-left transition-colors hover:border-cyan-300/25 hover:bg-cyan-400/[0.04]"
    >
      <div className="flex items-start gap-1.5">
        {hasTension && (
          <span
            title={typeof tension === 'string' ? `张力：${tension}` : '存在对立张力'}
            className="mt-[3px] h-1 w-1 shrink-0 rounded-full bg-red-400/70"
          />
        )}
        <span className="text-[11px] leading-snug text-white/80">{cell.title || '未命名格'}</span>
      </div>
      <p className="mt-1 flex-1 text-[10px] leading-relaxed text-white/35">
        {cell.placeholder || ''}
      </p>
      {hasTension && typeof tension === 'string' && (
        <span className="mt-1.5 font-mono text-[8px] text-red-300/45">{tension}</span>
      )}
    </button>
  )
}
