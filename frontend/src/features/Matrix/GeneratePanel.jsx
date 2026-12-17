import { useState } from 'react'
import { Loader2, X } from 'lucide-react'
import MatrixResultCard from './MatrixResultCard'
import { useMatrixStore } from './stores/useMatrixStore'

const signatureOf = (slices) =>
  (slices || [])
    .map((slice) => `${slice.key}:${slice.value}`)
    .sort()
    .join('|')

/** 格子生成确认层 + 结果版本列表。 */
export default function GeneratePanel({ cell, onClose, onOpenGraph }) {
  const generate = useMatrixStore((state) => state.generate)
  const generating = useMatrixStore((state) => state.generating)
  const generateError = useMatrixStore((state) => state.generateError)
  const versions = useMatrixStore((state) => state.versions)

  const [entityType, setEntityType] = useState('character')
  const [dryRun, setDryRun] = useState(false)

  const slices = cell.slices || []
  const tensionKey =
    cell.tension_key ?? (typeof cell.tension === 'string' ? cell.tension : undefined)
  const related = versions.filter(
    (version) => signatureOf(version.slices) === signatureOf(slices),
  )

  const run = (seed) => {
    generate({ slices, entityType, seed, dryRun, tensionKey })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 px-4">
      <div className="max-h-[86vh] w-full max-w-lg overflow-y-auto rounded-sm border border-white/12 bg-[#040b16] p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="font-mono text-[9px] tracking-[0.18em] text-cyan-200/40">
              CELL // 生成实体
            </p>
            <h2 className="mt-0.5 text-sm text-white/90">{cell.title || '未命名格'}</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="关闭" className="text-white/35 hover:text-white/70">
            <X size={14} strokeWidth={1.8} />
          </button>
        </div>

        <div className="mt-3 rounded-sm border border-white/[0.07] p-2">
          <p className="font-mono text-[8px] tracking-[0.16em] text-white/25">切片组合</p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {slices.map((slice) => (
              <span
                key={slice.key}
                className="rounded-sm border border-white/10 px-1.5 py-[2px] text-[10px] text-white/60"
              >
                {slice.label}
              </span>
            ))}
          </div>
          {cell.placeholder && (
            <p className="mt-1.5 text-[10px] leading-relaxed text-white/35">{cell.placeholder}</p>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-1">
            {['character', 'faction'].map((type) => (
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
                {type === 'character' ? '角色' : '势力'}
              </button>
            ))}
          </div>
          <label className="flex cursor-pointer items-center gap-1.5 font-mono text-[9px] text-white/40">
            <input
              type="checkbox"
              checked={dryRun}
              onChange={(event) => setDryRun(event.target.checked)}
              className="h-3 w-3 accent-cyan-400"
            />
            预览模式（dry_run，不落库）
          </label>
          {dryRun && (
            <span className="font-mono text-[8px] text-amber-200/60">
              预览结果不会写入世界目录
            </span>
          )}
        </div>

        <button
          type="button"
          disabled={generating}
          onClick={() => run(undefined)}
          className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1.5 text-[11px] text-cyan-100 disabled:opacity-45"
        >
          {generating && <Loader2 size={12} strokeWidth={1.8} className="animate-spin" />}
          {generating ? '生成中…' : dryRun ? '生成预览' : '确认生成并写入'}
        </button>

        {generateError && (
          <p className="mt-2 rounded-sm border border-red-400/20 px-2 py-1 text-[10px] text-red-300/75">
            生成失败：{generateError}
            {entityType === 'faction' && '（势力实体可能尚未接入）'}
          </p>
        )}

        {related.length > 0 && (
          <div className="mt-3 space-y-2">
            <p className="font-mono text-[9px] tracking-[0.16em] text-white/30">
              VERSIONS // {related.length}
            </p>
            {related.map((version) => (
              <MatrixResultCard
                key={version.key}
                version={version}
                busy={generating}
                onReroll={() => run(Math.floor(Date.now() / 1000))}
                onOpenGraph={onOpenGraph}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
