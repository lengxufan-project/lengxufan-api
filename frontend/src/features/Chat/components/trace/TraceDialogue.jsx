import Avatar from '../chat/Avatar'
import ChatBubble from '../chat/ChatBubble'

/**
 * 溯源页顶部对话回放：用户气泡 + AI 气泡 / 处理中占位（纯 UI）。
 */
export default function TraceDialogue({ userMsg, aiMsg }) {
  return (
    <div className="mx-auto mb-5 max-w-2xl space-y-3">
      {userMsg && <ChatBubble message={userMsg} showMeta />}

      {aiMsg ? (
        <ChatBubble message={aiMsg} showMeta />
      ) : (
        <div className="flex items-end gap-2">
          <Avatar name="冷旭帆" />
          <div className="rounded-2xl rounded-bl-sm bg-gray-800 px-4 py-2 text-sm text-gray-500">
            （处理中…）
          </div>
        </div>
      )}
    </div>
  )
}
