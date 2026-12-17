import { useState } from 'react'
import { HelpCircle } from 'lucide-react'
import ConsoleGuide from './ConsoleGuide'
import { listPanelSlots } from './panelSlots'

/**
 * 右栏操作面板：由 `panelSlots.js` 注册表驱动，按数组顺序渲染。
 * 新增「修仙模块」「异能模块」只需注册插槽，不改本组件与主视图。
 */
export default function ConsoleRightPane({
  onOpenGraph,
  onRefresh,
  entity,
  resolveWikiLink,
}) {
  const [guideOpen, setGuideOpen] = useState(false)
  const slots = listPanelSlots({ onOpenGraph, onRefresh, entity, resolveWikiLink })

  return (
    <section className="flex h-full min-h-0 w-full flex-col">
      <div className="flex shrink-0 items-center gap-2 border-b border-white/[0.06] px-3 py-2">
        <p className="font-mono text-[9px] tracking-[0.18em] text-white/35">
          TOOLS // 操作面板
        </p>
        <button
          type="button"
          onClick={() => setGuideOpen((previous) => !previous)}
          className="ml-auto inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-[2px] text-[9px] text-cyan-100/80 hover:border-cyan-300/55"
        >
          <HelpCircle size={10} strokeWidth={1.8} />
          {guideOpen ? '收起指南' : '？操作指南'}
        </button>
      </div>

      {guideOpen && <ConsoleGuide />}

      {slots.map((slot) => {
        const SlotComponent = slot.component
        return <SlotComponent key={slot.id} {...slot.resolvedProps} />
      })}
    </section>
  )
}
