import { Eye } from 'lucide-react'
import RoleToggle from '@/components/RoleToggle'
import { useChatStore } from '../../stores/useChatStore'
import { useActiveCharacter } from '../../stores/useActiveCharacter'
import { useSystemStore } from '@/store/useSystemStore'
import { useUserStore } from '@/store/useUserStore'
import Avatar from './Avatar'
import TraceIcon from './TraceIcon'
import V2StatusBar from './V2StatusBar'

const STATUS_TEXT = {
  idle: '在线',
  loading: '连接中…',
  ready: '在线 · 后端',
  fallback: '离线 · 演示模式',
}

/** 【SYSTEM ASSIST】微型开关：只控制系统辅助信息，不影响聊天本身。 */
function SystemAssistSwitch({ enabled, onToggle }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={enabled}
      aria-label="系统辅助"
      title={enabled ? '系统辅助已开启' : '系统辅助已关闭'}
      onClick={onToggle}
      className="group flex h-8 shrink-0 items-center gap-2 rounded-sm border px-2 transition-all duration-300 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-cyan-300/60"
      style={{
        borderColor: enabled ? 'rgba(125,232,255,0.32)' : 'rgba(255,255,255,0.12)',
        background: enabled
          ? 'linear-gradient(90deg, rgba(56,189,248,0.1), rgba(125,232,255,0.04))'
          : 'rgba(255,255,255,0.025)',
        boxShadow: enabled
          ? '0 0 16px rgba(56,189,248,0.16), inset 0 0 12px rgba(125,232,255,0.06)'
          : 'none',
      }}
    >
      <span
        className="hidden font-mono text-[7px] tracking-[0.16em] sm:inline"
        style={{
          color: enabled ? 'rgba(214,252,255,0.9)' : 'rgba(148,163,184,0.55)',
          textShadow: enabled ? '0 0 9px rgba(125,232,255,0.6)' : 'none',
        }}
      >
        [SYSTEM ASSIST]
      </span>
      <span
        className="font-mono text-[7px] tracking-[0.14em] sm:hidden"
        style={{ color: enabled ? 'rgba(214,252,255,0.85)' : 'rgba(148,163,184,0.5)' }}
      >
        [SA]
      </span>

      <span
        aria-hidden
        className="relative h-[14px] w-7 shrink-0 rounded-full border transition-all duration-300"
        style={{
          borderColor: enabled ? 'rgba(125,232,255,0.5)' : 'rgba(255,255,255,0.12)',
          background: enabled
            ? 'linear-gradient(90deg, rgba(56,189,248,0.24), rgba(125,232,255,0.42))'
            : 'rgba(255,255,255,0.04)',
          boxShadow: enabled ? '0 0 10px rgba(125,232,255,0.3)' : 'none',
        }}
      >
        <span
          className="absolute top-1/2 h-2.5 w-2.5 -translate-y-1/2 rounded-full transition-all duration-300"
          style={{
            left: enabled ? '15px' : '1px',
            background: enabled
              ? 'rgba(214,252,255,0.98)'
              : 'rgba(148,163,184,0.5)',
            boxShadow: enabled ? '0 0 7px rgba(125,232,255,0.9)' : 'none',
          }}
        />
      </span>
    </button>
  )
}

/**
 * 聊天顶栏：角色状态 + 系统辅助开关 + 透视抽屉 / 溯源入口。
 * 下方 V2 状态条只读 /api/v2/state，不推进场景钟。
 */
export default function ChatHeader({ onOpenInsight, onOpenSetup }) {
  const status = useChatStore((state) => state.status)
  const setProfile = useChatStore((state) => state.setProfile)
  const setView = useChatStore((state) => state.setView)
  const auxiliaryEnabled = useSystemStore((state) => state.auxiliaryEnabled)
  const toggleAuxiliary = useSystemStore((state) => state.toggleAuxiliary)
  const role = useUserStore((state) => state.role)
  const character = useActiveCharacter((state) => state.character)
  const displayName = character?.name || '冷旭帆'

  return (
    <>
      <header className="flex h-16 shrink-0 items-center justify-between gap-3 border-b border-cyan-300/10 bg-white/[0.015] px-4 backdrop-blur-sm">
        <div className="flex min-w-0 items-center gap-3">
          <Avatar
            name={displayName}
            size="md"
            onClick={() => setProfile('ai')}
          />
          <div className="min-w-0 leading-tight">
            <p className="truncate text-sm font-medium text-white">{displayName}</p>
            <p
              className={`truncate text-xs ${
                status === 'fallback'
                  ? 'text-amber-400/80'
                  : status === 'loading'
                    ? 'text-gray-400'
                    : 'text-emerald-400'
              }`}
            >
              {STATUS_TEXT[status] || STATUS_TEXT.idle}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <RoleToggle className="hidden sm:flex" />
          <SystemAssistSwitch
            enabled={auxiliaryEnabled}
            onToggle={toggleAuxiliary}
          />
          <button
            type="button"
            onClick={onOpenInsight}
            title="打开系统透视抽屉"
            className="flex items-center gap-1.5 rounded-sm border border-cyan-400/25 bg-cyan-500/5 px-3 py-1.5 text-[11px] font-medium text-cyan-200/85 transition-colors hover:border-cyan-300/50 hover:bg-cyan-500/15 hover:text-white"
          >
            <Eye size={13} strokeWidth={1.8} />
            <span>透视</span>
          </button>
          {/* 完整推演日志入口：user 视角隐藏 */}
          {role === 'admin' && (
            <button
              type="button"
              onClick={() => setView('history')}
              title="心智推演 / 溯源"
              className="flex items-center gap-1.5 rounded-sm border border-blue-500/30 bg-blue-600/10 px-3 py-1.5 text-[11px] font-medium text-blue-200/90 transition-colors hover:border-blue-400/50 hover:bg-blue-600/25 hover:text-white"
            >
              <TraceIcon />
              <span>溯源</span>
            </button>
          )}
        </div>
      </header>

      <V2StatusBar onOpenSetup={onOpenSetup} />
    </>
  )
}
