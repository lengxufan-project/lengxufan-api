import { Radio, TriangleAlert } from 'lucide-react'

/**
 * 内部流水线异常：来自 useV2ChatStore.lastError。
 * 异常本身不代表 Secrets 拦截；拦截结果以 SECRETS / 红线区块的 secret_blocked 为准。
 */
export function InsightError({ error }) {
  return (
    <div className="rounded-sm border border-red-400/30 bg-red-500/[0.05] px-2.5 py-2">
      <div className="flex items-center gap-1.5">
        <TriangleAlert size={11} strokeWidth={1.7} className="text-red-300/70" />
        <span className="font-mono text-[8px] tracking-[0.14em] text-red-200/85">
          {error.headline}
        </span>
        <span className="ml-auto font-mono text-[6px] tracking-[0.06em] text-red-200/35">
          {error.turnId}
        </span>
      </div>
      <p className="mt-1 break-all font-mono text-[8px] leading-relaxed text-red-100/70">
        {error.message}
      </p>
      <p className="mt-1 font-mono text-[6px] tracking-[0.04em] text-red-200/35">
        AT {error.occurredAt}
      </p>
      <p className="mt-1.5 border-t border-red-300/10 pt-1 font-mono text-[6px] leading-relaxed text-red-200/40">
        这是内部流水线异常，不可直接归因为 Secrets 拦截；
        拦截结果以 SECRETS / 红线区块的 secret_blocked 为准，请检查服务端流水线日志。
      </p>
    </div>
  )
}

/** 无任何 v2 记录时的明确占位（不是错误态）。 */
export default function InsightPlaceholder() {
  return (
    <div className="flex flex-col items-center gap-2 px-3 py-6 text-center">
      <span className="flex h-9 w-9 items-center justify-center rounded-full border border-cyan-300/12 text-cyan-200/25">
        <Radio size={14} strokeWidth={1.6} />
      </span>
      <p className="font-mono text-[8px] tracking-[0.12em] text-cyan-100/40">
        NO V2 RECORD / 暂无本轮记录
      </p>
      <p className="max-w-[240px] font-mono text-[6px] leading-relaxed tracking-[0.04em] text-white/25">
        发起一次对话后，这里将展示 user / ai 双事件、双时态、认知置信度与秘密持有标记。
        面板只读，不发起请求。
      </p>
    </div>
  )
}
