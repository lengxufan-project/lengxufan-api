import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, X } from 'lucide-react'
import { useChatStore } from '../../stores/useChatStore'
import { useV2StateStore } from '../../stores/useV2StateStore'
import useInsightModel from '../../utils/useInsightModel'
import InsightDrawerBody from './InsightDrawerBody'

const DRAWER_EASE = [0.22, 1, 0.36, 1]

/**
 * 系统透视右侧抽屉。
 *
 * 打开方式：顶栏「透视」按钮或单击 AI 气泡（气泡可携带 turnId）。
 * 数据只读消费 useV2ChatStore + useV2StateStore，不发起请求、不推进场景钟。
 */
export default function SystemInsightPanel({ onAction }) {
  const open = useChatStore((state) => state.insightOpen)
  const closeInsight = useChatStore((state) => state.closeInsight)
  const snapshot = useV2StateStore((state) => state.snapshot)
  const model = useInsightModel()

  // 只认真实字段：后端未提供杀意时不要拿 0 冒充，也不出现建议按钮。
  // 后端真实字段是 public_attributes（下划线命名），不再保留 camelCase 别名。
  const rawHostility = snapshot?.character?.public_attributes?.hostility
  const hostilityKnown =
    typeof rawHostility === 'number' ||
    (typeof rawHostility === 'string' && rawHostility.trim() !== '')
  const hostility = Number(rawHostility)
  const showRetreat =
    hostilityKnown && Number.isFinite(hostility) && hostility > 80

  const guardLabel = model.hasTurn
    ? model.redline.headline
    : '本轮尚未产生拦截状态'

  return (
    <AnimatePresence>
      {open && (
        <motion.button
          key="insight-overlay"
          type="button"
          aria-label="关闭系统透视"
          onClick={closeInsight}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25 }}
          className="fixed inset-0 z-40 cursor-default bg-black/45 backdrop-blur-[2px]"
        />
      )}

      {open && (
        <motion.aside
          key="insight-drawer"
          aria-label="系统透视面板"
          initial={{ x: '100%' }}
          animate={{ x: 0 }}
          exit={{ x: '100%' }}
          transition={{ duration: 0.32, ease: DRAWER_EASE }}
          className="fixed inset-y-0 right-0 z-50 flex w-[92vw] max-w-[380px] flex-col border-l border-cyan-300/15 bg-[#060b12]/92 shadow-[-12px_0_40px_rgba(0,0,0,0.45)] backdrop-blur-xl"
        >
          <header className="shrink-0 border-b border-cyan-300/10 px-3 py-2.5">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-mono text-[8px] tracking-[0.18em] text-cyan-200/55">
                  SYSTEM INSIGHT // READ ONLY
                </p>
                <p className="mt-0.5 text-sm font-medium text-white">
                  {model.hasTurn ? '本轮透视' : '快照透视'}
                </p>
              </div>
              <button
                type="button"
                onClick={closeInsight}
                aria-label="关闭系统透视"
                className="rounded-sm border border-white/10 p-1 text-white/45 transition-colors hover:border-white/25 hover:text-white"
              >
                <X size={14} strokeWidth={1.8} />
              </button>
            </div>

            <p className="mt-1.5 truncate font-mono text-[8px] text-white/35">
              {model.hasRecord
                ? `EVENTS ${model.summary.eventCount} · CONF ${model.summary.topConfidenceText} · ${guardLabel}`
                : '暂无快照或对话记录'}
            </p>
          </header>

          <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
            <InsightDrawerBody model={model} />
          </div>

          {/* 行动建议：仅当快照里真有大杀意字段且 > 80 时出现 */}
          {showRetreat && (
            <section className="shrink-0 border-t border-rose-400/25 bg-rose-500/[0.045] px-3 py-2.5">
              <p className="flex items-center gap-1.5 font-mono text-[8px] tracking-[0.18em] text-rose-200/65">
                <AlertTriangle size={10} strokeWidth={1.8} />
                行动建议 // ACTION
              </p>
              <p className="mt-1 text-[10px] leading-relaxed text-rose-100/60">
                检测到目标杀意 {Math.round(hostility)}，继续接触风险过高。
              </p>
              <button
                type="button"
                onClick={() => onAction?.('（后退一步）')}
                className="mt-2 w-full rounded-sm border border-rose-400/55 bg-rose-500/15 py-2 font-mono text-[11px] tracking-[0.22em] text-rose-50 transition-colors hover:border-rose-300/80 hover:bg-rose-500/25 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-rose-300/70"
              >
                [ 紧急脱离 ]
              </button>
            </section>
          )}

          <footer className="shrink-0 border-t border-cyan-300/10 px-3 py-1.5">
            <p className="font-mono text-[7px] tracking-[0.1em] text-white/20">
              SOURCE // /api/v2/state · /api/v2/chat · 未接入项不补造数值
            </p>
          </footer>
        </motion.aside>
      )}
    </AnimatePresence>
  )
}
