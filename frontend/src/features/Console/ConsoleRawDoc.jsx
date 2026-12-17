import { FileText, Loader2 } from 'lucide-react'
import { MarkdownBlock } from '@/features/Codex/CodexArticle'

/**
 * 原始文档局部预览。
 *
 * 只替换中栏内容，不整页刷新、不做路由跳转。
 * 正文来自 `GET /api/world/file?path=`；截断时明确提示，
 * 不读取本地文件，也不生成任何虚构正文。
 */
const FRONTMATTER_RE = /^---\r?\n[\s\S]*?\r?\n---\r?\n?/

export default function ConsoleRawDoc({ doc }) {
  if (!doc) return null
  const body =
    typeof doc.markdown === 'string'
      ? doc.markdown.replace(FRONTMATTER_RE, '')
      : ''

  return (
    <article className="h-full overflow-y-auto px-5 py-5">
      <header className="mb-4 border-b border-white/[0.08] pb-3">
        <p className="flex items-center gap-1.5 font-mono text-[8px] tracking-[0.2em] text-cyan-200/45">
          <FileText size={9} strokeWidth={1.8} />
          RAW DOC // 原始文档
        </p>
        <h1 className="mt-1 truncate text-xl font-semibold text-white">
          {doc.name || '未命名文档'}
        </h1>
        <p className="mt-1 truncate font-mono text-[9px] text-white/30" title={doc.path}>
          {doc.path}
        </p>
      </header>

      {doc.status === 'loading' && (
        <p className="flex items-center gap-1.5 text-xs text-white/35">
          <Loader2 size={11} strokeWidth={1.8} className="animate-spin" />
          读取文档正文…
        </p>
      )}

      {doc.status === 'notReady' && (
        <p className="rounded-sm border border-amber-300/25 bg-amber-400/[0.04] px-3 py-2 text-xs leading-relaxed text-amber-100/70">
          {doc.error}
        </p>
      )}

      {doc.status === 'error' && (
        <p className="rounded-sm border border-white/[0.08] px-3 py-2 text-xs leading-relaxed text-white/45">
          {doc.error}
        </p>
      )}

      {doc.status === 'ready' && doc.truncated && (
        <p className="mb-3 rounded-sm border border-amber-300/25 bg-amber-400/[0.04] px-3 py-2 text-xs leading-relaxed text-amber-100/70">
          正文超过后端读取上限，当前仅显示截断内容
          {doc.chars ? `（原文约 ${doc.chars} 字）` : ''}。
        </p>
      )}

      {doc.status === 'ready' && (
        <MarkdownBlock markdown={body} loading={false} error={null} />
      )}
    </article>
  )
}
