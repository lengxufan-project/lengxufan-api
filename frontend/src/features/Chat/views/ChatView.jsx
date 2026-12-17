import { AnimatePresence, motion } from 'framer-motion'
import { useChatStore } from '../stores/useChatStore'
import { useV2StateStore } from '../stores/useV2StateStore'
import { useSystemStore } from '@/store/useSystemStore'
import useChatSender from '../utils/useChatSender'
import ChatHeader from '../components/chat/ChatHeader'
import ChatInput from '../components/chat/ChatInput'
import MessageList from '../components/chat/MessageList'
import BattleHUD from '../components/battle/BattleHUD'
import SystemInsightPanel from '../components/insight/SystemInsightPanel'

/**
 * 聊天 / 博弈主视图：顶栏、消息流、输入框与系统侦测面板。
 *
 * - 顶栏：角色状态、系统辅助开关、透视抽屉与溯源入口；
 * - 单击 AI 气泡打开系统透视抽屉；双击进入溯源 / 批注；
 * - 系统透视抽屉为右侧覆盖层，由 useChatStore.insightOpen 控制。
 */
export default function ChatView({ onBack, onOpenSetup }) {
  const messages = useChatStore((s) => s.messages)
  const openTrace = useChatStore((s) => s.openTrace)
  const openAnnotate = useChatStore((s) => s.openAnnotate)
  const openInsight = useChatStore((s) => s.openInsight)
  const setProfile = useChatStore((s) => s.setProfile)
  const auxiliaryEnabled = useSystemStore((s) => s.auxiliaryEnabled)
  const snapshot = useV2StateStore((s) => s.snapshot)

  // 侦测面板只消费真实快照字段；缺失时由 BattleHUD 显示占位「—」。
  const character = snapshot?.character || null
  const attributes = character?.publicAttributes || {}
  const target = {
    name: character?.name || '冷旭帆',
    codename: attributes.codename || attributes.code || 'UNKNOWN',
    emotionValue: attributes.emotion_value ?? attributes.emotionValue,
    hostility: attributes.hostility,
    vigilance: attributes.vigilance,
  }

  const { input, setInput, typing, streamText, signalLost, send } = useChatSender(messages)

  // 单击 AI 气泡：打开透视抽屉（本轮记录优先）
  const handleBubbleClick = (message) => {
    if (message.role === 'user') return
    openInsight(message.turnId)
  }

  // 双击用户气泡：标注真实意图；双击 AI 气泡：进入溯源
  const handleBubbleDoubleClick = (message) => {
    if (message.role === 'user') {
      openAnnotate(message.turnId)
      return
    }
    openTrace(message.turnId, 'chat')
  }

  // 点头像：打开对应角色的人物档案
  const handleAvatarClick = (message) => {
    setProfile(message.role === 'user' ? 'user' : 'ai')
  }

  return (
    <section className="relative flex h-full min-h-0 flex-col lg:flex-row">
      {/* 全息 Toast：请求失败时亮起 3 秒，随后本地 Mock 回复接管 */}
      <AnimatePresence>
        {signalLost && (
          <motion.div
            key="signal-lost"
            role="status"
            aria-live="polite"
            initial={{ opacity: 0, y: -10, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.98 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
            className="pointer-events-none absolute left-1/2 top-16 z-50 -translate-x-1/2 whitespace-nowrap border border-amber-300/35 px-5 py-2"
            style={{
              boxShadow:
                '0 0 18px rgba(251,191,36,0.18), inset 0 0 20px rgba(251,191,36,0.06)',
              clipPath:
                'polygon(10px 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%, 0 10px)',
            }}
          >
            <span className="font-mono text-[11px] tracking-[0.22em] text-amber-100/90">
              信号丢失
            </span>
            <span className="ml-2 text-[10px] tracking-[0.08em] text-amber-100/45">
              3 秒后切换本地推演
            </span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 左侧：对话主链路 */}
      <div className="flex min-h-0 flex-1 flex-col">
        <ChatHeader
          onOpenInsight={() => openInsight()}
          onOpenSetup={onOpenSetup}
        />

        <MessageList
          messages={messages}
          typing={typing}
          streamText={streamText}
          onBubbleClick={handleBubbleClick}
          onBubbleDoubleClick={handleBubbleDoubleClick}
          onAvatarClick={handleAvatarClick}
          auxiliaryEnabled={auxiliaryEnabled}
        />

        <ChatInput value={input} onChange={setInput} onSend={send} />
      </div>

      {/* 右侧：极简全息侦测面板（透视抽屉独立为 fixed 覆盖层） */}
      <div className="flex shrink-0 flex-col lg:min-h-0 lg:w-[318px]">
        <BattleHUD
          auxiliaryEnabled={auxiliaryEnabled}
          target={target}
          onEmergencyDisconnect={onBack}
          className="border-t lg:min-h-0 lg:flex-1 lg:border-t-0"
        />
      </div>

      {/* 行动建议：填入固定台词并立即走现有发送流程（一键紧急脱离） */}
      <SystemInsightPanel
        onAction={(text) => {
          setInput(text)
          send(text)
        }}
      />
    </section>
  )
}
