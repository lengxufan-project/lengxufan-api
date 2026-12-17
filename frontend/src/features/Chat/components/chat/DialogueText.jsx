import { useMemo } from 'react'
import { parseDialogue } from '../../utils/dialogueParser'
import { sliceSegments } from '../../utils/typewriterPlan'

// 动作/舞台描写：斜体 + 次级色 + 略小字号；小屏提升字号与对比度保证可读
const ACTION_CLASS =
  'italic text-[0.92em] text-holo-cyan/65 max-sm:text-[0.95em] max-sm:text-holo-cyan/80'

// 去掉括号/星号后，动作与后续台词之间补一个视觉间隔（标点、空白开头则不需要）
function needsGap(next) {
  return Boolean(next) && !/^[\p{P}\p{S}\s]/u.test(next.text)
}

/**
 * 台词 / 动作分段渲染（纯 UI）。
 * 解析交给 dialogueParser，本组件只负责按 segment 类型套样式。
 * 逐段渲染，避免整条消息被统一套上斜体或变色。
 *
 * visibleChars 非 null 时用于打字机：只切片文本，不改变分段类型与样式，
 * 因此动作段从第一个字起就是斜体，不会先被渲染成台词。
 */
export default function DialogueText({
  text,
  segments: providedSegments,
  visibleChars = null,
}) {
  const parsed = useMemo(
    () => providedSegments || parseDialogue(text),
    [providedSegments, text],
  )
  const segments = visibleChars == null ? parsed : sliceSegments(parsed, visibleChars)
  if (!segments.length) return null

  return segments.map((segment, index) => {
    if (!segment.text) return null

    return segment.type === 'action' ? (
      <span
        key={index}
        className={`${ACTION_CLASS} ${needsGap(parsed[index + 1]) ? 'mr-1' : ''}`}
        data-dialogue={segment.marker}
      >
        {segment.text}
      </span>
    ) : (
      <span key={index}>{segment.text}</span>
    )
  })
}
