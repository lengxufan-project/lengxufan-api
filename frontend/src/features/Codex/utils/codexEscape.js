/** 导出侧转义：HTML 与 Markdown 各一套，不依赖后端预处理。 */

export function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

/** Markdown 表格单元格：竖线转义、换行压成空格。 */
export function escapeMarkdownCell(value) {
  return String(value ?? '')
    .replace(/\r?\n/g, ' ')
    .replaceAll('|', '\\|')
}
