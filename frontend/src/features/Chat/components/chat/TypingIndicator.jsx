import Avatar from './Avatar'
import DialogueText from './DialogueText'

/**
 * AI 正在推演 / SSE 文本流式输出时的占位气泡。
 * text 为空时显示“正在推演”，有内容时逐字展示并带光标。
 */
export default function TypingIndicator({ text = '', name = '冷旭帆' }) {
  return (
    <div className="flex items-end gap-2">
      <Avatar name={name} size="md" />
      <div className="max-w-[70%] rounded-2xl rounded-bl-sm bg-gray-800 px-4 py-2 text-sm text-gray-400">
        {text ? (
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-gray-100">
            <DialogueText text={text} />
            <span className="ml-0.5 animate-pulse text-accent-blue">▍</span>
          </p>
        ) : (
          '冷旭帆正在推演…'
        )}
      </div>
    </div>
  )
}
