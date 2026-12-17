import { Hash, Link2 } from 'lucide-react'
import InsightBlameNotice from './InsightBlameNotice'
import { toneOf } from './insightTones'

function TimeColumn({ column }) {
  return (
    <div className="min-w-0 rounded-sm border border-white/[0.05] bg-white/[0.015] px-2 py-1.5">
      <p className="font-mono text-[6px] tracking-[0.16em] text-white/25">
        {column.code}
      </p>
      <p className="mt-0.5 break-all font-mono text-[9px] leading-relaxed text-white/70">
        {column.value}
      </p>
      <p className="mt-0.5 font-mono text-[6px] tracking-[0.06em] text-white/25">
        {column.label} · {column.semantic}
      </p>
    </div>
  )
}

function StateBadge({ label, tone }) {
  const palette = toneOf(tone)
  return (
    <span
      className="rounded-sm border px-1 py-[1px] font-mono text-[6px] tracking-[0.08em]"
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

function EventCard({ event }) {
  const palette = toneOf(event.initiatorTone)

  return (
    <article
      className="rounded-sm border px-2.5 py-2"
      style={{ borderColor: palette.border, background: palette.bg }}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <StateBadge label={event.initiatorLabel} tone={event.initiatorTone} />
          <span className="truncate text-[11px] text-white/80">
            {event.initiatorName}
          </span>
          <span className="shrink-0 font-mono text-[6px] text-white/25">
            #{event.sequence ?? '—'}
          </span>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <StateBadge label={event.ownershipLabel} tone={event.ownershipTone} />
          {event.sealed && (
            <StateBadge label="SEALED" tone={event.initiatorTone} />
          )}
        </div>
      </div>

      <p className="mt-1.5 line-clamp-2 text-[11px] leading-relaxed text-white/75">
        {event.action || '（无行为文本）'}
      </p>

      <InsightBlameNotice blame={event.blame} />

      <div className="mt-1 flex flex-wrap items-center gap-x-2 font-mono text-[6px] tracking-[0.08em] text-white/25">
        <span>ACTION // {event.actionType}</span>
        <span>THREAD // {event.threadId}</span>
        <span>SCENE // {event.sceneId}</span>
      </div>

      <div className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
        {event.timeColumns.map((column) => (
          <TimeColumn key={column.code} column={column} />
        ))}
      </div>

      {event.payloadTags.length > 0 && (
        <div className="mt-1.5 flex flex-wrap items-center gap-1">
          {event.payloadTags.map((tag) => (
            <span
              key={tag}
              className="rounded-sm bg-white/[0.03] px-1 py-[1px] font-mono text-[6px] text-white/30"
            >
              {tag}
            </span>
          ))}
        </div>
      )}

      <div className="mt-1.5 flex items-center justify-between gap-2 border-t border-white/[0.05] pt-1 font-mono text-[6px] tracking-[0.04em] text-white/20">
        <span className="flex min-w-0 items-center gap-1">
          <Hash size={7} />
          <span className="truncate">{event.eventIdShort}</span>
        </span>
        <span className="flex shrink-0 items-center gap-1">
          <Link2 size={7} />
          PARENT {event.causalParentShort}
        </span>
        <span className="truncate">HASH {event.recordHashShort}</span>
      </div>
    </article>
  )
}

/** 本轮事件双写：user / ai 事件同时呈现，按 initiator 强区分。 */
export default function InsightEventCards({ events, title, staleSuccess }) {
  return (
    <section aria-label="事件双写">
      <header className="flex items-center justify-between gap-2 border-b border-cyan-300/10 pb-1">
        <h3 className="font-mono text-[7px] tracking-[0.2em] text-cyan-200/45">
          EVENTS / {title}
        </h3>
        <span className="font-mono text-[6px] tracking-[0.1em] text-white/25">
          {events.length} RECORDS
        </span>
      </header>
      {staleSuccess && (
        <p className="mt-1 font-mono text-[6px] leading-relaxed text-amber-200/45">
          最新一次尝试失败，以下为上一成功轮次数据；失败详情见上方异常块。
        </p>
      )}
      <p className="mt-1 font-mono text-[6px] leading-relaxed text-white/25">
        同轮 user / ai 事件并存；ownership 与 sealed 为后端事件层写入，前端只读。
      </p>
      <div className="mt-2 space-y-2">
        {events.length > 0 ? (
          events.map((event) => <EventCard key={event.key} event={event} />)
        ) : (
          <p className="rounded-sm border border-white/[0.05] px-2 py-3 text-center font-mono text-[7px] text-white/25">
            本次记录中没有事件
          </p>
        )}
      </div>
    </section>
  )
}
