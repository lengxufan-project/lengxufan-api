import { ChevronDown, Eye } from 'lucide-react'
import { toneOf } from './insightTones'

function InitiatorBadge({ label, tone }) {
  const palette = toneOf(tone)
  return (
    <span
      className="rounded-sm border px-1.5 py-[1px] font-mono text-[7px] tracking-[0.12em]"
      style={{
        borderColor: palette.border,
        background: palette.bg,
        color: palette.text,
      }}
    >
      {label}
    </span>
  )
}

/**
 * 收起态摘要：initiator 徽标 + 事件数 + topConfidence + sealed 数。
 * 无 v2 记录时给出明确的 WAITING 占位，不渲染伪造数值。
 */
export default function InsightSummary({ model, expanded }) {
  const { hasRecord, summary } = model

  return (
    <span className="flex w-full items-center justify-between gap-2 px-3 py-2.5">
      <span className="flex min-w-0 items-center gap-2">
        <Eye
          size={12}
          strokeWidth={1.7}
          style={{ color: 'rgba(125, 232, 255, 0.65)' }}
        />
        <span className="shrink-0 font-mono text-[7px] tracking-[0.2em] text-cyan-200/45">
          V2 // KERNEL
        </span>

        {hasRecord ? (
          <>
            <span className="flex shrink-0 items-center gap-1">
              {summary.initiators.map((item) => (
                <InitiatorBadge
                  key={item.kind}
                  label={item.label}
                  tone={item.tone}
                />
              ))}
            </span>
            <span className="shrink-0 font-mono text-[7px] tracking-[0.1em] text-white/35">
              EVT {summary.eventCount}
            </span>
            <span className="shrink-0 font-mono text-[7px] tracking-[0.08em] text-white/35">
              TOP{' '}
              <span style={{ color: toneOf('ai').text }}>
                {summary.topConfidencePercent}%
              </span>
              <span className="text-white/20"> /0.95</span>
            </span>
            {summary.sealedCount > 0 && (
              <span className="hidden shrink-0 font-mono text-[7px] tracking-[0.1em] text-cyan-200/40 sm:inline">
                SEALED {summary.sealedCount}
              </span>
            )}
          </>
        ) : (
          <span className="truncate font-mono text-[7px] tracking-[0.14em] text-white/30">
            WAITING · 暂无 v2 记录
          </span>
        )}
      </span>

      <ChevronDown
        size={13}
        className={`shrink-0 transition-transform duration-300 ${
          expanded ? 'rotate-180' : ''
        }`}
        style={{ color: 'rgba(125, 232, 255, 0.5)' }}
      />
    </span>
  )
}
