import { useState } from 'react'
import { Grid3x3, Loader2 } from 'lucide-react'
import { useUserStore } from '@/store/useUserStore'
import DimensionEditor from './DimensionEditor'
import GeneratePanel from './GeneratePanel'
import MatrixBatchPanel from './MatrixBatchPanel'
import MatrixGrid from './MatrixGrid'
import MatrixModeSwitch from './MatrixModeSwitch'
import TagComposer from './TagComposer'
import { useMatrixStore } from './stores/useMatrixStore'
import {
  DEFAULT_DIMENSIONS,
  MAX_CELLS,
  countCells,
  describeOverflow,
  normalizeDimensions,
} from './utils/matrixDefaults'

/**
 * 理念矩阵工作台（页面态与三栏内嵌态共用，能力不删减）。
 * embedded 为真时不渲染整页骨架，只用紧凑工具栏 + 自适应单列布局。
 */
export default function MatrixWorkbench({ embedded = false, onOpenGraph }) {
  const role = useUserStore((state) => state.role)
  const cells = useMatrixStore((state) => state.cells)
  const composing = useMatrixStore((state) => state.composing)
  const composeError = useMatrixStore((state) => state.composeError)
  const compose = useMatrixStore((state) => state.compose)

  const [dimensions, setDimensions] = useState(DEFAULT_DIMENSIONS)
  const [selectedCell, setSelectedCell] = useState(null)
  const [mode, setMode] = useState('grid')

  if (role !== 'admin') {
    return (
      <div className="flex flex-1 items-center justify-center px-4 text-center">
        <p className="text-[10px] leading-relaxed text-white/40">
          理念矩阵仅管理员视角可用。
        </p>
      </div>
    )
  }

  const count = countCells(dimensions)
  const overflow = describeOverflow(count)
  const canCompose = count > 0 && count <= MAX_CELLS && !composing

  const handleCompose = () => {
    if (!canCompose) return
    compose(normalizeDimensions(dimensions))
  }

  const gridBody = (
    <div
      className={
        embedded
          ? 'flex min-h-0 flex-col gap-3 overflow-y-auto p-2'
          : 'flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4 lg:flex-row'
      }
    >
      <DimensionEditor
        dimensions={dimensions}
        onChange={setDimensions}
        count={count}
        overflow={overflow}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="mb-2 flex items-center justify-between gap-2">
          <p className="font-mono text-[9px] tracking-[0.18em] text-white/35">
            MATRIX {cells.length > 0 ? `// ${cells.length} CELLS` : ''}
          </p>
          <button
            type="button"
            disabled={!canCompose}
            onClick={handleCompose}
            className="inline-flex items-center gap-1.5 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1 text-[10px] text-cyan-100 disabled:opacity-40"
          >
            {composing ? (
              <Loader2 size={11} strokeWidth={1.8} className="animate-spin" />
            ) : (
              <Grid3x3 size={11} strokeWidth={1.8} />
            )}
            生成矩阵
          </button>
        </div>

        {overflow && (
          <p className="mb-2 rounded-sm border border-red-400/20 px-2 py-1 text-[10px] text-red-300/75">
            {overflow}：已禁用生成矩阵，请减少维度或选项
          </p>
        )}

        {composeError && (
          <p className="mb-2 rounded-sm border border-red-400/20 px-2 py-1 text-[10px] text-red-300/75">
            {composeError}
          </p>
        )}

        <MatrixGrid cells={cells} onSelect={(cell) => setSelectedCell(cell)} />

        {cells.length > 0 && (
          <div className="mt-2">
            <MatrixBatchPanel />
            <p className="mt-2 font-mono text-[9px] text-white/25">
              点击任意格 → 确认切片 → 生成实体（可预览 / 可重掷）
            </p>
          </div>
        )}
      </div>
    </div>
  )

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex shrink-0 items-center gap-2 border-b border-white/[0.06] px-3 py-2">
        <MatrixModeSwitch mode={mode} onChange={setMode} />
        <span className="ml-auto rounded-sm border border-amber-300/30 px-1.5 py-[2px] font-mono text-[8px] text-amber-200/60">
          管理员视角
        </span>
      </div>

      {mode === 'tags' ? (
        <div className="flex min-h-0 flex-1 overflow-y-auto p-2">
          <TagComposer onOpenGraph={onOpenGraph} />
        </div>
      ) : (
        gridBody
      )}

      {selectedCell && (
        <GeneratePanel
          cell={selectedCell}
          onClose={() => setSelectedCell(null)}
          onOpenGraph={onOpenGraph}
        />
      )}
    </div>
  )
}
