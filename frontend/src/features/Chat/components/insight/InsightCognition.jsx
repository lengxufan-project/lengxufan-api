import { Brain, Clock3 } from 'lucide-react'
import { CONFIDENCE_CEILING } from '../../utils/v2InsightFormat'
import { toneOf } from './insightTones'

function ConfidenceBar({ percent }) {
  const rail = 'rgba(255, 255, 255, 0.07)'
  const palette = toneOf('ai')
  return (
    <div className="relative mt-1.5 h-[5px]" aria-hidden>
      <span
        className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2"
        style={{ background: rail }}
      />
      <span
        className="absolute left-0 top-1/2 h-[2px] -translate-y-1/2 rounded-full"
        style={{
          width: `${percent}%`,
          background: `linear-gradient(90deg, rgba(56,189,248,0.25) 0%, ${palette.dim} 55%, ${palette.text} 100%)`,
          boxShadow: `0 0 8px ${palette.glow}`,
        }}
      />
      <span
        className="absolute right-0 top-0 h-full w-px"
        style={{ background: 'rgba(125, 232, 255, 0.32)' }}
      />
    </div>
  )
}

function BeliefRow({ row }) {
  return (
    <div
      className="rounded-sm border px-2 py-1.5"
      style={{
        borderColor: 'rgba(125, 232, 255, 0.14)',
        background: 'rgba(56, 189, 248, 0.03)',
      }}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-mono text-[6px] tracking-[0.1em] text-white/30">
            {row.predicateLabel} / {row.predicate}
          </p>
          <p className="truncate text-[11px] text-white/80">{row.value}</p>
        </div>
        <p className="shrink-0 font-mono text-[12px] leading-none tabular-nums text-cyan-100/85">
          {row.confidence}
          <span className="ml-0.5 text-[6px] text-white/25">/0.95</span>
        </p>
      </div>

      <ConfidenceBar percent={row.confidencePercent} />

      <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono text-[6px] tracking-[0.06em] text-white/25">
        <span>STATUS {row.status}</span>
        {row.halfLife && <span>HALF-LIFE {row.halfLife}</span>}
        <span>EVIDENCE {row.evidenceCount}</span>
        <span className="text-cyan-200/35">
          {row.confidencePercent}% OF 0.95
        </span>
      </div>
    </div>
  )
}

function MisconceptionRow({ row }) {
  return (
    <div className="rounded-sm border border-amber-300/15 bg-amber-400/[0.03] px-2 py-1.5">
      <div className="flex items-start justify-between gap-2">
        <p className="min-w-0 truncate text-[10px] text-amber-100/70">
          <span className="font-mono text-[6px] tracking-[0.1em] text-amber-200/35">
            {row.predicateLabel} ·{' '}
          </span>
          {row.value}
        </p>
        <p className="shrink-0 font-mono text-[9px] tabular-nums text-amber-200/55">
          {row.confidence}
        </p>
      </div>
      <p className="mt-0.5 font-mono text-[6px] leading-relaxed tracking-[0.04em] text-amber-200/35">
        {row.reason}
        {row.supersededBy && ` · superseded_by ${row.supersededBy}`}
      </p>
    </div>
  )
}

function SectionLabel({ children }) {
  return (
    <h4 className="mt-2 font-mono text-[6px] tracking-[0.16em] text-white/28">
      {children}
    </h4>
  )
}

/** 认知快照：active beliefs + misconceptions + topConfidence。 */
export default function InsightCognition({ cognition }) {
  const hasBeliefs = cognition.activeBeliefs.length > 0

  return (
    <section aria-label="认知快照">
      <header className="flex items-center justify-between gap-2 border-b border-cyan-300/10 pb-1">
        <h3 className="flex items-center gap-1 font-mono text-[7px] tracking-[0.2em] text-cyan-200/45">
          <Brain size={9} strokeWidth={1.7} />
          COGNITION / 认知
        </h3>
        <span className="font-mono text-[7px] tabular-nums text-cyan-100/55">
          TOP {cognition.topConfidencePercent}%
          <span className="text-white/20"> /0.95</span>
        </span>
      </header>

      <p className="mt-1 font-mono text-[6px] leading-relaxed text-white/25">
        置信度区间 {cognition.rangeLabel}（上限 {CONFIDENCE_CEILING}），
        进度条按 0.95 换算，不是 0–1 满值。
      </p>

      <SectionLabel>ACTIVE BELIEFS · {cognition.activeBeliefs.length}</SectionLabel>
      <div className="mt-1 space-y-1.5">
        {hasBeliefs ? (
          cognition.activeBeliefs.map((row) => (
            <BeliefRow key={row.key} row={row} />
          ))
        ) : (
          <p className="rounded-sm border border-white/[0.05] px-2 py-2 text-center font-mono text-[7px] text-white/22">
            本轮无活跃认知
          </p>
        )}
      </div>

      <SectionLabel>
        MISCONCEPTIONS · {cognition.misconceptions.length}
      </SectionLabel>
      <div className="mt-1 space-y-1.5">
        {cognition.misconceptions.length > 0 ? (
          cognition.misconceptions.map((row) => (
            <MisconceptionRow key={row.key} row={row} />
          ))
        ) : (
          <p className="font-mono text-[7px] text-white/22">无被压制的认知</p>
        )}
      </div>

      <p className="mt-2 flex items-center gap-1 font-mono text-[6px] tracking-[0.04em] text-white/18">
        <Clock3 size={7} strokeWidth={1.7} />
        SNAPSHOT {cognition.generatedAt} · SUBJECT {cognition.subjectId}
      </p>
    </section>
  )
}
