import { buildTurnTrace } from '@mock/chatData'
import { useChatStore } from '../stores/useChatStore'
import useIntentEditor from '../utils/useIntentEditor'
import AiDeltaPanel from '../components/trace/AiDeltaPanel'
import TraceAllContainers from '../components/trace/TraceAllContainers'
import TraceDialogue from '../components/trace/TraceDialogue'
import UserIntentPanel from '../components/trace/UserIntentPanel'

/**
 * 溯源视图：只负责顶栏、返回、当前轮次选取与四个面板的拼装。
 * 对话回放 / AI 认知 / 我的意图 / 24 容器分别由独立组件渲染。
 */
export default function TraceView() {
  const activeTurnId = useChatStore((s) => s.activeTurnId)
  const messages = useChatStore((s) => s.messages)
  const traceData = useChatStore((s) => s.traceData)
  const back = useChatStore((s) => s.back)

  const trace =
    traceData[activeTurnId] || buildTurnTrace(activeTurnId || 'turn-?', '本轮')
  const turnMessages = activeTurnId
    ? messages.filter((message) => message.turnId === activeTurnId)
    : []
  const userMsg = turnMessages.find((message) => message.role === 'user')
  const aiMsg = turnMessages.find((message) => message.role === 'ai')

  const delta = trace.delta_ai || []
  const candidates = trace.candidates_ai || []
  const intentEditor = useIntentEditor(trace, activeTurnId)

  return (
    <section className="relative flex h-full flex-col">
      {/* 顶栏：返回 + 轮次标题 */}
      <header className="flex h-16 shrink-0 items-center justify-between border-b border-white/10 px-4">
        <button
          type="button"
          onClick={back}
          className="rounded-md border border-white/10 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-gray-800 hover:text-white"
        >
          ← 返回
        </button>
        <h2 className="font-mono text-sm tracking-widest text-gray-200">
          溯源 · {trace.turnLabel}
        </h2>
        <span className="w-16" />
      </header>

      <div className="flex-1 overflow-y-auto p-4 pb-20">
        <TraceDialogue userMsg={userMsg} aiMsg={aiMsg} />

        {/* 中部：核心对比区（左：AI 心智变动 / 右：我的意图标注） */}
        <div className="mx-auto mb-5 grid max-w-5xl grid-cols-1 gap-4 md:grid-cols-2">
          <AiDeltaPanel delta={delta} candidates={candidates} />
          <UserIntentPanel editor={intentEditor} />
        </div>
      </div>

      <TraceAllContainers groups={trace.groups} />
    </section>
  )
}
