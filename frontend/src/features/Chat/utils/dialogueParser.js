/**
 * 对话文本分段解析：把 AI 台词中的动作 / 神态描写切出来，供 UI 差异化渲染。
 *
 * 识别规则（宁缺毋滥）：
 * 1. 中文全角（）与半角 () 包裹的内容；
 * 2. 成对的 *斜体* 内容（星号不进入渲染文本）；
 * 3. 动作必须出现在段首、行首或句读之后（。！？；：、… 等），
 *    紧跟文字/引号开口的括号一律视为台词原文（如「（小声）他说」）；
 * 4. 匹配不跨换行，内容去掉首尾空白后必须含实义字符，纯标点/纯符号不算动作；
 * 5. 未闭合的括号或星号原样保留，保证流式输出逐字增长时不丢字、不改写。
 *
 * 返回 [{ type: 'dialogue' | 'action', text, marker? }]，
 * 已合并相邻的台词片段，渲染层只需按 type 上样式。
 */

const OPEN_PAREN = { '（': '）', '(': ')' }

// 可作为动作起始的可信前导字符（段首由 index === 0 单独判定）
const SEGMENT_BOUNDARY = new Set([
  '\n',
  '\r',
  '\t',
  ' ',
  '，',
  '。',
  '！',
  '？',
  '；',
  '：',
  '、',
  '…',
  '—',
  '·',
  '～',
  '~',
  '.',
  '!',
  '?',
  ';',
  ':',
  ',',
  '）',
  ')',
  '」',
  '』',
  '”',
  '’',
])

function isSegmentBoundary(text, index) {
  if (index <= 0) return true
  const prev = text[index - 1]
  return /\s/.test(prev) || SEGMENT_BOUNDARY.has(prev)
}

// 至少包含一个非标点、非符号、非空白的字符
function hasSubstance(content) {
  return /[^\s\p{P}\p{S}]/u.test(content)
}

function matchParen(text, start) {
  const close = OPEN_PAREN[text[start]]
  if (!close) return null

  let end = start + 1
  while (end < text.length && text[end] !== close) {
    if (text[end] === '\n') return null
    end += 1
  }
  if (end >= text.length) return null

  const inner = text.slice(start + 1, end).trim()
  if (!inner || !hasSubstance(inner) || !isSegmentBoundary(text, start)) {
    return null
  }
  return { end, marker: 'paren', text: inner }
}

function matchAsterisk(text, start) {
  if (text[start] !== '*') return null

  let end = start + 1
  while (end < text.length && text[end] !== '*') {
    if (text[end] === '\n') return null
    end += 1
  }
  if (end >= text.length) return null

  const inner = text.slice(start + 1, end).trim()
  if (!inner || !hasSubstance(inner) || !isSegmentBoundary(text, start)) {
    return null
  }
  return { end, marker: 'asterisk', text: inner }
}

export function parseDialogue(input) {
  const text = typeof input === 'string' ? input : ''
  if (!text) return []

  const segments = []
  let buffer = ''
  let index = 0

  const flush = () => {
    if (!buffer) return
    segments.push({ type: 'dialogue', text: buffer })
    buffer = ''
  }

  while (index < text.length) {
    const char = text[index]
    const match =
      char === '（' || char === '('
        ? matchParen(text, index)
        : char === '*'
          ? matchAsterisk(text, index)
          : null

    if (match) {
      flush()
      segments.push({ type: 'action', marker: match.marker, text: match.text })
      index = match.end + 1
      continue
    }

    buffer += char
    index += 1
  }

  flush()
  return segments
}
