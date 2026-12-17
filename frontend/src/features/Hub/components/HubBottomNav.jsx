import { Store } from 'lucide-react'

/**
 * 右下角极简 HUD：只保留「兑换系统」。
 *
 * 进入地图的长条已删除——中心地球与地球悬浮标签已经承担该入口，
 * 底部不再有与地球重复的导航条。
 *
 * 无底板、无毛玻璃，只有一枚细线条图标 + 等宽文字，不与任何星球重叠。
 */
export default function HubBottomNav({ disabled = false, onExchange }) {
  return (
    <div className="pointer-events-none absolute bottom-4 right-4 z-[60] sm:bottom-5 sm:right-6">
      <button
        type="button"
        disabled={disabled}
        onClick={onExchange}
        className="pointer-events-auto inline-flex items-center gap-1.5 font-mono text-[9px] tracking-[0.24em] text-white/40 transition-colors hover:text-cyan-100/85 disabled:pointer-events-none disabled:opacity-30 sm:text-[10px]"
      >
        <Store size={10} strokeWidth={1.4} className="opacity-70" />
        兑换系统
      </button>
    </div>
  )
}
