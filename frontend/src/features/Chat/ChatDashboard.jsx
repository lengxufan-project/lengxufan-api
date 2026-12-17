import { useEffect } from 'react'
import { Unplug } from 'lucide-react'
import { useChatStore } from './stores/useChatStore'
import { useActiveCharacter } from './stores/useActiveCharacter'
import ProfileDrawer from './components/profile/ProfileDrawer'
import AnnotationView from './views/AnnotationView'
import ChatView from './views/ChatView'
import HistoryView from './views/HistoryView'
import TraceView from './views/TraceView'

// 主界面：纯粹的聊天软件，多个视图互斥渲染，绝不重叠。
export default function ChatDashboard({ character, onBack, onOpenSetup }) {
  const currentView = useChatStore((s) => s.currentView)
  const activeProfile = useChatStore((s) => s.activeProfile)
  const setProfile = useChatStore((s) => s.setProfile)
  const initialize = useChatStore((s) => s.initialize)
  const setCharacter = useActiveCharacter((s) => s.setCharacter)

  // 应用启动：请求 /api/state；失败时 store 会静默保留 Mock 数据
  useEffect(() => {
    initialize()
  }, [initialize])

  // 把选角 / 关系图传来的人物对象写入全局状态，发送层据此决定 char_id。
  useEffect(() => {
    if (character) setCharacter(character)
  }, [character, setCharacter])

  const sessionLabel = character?.name || '未接入目标'

  return (
    <div className="flex h-full w-full flex-col bg-[#050608] text-white">
      {/* 全局断开栏：任何内嵌视图下都可返回中枢，不改变聊天 store 状态 */}
      <div className="relative z-30 flex h-11 shrink-0 items-center justify-between border-b border-white/10 bg-black/40 px-3 backdrop-blur-sm">
        <button
          type="button"
          onClick={onBack}
          className="flex items-center gap-2 rounded-md border border-white/10 px-2.5 py-1.5 font-mono text-[10px] tracking-[0.16em] text-gray-400 transition-colors hover:border-red-400/40 hover:bg-red-500/10 hover:text-red-200"
        >
          <Unplug size={13} strokeWidth={1.8} />
          <span>DISCONNECT</span>
          <span className="text-gray-600">/</span>
          <span>返回中枢</span>
        </button>
        <span className="hidden font-mono text-[9px] tracking-[0.2em] text-gray-600 sm:inline">
          SESSION // {sessionLabel}
        </span>
      </div>

      <div className="relative min-h-0 flex-1">
        {currentView === 'chat' && (
          <ChatView onBack={onBack} onOpenSetup={onOpenSetup} />
        )}
        {currentView === 'history' && <HistoryView />}
        {currentView === 'trace' && <TraceView />}
        {currentView === 'annotate' && <AnnotationView />}

        {/* 人物档案大画幅抽屉：全局覆盖（点头像触发） */}
        {activeProfile && (
          <ProfileDrawer role={activeProfile} onClose={() => setProfile(null)} />
        )}
      </div>
    </div>
  )
}
