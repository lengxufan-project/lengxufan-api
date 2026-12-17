const MODES = [
  { id: 'grid', label: '网格矩阵' },
  { id: 'tags', label: '穿搭组合器' },
]

/** 矩阵视图模式切换：网格矩阵 / 穿搭组合器。 */
export default function MatrixModeSwitch({ mode, onChange }) {
  return (
    <div className="ml-auto flex items-center gap-1">
      {MODES.map((item) => (
        <button
          key={item.id}
          type="button"
          onClick={() => onChange(item.id)}
          className={`rounded-sm border px-2 py-[2px] font-mono text-[9px] ${
            mode === item.id
              ? 'border-cyan-300/35 bg-cyan-400/10 text-cyan-100'
              : 'border-white/[0.06] text-white/35 hover:text-white/60'
          }`}
        >
          {item.label}
        </button>
      ))}
    </div>
  )
}
