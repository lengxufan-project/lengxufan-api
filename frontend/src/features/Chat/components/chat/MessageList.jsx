import { useEffect, useRef } from 'react'
import { resolveIntentHint } from '@mock/battleData'
import { useV2ChatStore } from '../../stores/useV2ChatStore'
import { isEncryptedReply } from '../../utils/secretMarker'
import ChatBubble from './ChatBubble'
import TypingIndicator from './TypingIndicator'

/**
 * 聊天消息流：时间分隔、气泡、处理中指示器与自动滚动（纯 UI）。
 * 点击 / 双击 / 头像事件的具体语义由 ChatView 分发。
 *
 * 辅助模式开启时，AI 气泡下方额外展示“系统意图解析”标签；
 * 提示文本当前由 mock/battleData.js 兜底，未来可替换为真实接口结果。
 */
export default function MessageList({
  messages,
  typing,
  streamText,
  onBubbleClick,
  onBubbleDoubleClick,
  onAvatarClick,
  auxiliaryEnabled = false,
}) {
  const bottomRef = useRef(null)
  const v2Records = useV2ChatStore((state) => state.records)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, typing, streamText])

  return (
    <div className="flex-1 space-y-1 overflow-y-auto px-4 py-4">
      {messages.map((message, index) => {
        const prev = messages[index - 1]
        const showTime = !prev || prev.time !== message.time
        const isUser = message.role === 'user'
        const isLatest = index === messages.length - 1
        const systemHint =
          auxiliaryEnabled && !isUser ? resolveIntentHint(message.turnId) : ''
        // 只对 AI 气泡做秘密拦截高亮；占位文本原样保留。
        const encrypted =
          !isUser &&
          isEncryptedReply(message.text, v2Records?.[message.turnId])

        return (
          <div key={message.id}>
            {showTime && (
              <div className="my-3 text-center text-xs text-gray-500">
                {message.time}
              </div>
            )}

            <ChatBubble
              message={message}
              interactive={!isUser}
              onClick={isUser ? undefined : () => onBubbleClick(message)}
              onDoubleClick={() => onBubbleDoubleClick(message)}
              onAvatarClick={() => onAvatarClick(message)}
              title={isUser ? '双击标注真实意图' : '查看 AI 思考链路'}
              avatarSize="md"
              systemHint={systemHint}
              encrypted={encrypted}
              animateText={!isUser && isLatest}
            />
          </div>
        )
      })}

      {typing && <TypingIndicator text={streamText} />}

      <div ref={bottomRef} />
    </div>
  )
}
