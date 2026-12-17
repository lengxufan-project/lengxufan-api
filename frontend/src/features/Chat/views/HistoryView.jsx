import { useMemo, useState } from 'react'
import { hasIntent } from '@mock/chatData'
import { useChatStore } from '../stores/useChatStore'
import HistoryTurnCard from '../components/history/HistoryTurnCard'

export default function HistoryView() {
  const messages = useChatStore((s) => s.messages)
  const openTrace = useChatStore((s) => s.openTrace)
  const setView = useChatStore((s) => s.setView)
  const traceData = useChatStore((s) => s.traceData)

  const [filterType, setFilterType] = useState('all') // 'all' | 'annotated'

  // 依据 messages 的 turnId 聚合出轮次列表（保持先后顺序）
  const turns = useMemo(() => {
    const list = []
    for (const message of messages) {
      let turn = list.find((item) => item.turnId === message.turnId)
      if (!turn) {
        turn = { turnId: message.turnId, messages: [] }
        list.push(turn)
      }
      turn.messages.push(message)
    }
    return list
  }, [messages])

  // 已批注：只有 traceData[turnId].user_intent 存在且不为空时才算
  const isAnnotated = (turnId) => hasIntent(traceData[turnId]?.user_intent)

  const shownTurns =
    filterType === 'annotated'
      ? turns.filter((turn) => isAnnotated(turn.turnId))
      : turns

  return (
    <section className="flex h-full flex-col">
      <header className="flex h-16 shrink-0 items-center justify-between border-b border-white/10 px-4">
        <button
          type="button"
          onClick={() => setView('chat')}
          className="rounded-md border border-white/10 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-gray-800 hover:text-white"
        >
          ← 返回聊天
        </button>
        <h2 className="font-mono text-sm tracking-widest text-gray-200">
          轮次记录
        </h2>
        {/* 导出按钮：暂不写逻辑 */}
        <button
          type="button"
          className="rounded-md border border-blue-500/40 bg-blue-600/15 px-3 py-1.5 text-sm text-blue-200 transition-colors hover:bg-blue-600/30"
        >
          导出数据
        </button>
      </header>

      {/* Tab 筛选：全部 / 仅看已批注 */}
      <div className="shrink-0 border-b border-white/10 px-4 py-2">
        <div className="flex gap-2">
          {[
            { key: 'all', label: '[ 全部记录 ]' },
            { key: 'annotated', label: '[ 仅看已批注 ]' },
          ].map((tab) => (
            <button
              type="button"
              key={tab.key}
              onClick={() => setFilterType(tab.key)}
              className={`rounded-md px-3 py-1.5 font-mono text-sm transition-colors ${
                filterType === tab.key
                  ? 'bg-blue-600/20 text-blue-200'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-1 justify-center overflow-y-auto p-4">
        <div className="w-full max-w-2xl">
          {shownTurns.length === 0 ? (
            <p className="mt-10 text-center text-sm text-gray-500">
              {filterType === 'annotated' ? '暂无已批注的轮次。' : '暂无记录。'}
            </p>
          ) : (
            shownTurns.map((turn, index) => (
              <HistoryTurnCard
                key={turn.turnId}
                turn={turn}
                index={index}
                annotated={isAnnotated(turn.turnId)}
                onOpen={(turnId) => openTrace(turnId, 'history')}
              />
            ))
          )}
        </div>
      </div>
    </section>
  )
}
