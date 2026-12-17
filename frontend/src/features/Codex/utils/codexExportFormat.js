/**
 * 设定集导出格式化（纯函数 + 浏览器下载）。
 *
 * 世界规则没有后端来源，导出里明确写“暂无 / 未接入”；势力为空写“尚未入库”。
 * HTML 与 Markdown 使用同一份结构化数据，不额外解析、不引入 PDF 库。
 * 大纲按纯文本处理（后端 text/markdown），缺失时固定显示“未接入”。
 */
import { escapeHtml, escapeMarkdownCell } from './codexEscape'

const MONEY_FIELD = 'money'
const MISSING_FIELDS = new Set([MONEY_FIELD])
const OUTLINE_MISSING = '未接入（暂无事件记录）'

function attributeRows(entity) {
  const attrs = entity?.public_attributes || {}
  const keys = Object.keys(attrs)
  if (!keys.length) return []
  return keys.map((key) => ({
    key,
    value: MISSING_FIELDS.has(key) ? '未接入' : String(attrs[key] ?? '未设置'),
  }))
}

function characterCognition(cognitionMap, entityId) {
  const cognition = cognitionMap?.[entityId]
  if (!cognition) return '未接入（无 /api/v2/state 快照）'
  const beliefs = Array.isArray(cognition.activeBeliefs)
    ? cognition.activeBeliefs
    : []
  if (!beliefs.length) return '暂无活跃认知'
  return beliefs
    .slice(0, 3)
    .map((item) => `- ${item.statement || item.summary || item.id || '认知条目'}（置信 ${Math.round((item.confidence || 0) * 100)}%）`)
    .join('\n')
}

export function buildCodexMarkdown({ characters, factions, cognitionMap, outline }) {
  const now = new Date()
  const lines = [
    '# 创世记 · 世界设定集',
    '',
    `- 导出时间：${now.toLocaleString('zh-CN')}`,
    `- 条目数：角色 ${characters.length} · 势力 ${factions.length}`,
    '',
    '## 目录',
    '',
    '1. 世界规则',
    '2. 种族与势力',
    '3. 角色档案',
    '',
    '## 世界规则',
    '',
    '暂无。世界规则接口尚未接入，本册不编造规则条目。',
    '',
    '## 种族与势力',
    '',
  ]

  if (!factions.length) {
    lines.push('势力实体尚未入库（后端 type=faction 当前返回空列表）。')
  } else {
    factions.forEach((item) => {
      lines.push(`### ${item.name || '未命名势力'}`, '')
    })
  }

  lines.push('', '## 角色档案', '')
  characters.forEach((entity) => {
    lines.push(`### ${entity.name || '未命名角色'}`, '')
    const rows = attributeRows(entity)
    if (rows.length) {
      lines.push('| 属性 | 值 |', '| --- | --- |')
      rows.forEach((row) =>
        lines.push(
          `| ${escapeMarkdownCell(row.key)} | ${escapeMarkdownCell(row.value)} |`,
        ),
      )
      lines.push('')
    } else {
      lines.push('公开属性：未设置', '')
    }
    lines.push('认知摘要：', '', characterCognition(cognitionMap, entity.entity_id), '')
  })

  lines.push(
    '',
    '## 小说大纲',
    '',
    outline ? String(outline) : OUTLINE_MISSING,
  )
  return lines.join('\n')
}

export function buildCodexHtml({ characters, factions, cognitionMap, outline }) {
  const now = new Date()
  const attrs = (entity) => {
    const rows = attributeRows(entity)
    if (!rows.length) return '<p class="muted">公开属性：未设置</p>'
    return `<table><tbody>${rows
      .map(
        (row) =>
          `<tr><th>${escapeHtml(row.key)}</th><td>${escapeHtml(row.value)}</td></tr>`,
      )
      .join('')}</tbody></table>`
  }
  const charactersHtml = characters
    .map(
      (entity) => `<section><h2>${escapeHtml(entity.name || '未命名角色')}</h2>
      ${attrs(entity)}
      <h3>认知摘要</h3><pre>${escapeHtml(characterCognition(cognitionMap, entity.entity_id))}</pre></section>`,
    )
    .join('')
  const factionsHtml = factions.length
    ? factions.map((item) => `<li>${escapeHtml(item.name || '未命名势力')}</li>`).join('')
    : '<li class="muted">势力实体尚未入库</li>'

  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>创世记 · 世界设定集</title><style>
body{max-width:820px;margin:40px auto;padding:0 24px;color:#1f2933;font:15px/1.7 -apple-system,"Segoe UI",sans-serif}
h1{font-size:28px;border-bottom:1px solid #d7dee5;padding-bottom:12px}
h2{font-size:20px;margin-top:28px}h3{font-size:14px;color:#52606d;margin-top:14px}
table{width:100%;border-collapse:collapse;margin:8px 0}th,td{border:1px solid #d7dee5;padding:6px 8px;text-align:left}
th{width:180px;background:#f5f7fa}section{border-top:1px solid #e4e9ee;padding-top:12px}
pre{white-space:pre-wrap;font:inherit;background:#f5f7fa;padding:10px;border-radius:4px}
.muted{color:#7b8794}@media print{body{margin:0}h2{break-after:avoid}}
@media (prefers-color-scheme:dark){body{background:#0b0f14;color:#e4e9ee}th{background:#151c24}th,td{border-color:#26303a}pre{background:#151c24}}
</style></head><body>
<h1>创世记 · 世界设定集</h1>
<p class="muted">导出时间：${escapeHtml(now.toLocaleString('zh-CN'))} · 角色 ${characters.length} · 势力 ${factions.length}</p>
<h2>世界规则</h2><p class="muted">暂无。世界规则接口尚未接入，本册不编造规则条目。</p>
<h2>种族与势力</h2><ul>${factionsHtml}</ul>
<h2>角色档案</h2>${charactersHtml}
<h2>小说大纲</h2><pre>${outline ? escapeHtml(String(outline)) : OUTLINE_MISSING}</pre>
</body></html>`
}

export function codexFilename(extension) {
  const now = new Date()
  const stamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}`
  return `world_codex_${stamp}.${extension}`
}

export function downloadBlob(content, filename, mime) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}
