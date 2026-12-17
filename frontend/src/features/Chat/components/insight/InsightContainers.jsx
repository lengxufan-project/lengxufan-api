import { SOURCE_META } from '../../utils/insightContainerDefs'

function ContainerItem({ item }) {
  const meta = SOURCE_META[item.source]
  const muted = item.source === 'none'

  return (
    <div
      className={`min-w-0 rounded-sm border border-white/[0.06] px-2 py-1.5 ${
        muted ? 'bg-transparent' : 'bg-white/[0.012]'
      }`}
    >
      <div className="flex items-center gap-1">
        <span className={`h-1 w-1 shrink-0 rounded-full ${meta.dot}`} />
        <p className="truncate font-mono text-[8px] tracking-[0.06em] text-white/45">
          {item.name}
        </p>
        <span className={`ml-auto shrink-0 font-mono text-[8px] ${meta.tone}`}>
          {meta.label}
        </span>
      </div>
      <p
        className={`mt-0.5 truncate text-[10px] ${
          muted ? 'text-white/25' : 'text-white/80'
        }`}
        title={item.value}
      >
        {item.value}
      </p>
      {item.note && (
        <p className="mt-0.5 truncate font-mono text-[7px] text-white/25">
          {item.note}
        </p>
      )}
    </div>
  )
}

/**
 * 24 容器三态总览（只展示真实来源 / 推导 / 未接入）。
 * 不伪造数值：无来源容器显示“未接入”，推导项在标签与备注里明示。
 */
export default function InsightContainers({ containers }) {
  if (!containers) return null

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <p className="font-mono text-[8px] tracking-[0.16em] text-cyan-200/55">
          CONTAINERS // 24
        </p>
        <p className="font-mono text-[7px] text-white/30">
          真实 {containers.counts.real} · 推导 {containers.counts.derived} · 未接入{' '}
          {containers.counts.none}
        </p>
      </div>

      {containers.groups.map((group) => (
        <div key={group.id}>
          <p className="mb-1 font-mono text-[7px] tracking-[0.12em] text-white/25">
            {group.id}组 · {group.name}
          </p>
          <div className="grid grid-cols-2 gap-1">
            {group.items.map((item) => (
              <ContainerItem key={item.key} item={item} />
            ))}
          </div>
        </div>
      ))}

      <p className="font-mono text-[7px] leading-relaxed text-white/20">
        未接入项：关系 / 能力 / 门槛 / 意图 / 情绪 / 同步引擎等，后端当前无可读接口。
      </p>
    </div>
  )
}
