export const MAX_FILES = 10
export const MAX_TOKEN_CHARS = 200000
export const MAX_FILE_CHARS = 20000

/** 后端 imported 可能是数字或数组，这里统一取数量。 */
export function countOf(value, items) {
  if (typeof value === 'number') return value
  if (Array.isArray(value)) return value.length
  return Array.isArray(items) ? items.length : 0
}

/** 前端分批：≤10 文件 / ≤200000 字符；单文件 >20000 直接跳过并记录原因。 */
export function buildBatches(files) {
  const usable = []
  const skipped = []
  files.forEach((file) => {
    if (file.content.length > MAX_FILE_CHARS) {
      skipped.push({ name: file.name, reason: '单文件超过 20000 字符' })
    } else {
      usable.push(file)
    }
  })

  const batches = []
  let current = []
  let chars = 0
  usable.forEach((file) => {
    if (current.length >= MAX_FILES || chars + file.content.length > MAX_TOKEN_CHARS) {
      batches.push(current)
      current = []
      chars = 0
    }
    current.push(file)
    chars += file.content.length
  })
  if (current.length) batches.push(current)
  return { batches, skipped }
}
