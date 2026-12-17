/**
 * 打字机节奏与切片：全部为无副作用纯函数，便于单独测试。
 *
 * 节奏约定：
 * - 普通字符：CHAR_MS 固定间隔（中文按字符推进）；
 * - 逗号/顿号等：COMMA_PAUSE_MS；
 * - 句末标点/换行：SENTENCE_PAUSE_MS；
 * - 文本 > LONG_TEXT_THRESHOLD 字：降级为每帧 LONG_TEXT_BATCH 字，标点停顿保留。
 */

export const CHAR_MS = 36
export const COMMA_PAUSE_MS = 160
export const SENTENCE_PAUSE_MS = 360
export const NEWLINE_PAUSE_MS = 240
export const LONG_TEXT_THRESHOLD = 2000
export const LONG_TEXT_BATCH = 3

const COMMA_CHARS = new Set(['，', ',', '、', '；', ';', '：', ':', '·'])
const SENTENCE_CHARS = new Set(['。', '.', '！', '!', '？', '?', '…'])

/** 返回某个字符之后应停留的毫秒数（0 表示立即继续）。 */
export function pauseAfter(char) {
  if (char === '\n' || char === '\r') return NEWLINE_PAUSE_MS
  if (SENTENCE_CHARS.has(char)) return SENTENCE_PAUSE_MS
  if (COMMA_CHARS.has(char)) return COMMA_PAUSE_MS
  return 0
}

/**
 * 基于“已解析的完整分段”生成节奏计划。
 * 关键点：先按全文解析，再逐段吐字，避免吐字过程中把动作段误判成台词。
 */
export function buildTypingPlan(segments) {
  const chars = []
  segments.forEach((segment) => {
    chars.push(...Array.from(segment.text || ''))
  })

  const pauses = chars.map((char, index) => {
    // 连续省略号只停顿一次，避免 …… 造成双倍长停。
    if (char === '…' && chars[index - 1] === '…') return 0
    return pauseAfter(char)
  })

  return {
    total: chars.length,
    long: chars.length > LONG_TEXT_THRESHOLD,
    pauses,
  }
}

/**
 * 推进一帧。
 * state = { visible, holdMs, accMs }，返回新的 state（不修改入参）。
 * 长文本走“每帧批量”，普通文本走“时间累计 + 标点停顿”。
 */
export function advanceTyping(plan, state, deltaMs = 0) {
  if (state.visible >= plan.total) {
    return { visible: plan.total, holdMs: 0, accMs: 0 }
  }

  const held = Math.max(0, state.holdMs - deltaMs)
  if (held > 0) return { ...state, holdMs: held }

  let visible = state.visible
  let accMs = state.accMs
  let pause = 0

  if (plan.long) {
    const end = Math.min(plan.total, visible + LONG_TEXT_BATCH)
    for (let i = visible; i < end; i += 1) pause = Math.max(pause, plan.pauses[i])
    visible = end
    accMs = 0
  } else {
    accMs += deltaMs
    while (visible < plan.total && accMs >= CHAR_MS) {
      accMs -= CHAR_MS
      const charPause = plan.pauses[visible]
      visible += 1
      if (charPause > 0) {
        pause = charPause
        accMs = 0
        break
      }
    }
  }

  return { visible, holdMs: pause, accMs }
}

/** 按全局可见字数切分分段文本，分段类型/样式标记保持不变。 */
export function sliceSegments(segments, visibleChars) {
  let remaining = Math.max(0, Math.floor(visibleChars))

  return segments.map((segment) => {
    if (remaining <= 0) return { ...segment, text: '' }
    const chars = Array.from(segment.text || '')
    if (remaining >= chars.length) {
      remaining -= chars.length
      return segment
    }
    const text = chars.slice(0, remaining).join('')
    remaining = 0
    return { ...segment, text }
  })
}
