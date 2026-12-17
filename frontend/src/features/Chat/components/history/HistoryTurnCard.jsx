/**
 * 轮次记录卡片（纯 UI）：展示该轮用户消息、AI 回复与批注标记。
 */
export default function HistoryTurnCard({ turn, index, annotated, onOpen }) {
  const userMsg = turn.messages.find((m) => m.role === 'user')
  const aiMsg = turn.messages.find((m) => m.role === 'ai')

  return (
    <button
      type="button"
      onClick={() => onOpen(turn.turnId)}
      className={`mb-3 w-full rounded-xl border p-4 text-left transition-colors hover:bg-gray-800/60 ${
        annotated
          ? 'border-red-900/50 bg-gray-900/60'
          : 'border-white/10 bg-gray-900/60'
      }`}
    >
      <div className="mb-2 flex items-center justify-between">
        <span className="font-mono text-sm text-blue-300">第 {index + 1} 轮</span>
        <span className="flex items-center gap-2">
          {annotated && (
            <span className="font-mono text-xs font-bold text-red-500">[!]</span>
          )}
          <span className="text-xs text-gray-500">{userMsg?.time || ''}</span>
        </span>
      </div>
      {userMsg && (
        <p className="whitespace-pre-wrap text-sm text-gray-300">
          <span className="mr-2 text-xs text-gray-500">我</span>
          {userMsg.text}
        </p>
      )}
      {aiMsg && (
        <p className="mt-1 whitespace-pre-wrap text-sm text-gray-200">
          <span className="mr-2 text-xs text-gray-500">冷旭帆</span>
          {aiMsg.text}
        </p>
      )}
      {!aiMsg && (
        <p className="mt-1 text-sm text-gray-600">（等待回复…）</p>
      )}
    </button>
  )
}
