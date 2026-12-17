import { Plus, Trash2, X } from 'lucide-react'
import { MAX_DIMENSIONS, MAX_OPTIONS } from './utils/matrixDefaults'

function IconButton({ label, onClick, children, disabled }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className="text-white/30 transition-colors hover:text-white/70 disabled:opacity-25"
    >
      {children}
    </button>
  )
}

/** 维度编辑器：维度与选项可自由添加；实时显示组合总数，超上限则禁用生成。 */
export default function DimensionEditor({ dimensions, onChange, count, overflow }) {
  const patch = (next) => onChange(next)

  const setLabel = (dimensionIndex, label) => {
    patch(dimensions.map((item, index) => (index === dimensionIndex ? { ...item, label } : item)))
  }

  const setOptionLabel = (dimensionIndex, optionIndex, label) => {
    patch(
      dimensions.map((dimension, index) =>
        index === dimensionIndex
          ? {
              ...dimension,
              options: dimension.options.map((option, optIndex) =>
                optIndex === optionIndex ? { ...option, label } : option,
              ),
            }
          : dimension,
      ),
    )
  }

  const removeOption = (dimensionIndex, optionIndex) => {
    patch(
      dimensions.map((dimension, index) =>
        index === dimensionIndex
          ? { ...dimension, options: dimension.options.filter((_, i) => i !== optionIndex) }
          : dimension,
      ),
    )
  }

  const addOption = (dimensionIndex) => {
    patch(
      dimensions.map((dimension, index) =>
        index === dimensionIndex && dimension.options.length < MAX_OPTIONS
          ? { ...dimension, options: [...dimension.options, { value: '', label: '' }] }
          : dimension,
      ),
    )
  }

  const removeDimension = (dimensionIndex) => {
    patch(dimensions.filter((_, index) => index !== dimensionIndex))
  }

  const addDimension = () => {
    if (dimensions.length >= MAX_DIMENSIONS) return
    const id = dimensions.length + 1
    patch([
      ...dimensions,
      { key: `dim_${id}`, label: '', options: [{ value: '', label: '' }] },
    ])
  }

  return (
    <section className="w-full shrink-0 lg:w-[300px]">
      <div className="mb-2 flex items-center justify-between">
        <p className="font-mono text-[9px] tracking-[0.18em] text-white/35">DIMENSIONS</p>
        <span className={`font-mono text-[9px] ${overflow ? 'text-red-300/70' : 'text-white/40'}`}>
          {count} 个组合 / 生成上限 24
        </span>
      </div>

      <div className="space-y-2">
        {dimensions.map((dimension, dimensionIndex) => (
          <div
            key={dimensionIndex}
            className="rounded-sm border border-white/[0.08] bg-white/[0.015] p-2.5"
          >
            <div className="flex items-center gap-1.5">
              <input
                value={dimension.label}
                onChange={(event) => setLabel(dimensionIndex, event.target.value)}
                placeholder="维度名，如 立场"
                className="min-w-0 flex-1 rounded-sm border border-white/10 bg-transparent px-2 py-1 text-[11px] text-white/80 placeholder:text-white/25 focus:border-cyan-300/40 focus:outline-none"
              />
              <IconButton
                label="删除维度"
                onClick={() => removeDimension(dimensionIndex)}
                disabled={dimensions.length <= 1}
              >
                <Trash2 size={11} strokeWidth={1.7} />
              </IconButton>
            </div>
            <p className="mt-0.5 font-mono text-[8px] text-white/20">KEY: {dimension.key}</p>

            <div className="mt-1.5 space-y-1">
              {dimension.options.map((option, optionIndex) => (
                <div key={optionIndex} className="flex items-center gap-1.5">
                  <input
                    value={option.label}
                    onChange={(event) =>
                      setOptionLabel(dimensionIndex, optionIndex, event.target.value)
                    }
                    placeholder={`选项 ${optionIndex + 1}`}
                    className="min-w-0 flex-1 rounded-sm border border-white/[0.08] bg-transparent px-2 py-[3px] text-[10px] text-white/70 placeholder:text-white/20 focus:border-cyan-300/35 focus:outline-none"
                  />
                  <IconButton
                    label="删除选项"
                    onClick={() => removeOption(dimensionIndex, optionIndex)}
                    disabled={dimension.options.length <= 1}
                  >
                    <X size={10} strokeWidth={1.8} />
                  </IconButton>
                </div>
              ))}
            </div>

            <button
              type="button"
              onClick={() => addOption(dimensionIndex)}
              disabled={dimension.options.length >= MAX_OPTIONS}
              className="mt-1.5 inline-flex items-center gap-1 font-mono text-[9px] text-white/30 hover:text-white/60 disabled:opacity-25"
            >
              <Plus size={9} strokeWidth={1.9} />
              添加选项（自由添加）
            </button>
          </div>
        ))}
      </div>

      <button
        type="button"
        onClick={addDimension}
        disabled={dimensions.length >= MAX_DIMENSIONS}
        className="mt-2 inline-flex items-center gap-1 font-mono text-[9px] text-white/35 hover:text-white/65 disabled:opacity-25"
      >
        <Plus size={10} strokeWidth={1.9} />
        添加维度（自由添加）
      </button>

      {overflow && (
        <p className="mt-2 rounded-sm border border-red-400/20 px-2 py-1 text-[9px] text-red-300/75">
          {overflow}，请减少维度或选项
        </p>
      )}
    </section>
  )
}
