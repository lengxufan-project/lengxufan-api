import { useEffect } from 'react'
import { ChevronDown, Play, RefreshCw } from 'lucide-react'
import { useWorldEventsStore } from './stores/useWorldEventsStore'

function asList(value) {
  return Array.isArray(value) ? value : []
}

function SkippedRules({ skipped }) {
  if (!skipped.length) return null
  return (
    <div className="mt-1.5 rounded-sm border border-amber-300/20 bg-amber-400/5 px-2 py-1.5">
      <p className="font-mono text-[8px] tracking-[0.1em] text-amber-200/60">
        被跳过规则
      </p>
      {skipped.map((item, index) => (
        <p key={index} className="mt-0.5 text-[9px] leading-relaxed text-amber-100/60">
          {typeof item === 'string'
            ? item
            : `${item.rule_id || item.id || '规则'}：${item.reason || item.message || '未说明原因'}`}
        </p>
      ))}
    </div>
  )
}

/**
 * 世界事件流（模块 C）。
 *
 * 独立组件，不写入 useV2ChatStore；与聊天事件链是两条独立数据流。
 * 仅 admin 视角渲染（完整推演日志入口对 user 隐藏）。
 */
export default function WorldEventsPanel({ collapsed, onToggle }) {
  const items = useWorldEventsStore((state) => state.items)
  const total = useWorldEventsStore((state) => state.total)
  const loading = useWorldEventsStore((state) => state.loading)
  const evaluating = useWorldEventsStore((state) => state.evaluating)
  const error = useWorldEventsStore((state) => state.error)
  const lastEvaluation = useWorldEventsStore((state) => state.lastEvaluation)
  const loadEvents = useWorldEventsStore((state) => state.loadEvents)
  const evaluate = useWorldEventsStore((state) => state.evaluate)

  useEffect(() => {
    loadEvents()
  }, [loadEvents])

  const newEvents = lastEvaluation
    ? asList(lastEvaluation.items || lastEvaluation.events)
    : []
  const skipped = lastEvaluation
    ? asList(
        lastEvaluation.skipped_rules ||
          lastEvaluation.skipped ||
          lastEvaluation.skippedRules,
      )
    : []
  const noHit = Boolean(lastEvaluation) && newEvents.length === 0

  return (
    <section className="shrink-0 border-t border-white/[0.08]">
      <button
        type="button"
        onClick={onToggle}
        className="flex w-full items-center justify-between px-3 py-1.5 text-left"
      >
        <span className="font-mono text-[8px] tracking-[0.16em] text-cyan-200/45">
          WORLD EVENTS // {total}
        </span>
        <ChevronDown
          size={12}
          strokeWidth={1.8}
          className={`text-white/35 transition-transform ${collapsed ? '-rotate-90' : ''}`}
        />
      </button>

      {!collapsed && (
        <div className="max-h-[220px] overflow-y-auto px-3 pb-2">
          <div className="mb-1.5 flex items-center gap-1.5">
            <button
              type="button"
              onClick={evaluate}
              disabled={evaluating}
              className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 bg-cyan-400/10 px-2 py-[2px] text-[9px] text-cyan-100 disabled:opacity-40"
            >
              <Play size={9} strokeWidth={2} />
              {evaluating ? '推演中…' : '立即推演'}
            </button>
            <button
              type="button"
              onClick={loadEvents}
              aria-label="刷新事件流"
              className="text-white/35 hover:text-white/70"
            >
              <RefreshCw size={10} strokeWidth={1.8} />
            </button>
          </div>

          {error && (
            <p className="mb-1.5 text-[9px] text-amber-200/65">{error}</p>
          )}

          {noHit && (
            <p className="mb-1.5 rounded-sm border border-white/[0.06] px-2 py-1.5 text-[9px] leading-relaxed text-white/45">
              未命中任何规则（可能缺少道德 / 资源属性）。
            </p>
          )}
          <SkippedRules skipped={skipped} />

          {loading && <p className="text-[9px] text-white/30">读取事件流…</p>}
          {!loading && items.length === 0 && !noHit && (
            <p className="text-[9px] leading-relaxed text-white/30">
              暂无世界事件。事件流独立于聊天事件链。
            </p>
          )}

          {items.map((event) => (
            <div
              key={event.event_id || `${event.rule_id}-${event.tick}`}
              className="mb-1 rounded-sm border border-white/[0.06] px-2 py-1.5"
            >
              <div className="flex items-baseline justify-between gap-2">
                <p className="min-w-0 truncate text-[9px] text-cyan-200/60">
                  {asList(event.participants)
                    .map((person) => person.name || person.entity_id)
                    .join(' · ') || '无参与者'}
                </p>
                <span className="shrink-0 font-mono text-[8px] text-white/25">
                  tick {event.tick ?? '—'}
                </span>
              </div>
              <p className="mt-0.5 text-[10px] leading-relaxed text-white/65">
                {event.narrative || '（无叙事文本）'}
              </p>
              <p className="mt-0.5 font-mono text-[8px] leading-relaxed text-white/25">
                成因：{asList(event.causes).length
                  ? asList(event.causes).map((cause) => (typeof cause === 'string' ? cause : cause.summary || cause.id || '—')).join(' / ')
                  : '无成因记录'}
              </p>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
