import { useEffect, useRef, useState } from 'react'
import Avatar from './Avatar'
import EncryptedBadge from './EncryptedBadge'
import TypewriterDialogue from './TypewriterDialogue'
import {
  clearTypewriter,
  isTypewriterPending,
} from '../../utils/typewriterSession'

/**
 * 单条消息气泡（纯 UI）。
 * - 用户气泡：绿色，右对齐
 * - AI 气泡：深青玻璃底 + 微弱发光边框，左对齐
 * - showMeta：气泡内显示“名字 · 时间 · 动作”（溯源/批注回放用）
 * - interactive：气泡变按钮，支持点击/双击进入溯源或批注
 * - systemHint：气泡下方的系统意图解析标签（辅助模式开启时由 MessageList 传入）
 */
export default function ChatBubble({
  message,
  showMeta = false,
  interactive = false,
  onClick,
  onDoubleClick,
  onAvatarClick,
  title,
  avatarSize = 'sm',
  className = '',
  systemHint = '',
  encrypted = false,
  animateText = false,
}) {
  const twRef = useRef(null)
  // 首次挂载时查询“本轮可播放”资格（非破坏性，兼容 StrictMode 二次初始化）。
  // 历史消息 / 刷新恢复不会命中；只有新到且成功的 AI 回复才登记。
  const [eligible] = useState(
    () =>
      Boolean(message) &&
      message.role !== 'user' &&
      animateText &&
      isTypewriterPending(message.id),
  )

  // 卸载（切视图 / 列表重挂）时清除标记，回来后直接整段显示，不重复播放。
  const messageId = message?.id
  useEffect(() => () => clearTypewriter(messageId), [messageId])

  if (!message) return null

  const isUser = message.role === 'user'
  // animateText 由 MessageList 依据“是否最新消息”下发：新消息一到，上一轮立即收敛。
  const animate = eligible && animateText

  // 正在吐字时，第一次点击只负责“立即完成”，不触发溯源自带点击。
  const handleClick = (event) => {
    if (twRef.current?.finish()) return
    onClick?.(event)
  }
  const Tag = interactive ? 'button' : 'div'
  const bubbleTone = isUser
    ? 'rounded-br-sm border border-emerald-300/20 bg-emerald-600/25'
    : encrypted
      ? 'rounded-bl-sm border-2 border-red-400/55 bg-cyan-950/30 shadow-[0_0_20px_rgba(248,113,113,0.2),inset_0_0_18px_rgba(248,113,113,0.06)] backdrop-blur-sm'
      : 'rounded-bl-sm border border-cyan-300/25 bg-cyan-950/25 shadow-[0_0_18px_rgba(56,189,248,0.12),inset_0_0_18px_rgba(56,189,248,0.04)] backdrop-blur-sm'

  const interactiveTone = interactive
    ? isUser
      ? 'cursor-pointer transition-colors hover:bg-emerald-600/35'
      : 'cursor-pointer transition-all duration-300 hover:border-cyan-200/45 hover:bg-cyan-900/35 hover:shadow-[0_0_26px_rgba(125,232,255,0.2),inset_0_0_20px_rgba(125,232,255,0.07)]'
    : ''

  return (
    <div
      className={`flex items-end gap-2 ${
        isUser ? 'justify-end' : 'justify-start'
      } ${className}`}
    >
      {!isUser && (
        <Avatar
          name={message.name}
          size={avatarSize}
          onClick={onAvatarClick}
        />
      )}

      <div
        className={`flex min-w-0 max-w-[70%] flex-col ${
          isUser ? 'items-end' : 'items-start'
        }`}
      >
        <Tag
          {...(interactive ? { type: 'button', onClick: handleClick } : {})}
          onDoubleClick={onDoubleClick}
          title={title}
          className={`max-w-full rounded-2xl px-4 py-2 text-left ${bubbleTone} ${interactiveTone}`}
        >
          {showMeta ? (
            <p
              className={`text-xs ${
                isUser ? 'text-emerald-200/70' : 'text-cyan-200/45'
              }`}
            >
              {message.name} · {message.time}
              {message.action ? ` · ${message.action}` : ''}
            </p>
          ) : (
            !isUser &&
            message.action && (
              <p className="mb-0.5 text-xs text-cyan-300/55">{message.action}</p>
            )
          )}

          {encrypted && <EncryptedBadge />}

          <p
            className={`whitespace-pre-wrap text-sm leading-relaxed ${
              isUser ? 'text-white' : 'text-gray-100/95'
            }`}
          >
            {isUser ? (
              // 用户气泡防御：从 store 里取到的 text 必须是 string，
              // 任何非字符串（包括 localStorage 里遗留的脏数据）都降级为空。
              typeof message.text === 'string' ? message.text : ''
            ) : (
              <TypewriterDialogue
                ref={twRef}
                text={message.text}
                animate={animate}
              />
            )}
          </p>
        </Tag>

        {/* 系统意图解析提示：由 MessageList 依据辅助开关传入，目前是 Mock */}
        {!isUser && systemHint && (
          <span className="mt-1 inline-flex max-w-full items-center gap-1 px-1 font-mono text-[9px] leading-relaxed tracking-[0.08em] text-cyan-300/55">
            <span className="text-cyan-300/35">[系统：对方解析为</span>
            <span className="truncate text-cyan-200/80">{systemHint}</span>
            <span className="text-cyan-300/35">]</span>
          </span>
        )}
      </div>

      {isUser && (
        <Avatar
          name={message.name}
          size={avatarSize}
          onClick={onAvatarClick}
        />
      )}
    </div>
  )
}
