import { Loader2, RefreshCw } from 'lucide-react'
import WorldSyncResult from '@/features/Codex/WorldSyncResult'
import useWorldSync from '../hooks/useWorldSync'

const TONE = {
  synced: { dot: 'bg-emerald-400/80', text: '已同步', color: 'text-emerald-200/70' },
  changed: { dot: 'bg-amber-400/80', text: '有外部修改', color: 'text-amber-200/75' },
  notReady: { dot: 'bg-amber-400/60', text: '同步能力待后端上线', color: 'text-amber-200/70' },
  error: { dot: 'bg-red-400/80', text: '同步失败', color: 'text-red-300/75' },
}

/** 同步状态灯 + 可选自动检测（5 秒周期，默认关闭）+ 同步本地最新修改。 */
export default function SyncStatusBar({ onSynced }) {
  const sync = useWorldSync(onSynced)
  const tone = TONE[sync.status] || TONE.synced
  // 只有后端真的返回 rescan 式统计时才展示明细，避免用 0 冒充同步结果。
  const hasStats =
    sync.result &&
    ['scanned', 'added', 'updated', 'unchanged'].some(
      (key) => typeof sync.result[key] === 'number',
    )

  return (
    <div className="flex flex-col items-end gap-1">
      {sync.syncing && (
        <div className="h-[2px] w-full overflow-hidden rounded-full bg-white/[0.06]">
          <div className="h-full w-1/3 animate-pulse rounded-full bg-cyan-400/70" />
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        <span className="inline-flex items-center gap-1.5">
          <span className={`h-1.5 w-1.5 rounded-full ${tone.dot}`} />
          <span className={`font-mono text-[9px] ${tone.color}`}>
            {sync.status === 'changed'
              ? `有外部修改（${sync.changedCount} 个文件）`
              : tone.text}
          </span>
        </span>
        <label className="flex cursor-pointer items-center gap-1 font-mono text-[9px] text-white/40">
          <input
            type="checkbox"
            checked={sync.autoDetect}
            onChange={(event) => sync.toggleAuto(event.target.checked)}
            className="h-3 w-3 accent-cyan-400"
          />
          自动检测（5 秒周期）
        </label>
        <button
          type="button"
          disabled={sync.syncing}
          onClick={sync.sync}
          className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-[2px] text-[9px] text-cyan-100/80 disabled:opacity-40"
        >
          {sync.syncing ? (
            <Loader2 size={9} strokeWidth={1.8} className="animate-spin" />
          ) : (
            <RefreshCw size={9} strokeWidth={1.8} />
          )}
          同步本地最新修改
        </button>
      </div>

      {sync.error && sync.status !== 'notReady' && (
        <p className="text-[9px] text-red-300/75">同步失败：{sync.error}</p>
      )}
      {sync.status === 'notReady' && (
        <p className="text-[9px] text-amber-200/70">同步能力待后端上线</p>
      )}
      {hasStats && (
        <div className="w-full max-w-md">
          <WorldSyncResult result={sync.result} />
        </div>
      )}
      <p className="font-mono text-[8px] text-white/25">
        仅在开启自动检测时每 5 秒查询一次变更；同步周期内不等于实时监听。
      </p>
    </div>
  )
}
