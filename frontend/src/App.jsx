import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import IntroScreen from './features/Intro/IntroScreen'
import AuthView from '@/features/Auth/AuthView'
import HubView from '@/features/Hub/HubView'
import TerminalSelectView from '@/features/Terminal/TerminalSelectView'
import ChatDashboard from '@/features/Chat/ChatDashboard'
import IdentitySetupView from '@/features/Profile/IdentitySetupView'
import UserProfileView from '@/features/Profile/UserProfileView'
import { useIdentityStore } from '@/features/Profile/stores/useIdentityStore'
import CodexView from '@/features/Codex/CodexView'
import ImportView from '@/features/Import/ImportView'
import WorldGraphView from '@/features/Graph/WorldGraphView'
import CreatorConsoleView from '@/features/Console/CreatorConsoleView'

/**
 * 顶层阶段路由
 *   intro（入场动画）→ hub（中枢大厅）
 *                      ├→ terminal_select（角色信号连接）→ chat（聊天界面）
 *                      ├→ cognition（神经测写）
 *                      └→ console（创世终端：世界树 / 档案 / 理念矩阵）
 *                         ├→ codex（完整档案库，新建实体向导仍在这里）
 *                         ├→ import（导入中心，从关系图或创世终端进入）
 *                         └→ graph（世界关系图）
 * 使用 AnimatePresence mode="wait" 串行播放退场 / 入场，避免两层界面交叠。
 */
/**
 * 子页面退场：快速淡出（0.12s），配合“星球 scale 3 淡出 + 背景变暗”，
 * 目标页从底部上浮，整段转场控制在 0.5s 内。
 */
const SUBPAGE_EXIT = {
  opacity: 0,
  y: 8,
  filter: 'blur(4px)',
  transition: { duration: 0.12, ease: 'easeOut' },
}

/**
 * Esc 返回上一级（Phase 4 路由链）。
 * terminal_select 的 Esc 由视图内部处理（先关档案 / 再退焦点 / 最后返回），
 * 这里不重复监听，避免一次 Esc 同时关弹层又跳页。
 */
const ESC_BACK = {
  auth: 'intro',
  setup: 'auth',
  profile: 'hub',
  codex: 'hub',
  import: 'codex',
  graph: 'hub',
  console: 'hub',
  chat: 'terminal_select',
}

export default function App() {
  const [stage, setStage] = useState('intro')
  // 选角 / 关系图传来的完整人物对象；terminal_select 与 graph 共用同一条数据通路。
  const [activeCharacter, setActiveCharacter] = useState(null)

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key !== 'Escape') return
      const target = ESC_BACK[stage]
      if (target) setStage(target)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [stage])

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-tech-bg font-sans text-gray-200">
      <AnimatePresence mode="wait">
        {stage === 'intro' && (
          <IntroScreen key="intro" onEnter={() => setStage('auth')} />
        )}

        {stage === 'auth' && (
          <motion.div
            key="auth"
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <AuthView
              onBack={() => setStage('intro')}
              onAuthed={() =>
                setStage(
                  useIdentityStore.getState().submittedAt ? 'hub' : 'setup',
                )
              }
            />
          </motion.div>
        )}

        {stage === 'hub' && (
          // “意识链接”需要先经过角色信号选择，再进入聊天
          <HubView
            key="hub"
            onEnterChat={() => setStage('terminal_select')}
            onEnterSetup={() =>
              setStage(
                useIdentityStore.getState().submittedAt ? 'profile' : 'setup',
              )
            }
            onEnterWorldMap={() => setStage('graph')}
            onEnterConsole={() => setStage('console')}
            onEnterCodex={() => setStage('codex')}
          />
        )}

        {stage === 'terminal_select' && (
          <motion.div
            key="terminal_select"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <TerminalSelectView
              onBack={() => setStage('hub')}
              onEnterChat={(character) => {
                setActiveCharacter(character)
                setStage('chat')
              }}
            />
          </motion.div>
        )}

        {stage === 'setup' && (
          <motion.div
            key="setup"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <IdentitySetupView
              onBack={() => setStage('auth')}
              onDone={() => setStage('hub')}
            />
          </motion.div>
        )}

        {stage === 'profile' && (
          <motion.div
            key="profile"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <UserProfileView
              onBack={() => setStage('hub')}
              onOpenSetup={() => setStage('setup')}
            />
          </motion.div>
        )}

        {stage === 'codex' && (
          <motion.div
            key="codex"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <CodexView
              onBack={() => setStage('hub')}
              onOpenImport={() => setStage('import')}
              onOpenGraph={() => setStage('graph')}
            />
          </motion.div>
        )}

        {stage === 'import' && (
          <motion.div
            key="import"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <ImportView
              onBack={() => setStage('codex')}
              onOpenCodex={() => setStage('codex')}
              onOpenGraph={() => setStage('graph')}
            />
          </motion.div>
        )}

        {stage === 'graph' && (
          <motion.div
            key="graph"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <WorldGraphView
              onBack={() => setStage('hub')}
              onOpenCodex={() => setStage('codex')}
              onOpenImport={() => setStage('import')}
              onEstablishLink={(character) => {
                // 与 terminal_select 同一条通路：写入角色后直接进聊天，跳过选角。
                setActiveCharacter(character)
                setStage('chat')
              }}
            />
          </motion.div>
        )}

        {stage === 'console' && (
          <motion.div
            key="console"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <CreatorConsoleView
              onBack={() => setStage('hub')}
              onOpenCodex={() => setStage('codex')}
              onOpenGraph={() => setStage('graph')}
            />
          </motion.div>
        )}

        {stage === 'chat' && (
          <motion.div
            key="chat"
            initial={{ opacity: 0, y: 36 }}
            animate={{ opacity: 1, y: 0 }}
            exit={SUBPAGE_EXIT}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0"
          >
            <ChatDashboard
              character={activeCharacter}
              onBack={() => setStage('terminal_select')}
              onOpenSetup={() => setStage('setup')}
            />
          </motion.div>
        )}

      </AnimatePresence>
    </div>
  )
}
