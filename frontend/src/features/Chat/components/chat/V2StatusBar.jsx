import { useEffect } from 'react'
import { MapPin } from 'lucide-react'
import { useLatestV2ChatRecord } from '../../stores/useV2ChatStore'
import { useV2StateStore } from '../../stores/useV2StateStore'
import { formatEventTime } from '../../utils/v2InsightFormat'
import { useUserStore } from '@/store/useUserStore'

const MOVE_OPTIONS = ['食堂', '医务室', '宿舍', '307室']

function StatusField({ label, value, tone = 'text-white/70' }) {
  return (
    <span className="flex shrink-0 items-baseline gap-1">
      <span className="font-mono text-[8px] tracking-[0.12em] text-white/25">
        {label}
      </span>
      <span className={`max-w-[140px] truncate text-[10px] ${tone}`}>{value}</span>
    </span>
  )
}

/**
 * 顶栏状态条：只读消费 useV2StateStore 的 /api/v2/state 快照。
 *
 * - 404 / notready：提示尚未建立用户实体，引导 setup，不显示红色错误；
 * - 移动菜单：只更新本地待发地点（pendingLocation），不立即发请求；
 * - 送礼：后端无接口，按钮保持 disabled 并标注“未接入”。
 */
export default function V2StatusBar({ onOpenSetup }) {
  const snapshot = useV2StateStore((state) => state.snapshot)
  const status = useV2StateStore((state) => state.status)
  const error = useV2StateStore((state) => state.error)
  const pendingLocation = useV2StateStore((state) => state.pendingLocation)
  const loadState = useV2StateStore((state) => state.loadState)
  const setPendingLocation = useV2StateStore(
    (state) => state.setPendingLocation,
  )
  const clearPendingLocation = useV2StateStore(
    (state) => state.clearPendingLocation,
  )
  const record = useLatestV2ChatRecord()
  const role = useUserStore((state) => state.role)

  useEffect(() => {
    loadState()
  }, [loadState])

  const scene = snapshot?.scene || record?.scene || null
  const character = snapshot?.character || record?.character || null
  const location = scene?.location || '—'
  const narrativeTime = scene?.narrativeTime
    ? formatEventTime(scene.narrativeTime)
    : '—'
  // 缺失能力档位时显示“普通”，绝不渲染 undefined。
  const capabilityTier =
    character?.publicAttributes?.capability_tier || '普通'
  const mainlineActive =
    scene?.mainlineStatus === 'active' && Boolean(scene?.mainlineGoal)
  const mainlineText = mainlineActive
    ? scene.mainlineGoal
    : '无进行中主线'

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-b border-cyan-300/10 bg-white/[0.008] px-4 py-1.5">
      <StatusField label="LOCATION" value={location} />
      <StatusField label="TIME" value={narrativeTime} />
      <StatusField label="ABILITY" value={capabilityTier} />

      <span className="flex min-w-0 items-baseline gap-1">
        <span className="shrink-0 font-mono text-[8px] tracking-[0.12em] text-cyan-200/40">
          MAINLINE
        </span>
        <span
          className={`max-w-[220px] truncate text-[10px] ${
            mainlineActive
              ? 'font-medium text-cyan-200'
              : 'text-white/30'
          }`}
          title={mainlineText}
        >
          {mainlineText}
        </span>
      </span>

      {status === 'notready' && (
        <span className="flex items-center gap-1.5">
          <span className="text-[10px] text-amber-200/70">尚未建立用户实体</span>
          {onOpenSetup && (
            <button
              type="button"
              onClick={onOpenSetup}
              className="rounded-sm border border-amber-300/25 px-1.5 py-[1px] text-[10px] text-amber-100/80 hover:border-amber-300/50"
            >
              前往初始化
            </button>
          )}
        </span>
      )}
      {status === 'error' && (
        <span className="text-[10px] text-amber-200/60" title={error || ''}>
          状态快照不可用
        </span>
      )}
      {status === 'fallback' && role === 'admin' && (
        <span className="text-[9px] text-white/22">
          当前使用沙盒预览数据，请前往后台初始化
        </span>
      )}

      <span className="ml-auto flex flex-wrap items-center gap-1.5">
        {pendingLocation ? (
          <span className="flex items-center gap-1 text-[10px] text-cyan-200/70">
            <MapPin size={9} strokeWidth={1.8} />
            待发送地点：{pendingLocation}
            <button
              type="button"
              onClick={clearPendingLocation}
              className="text-white/35 hover:text-white/70"
              aria-label="清除待发送地点"
            >
              ×
            </button>
          </span>
        ) : (
          <span className="text-[9px] text-white/20">移动将在下一轮生效</span>
        )}

        {MOVE_OPTIONS.map((option) => (
          <button
            key={option}
            type="button"
            onClick={() => setPendingLocation(option)}
            className={`rounded-sm border px-1.5 py-[1px] text-[10px] transition-colors ${
              pendingLocation === option
                ? 'border-cyan-300/50 bg-cyan-400/10 text-cyan-100'
                : 'border-cyan-300/15 text-white/45 hover:border-cyan-300/35 hover:text-white/75'
            }`}
          >
            {option}
          </button>
        ))}

        <button
          type="button"
          disabled
          title="送礼未接入后端接口"
          className="cursor-not-allowed rounded-sm border border-white/10 px-1.5 py-[1px] text-[10px] text-white/25"
        >
          送礼 · 未接入
        </button>
      </span>
    </div>
  )
}
