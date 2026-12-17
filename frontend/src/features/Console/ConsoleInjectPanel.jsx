import { useState } from 'react'
import { AlertTriangle, Loader2, Send, X } from 'lucide-react'
import { parseImportBatch } from '@/api/importApi'

const WIKI_RE = /\[\[([^\]|\n]+?)(?:\|([^\]\n]+?))?\]\]/g

function readDraftMarkdown(data) {
  if (!data || typeof data !== 'object') return ''
  return (
    data.markdown ||
    data.content ||
    data.document?.markdown ||
    data.draft?.markdown ||
    ''
  )
}

function readEntities(data) {
  const rows = data?.entities || data?.parsed_entities || data?.items
  return Array.isArray(rows) ? rows : []
}

function wikiNames(markdown) {
  const names = []
  const pattern = new RegExp(WIKI_RE.source, 'g')
  let match = pattern.exec(markdown)
  while (match) {
    const name = String(match[1] || '').trim()
    if (name && !names.includes(name)) names.push(name)
    match = pattern.exec(markdown)
  }
  return names
}

/**
 * 自然语言 → 双链注血：输入 → /api/import/parse_text → 待确认草稿框。
 * 只有后端返回可写回的 Markdown 且存在写回端点时才允许确认；当前二者缺失，
 * 因此确认按钮显式禁用并说明原因，取消不产生任何写入。
 */
export default function ConsoleInjectPanel({ entity, resolveWikiLink, onRefresh }) {
  const [input, setInput] = useState('')
  const [draft, setDraft] = useState(null)

  if (!entity) return null

  const run = async () => {
    if (!input.trim()) return
    setDraft({ status: 'loading', markdown: '', entities: [], names: [], error: null })
    const result = await parseImportBatch([
      { name: `${entity.name || entity.entity_id}.md`, content: input.trim() },
    ])
    if (!result.ok) {
      setDraft({
        status: 'blocked',
        markdown: '',
        entities: [],
        names: [],
        error: `后端未就绪：parse_text 调用失败（${result.error || `HTTP ${result.status}`}），草稿已保留。`,
      })
      return
    }
    const data = result.data || {}
    const markdown = readDraftMarkdown(data)
    const rows = readEntities(data)
    setDraft({
      status: markdown ? 'preview' : 'blocked',
      markdown,
      entities: rows,
      names: wikiNames(markdown),
      error: markdown
        ? '后端返回了可预览内容，但缺少写回 Markdown 的端点，暂不能写入文件。'
        : '后端未就绪：parse_text 未返回可写回的 Markdown 片段，草稿已保留、未落盘。',
    })
  }

  const unresolved = draft ? draft.names.filter((name) => !resolveWikiLink(name)) : []

  return (
    <div className="shrink-0 border-b border-white/[0.06] px-4 py-2">
      <div className="flex items-center gap-1.5">
        <input
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder={`用一句话补充「${entity.name || '当前实体'}」，解析为双链草稿`}
          className="min-w-0 flex-1 rounded-sm border border-white/10 bg-transparent px-2 py-1 text-[11px] text-white/80 placeholder:text-white/25 focus:border-cyan-300/40 focus:outline-none"
        />
        <button
          type="button"
          disabled={!input.trim() || draft?.status === 'loading'}
          onClick={run}
          className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-[3px] text-[10px] text-cyan-100/85 disabled:opacity-40"
        >
          {draft?.status === 'loading' ? (
            <Loader2 size={10} strokeWidth={1.8} className="animate-spin" />
          ) : (
            <Send size={10} strokeWidth={1.8} />
          )}
          解析
        </button>
        {draft && (
          <button
            type="button"
            onClick={() => setDraft(null)}
            aria-label="取消草稿"
            className="text-white/30 hover:text-white/70"
          >
            <X size={11} strokeWidth={1.8} />
          </button>
        )}
      </div>

      {draft && draft.status !== 'loading' && (
        <div className="mt-2 max-h-48 overflow-y-auto rounded-sm border border-amber-300/20 bg-amber-400/[0.03] px-2.5 py-2">
          <p className="flex items-center gap-1 font-mono text-[8px] tracking-[0.14em] text-amber-200/60">
            <AlertTriangle size={9} strokeWidth={1.8} />
            待确认草稿（未写入磁盘）
          </p>
          {draft.error && (
            <p className="mt-1 text-[10px] leading-relaxed text-amber-100/70">{draft.error}</p>
          )}
          {draft.markdown && (
            <pre className="mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap break-words font-mono text-[9px] leading-relaxed text-white/50">
              {draft.markdown}
            </pre>
          )}
          {draft.entities.length > 0 && (
            <p className="mt-1 text-[9px] text-white/45">
              识别实体 {draft.entities.length} 个：{" "}
              {draft.entities
                .map((row) => (typeof row === 'string' ? row : row?.name || row?.entity_name || '—'))
                .join('、')}
            </p>
          )}
          {unresolved.length > 0 && (
            <p className="mt-1 text-[9px] text-white/45">
              将新建占位实体（{unresolved.length}）：{unresolved.join('、')}
            </p>
          )}
          <div className="mt-1.5 flex items-center gap-2">
            <button
              type="button"
              disabled
              title="后端缺少写回当前 MD 文件与库的端点，确认插入不可用"
              className="rounded-sm border border-white/10 px-2 py-[2px] text-[9px] text-white/25"
            >
              确认插入（后端未就绪）
            </button>
            <button
              type="button"
              onClick={() => setDraft(null)}
              className="text-[9px] text-white/35 hover:text-white/65"
            >
              取消草稿（不落盘）
            </button>
            {onRefresh && (
              <button type="button" onClick={onRefresh} className="text-[9px] text-cyan-200/50">
                刷新
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
