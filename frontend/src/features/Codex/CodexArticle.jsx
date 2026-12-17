import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Lock } from 'lucide-react'
import CodexAttributes from './CodexAttributes'

/**
 * 双向链接：`[[实体名]]` 与 `[[实体名|显示文本]]` 两种写法统一改写为
 * `entity:<名称>` 的内部链接，由 a 组件拦截并交给视图层。
 */
const WIKI_RE = /\[\[([^\]|\n]+?)(?:\|([^\]\n]+?))?\]\]/g

function linkifyWiki(markdown) {
  return String(markdown).replace(WIKI_RE, (match, target, label) => {
    const name = String(target || '').trim()
    if (!name) return match
    const text = String(label || name).trim()
    return `[${text}](entity:${encodeURIComponent(name)})`
  })
}

export function MarkdownBlock({
  markdown,
  loading,
  error,
  onWikiLink,
  resolveWikiLink,
}) {
  if (loading) {
    return <p className="text-xs text-white/35">读取档案正文…</p>
  }
  if (!markdown) {
    return (
      <p className="rounded-sm border border-white/[0.06] px-3 py-2 text-xs leading-relaxed text-white/35">
        {error || '该条目暂无 Markdown 正文。'}
      </p>
    )
  }
  const source = onWikiLink ? linkifyWiki(markdown) : markdown
  return (
    <div className="codex-markdown max-w-[72ch] text-[13px] leading-7 text-white/75">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: (props) => <h1 className="mb-2 mt-4 text-lg font-semibold text-white" {...props} />,
          h2: (props) => <h2 className="mb-1.5 mt-4 border-b border-white/[0.08] pb-1 text-base font-medium text-white/90" {...props} />,
          h3: (props) => <h3 className="mb-1 mt-3 text-sm font-medium text-cyan-100/85" {...props} />,
          p: (props) => <p className="mb-2" {...props} />,
          ul: (props) => <ul className="mb-2 list-disc pl-5" {...props} />,
          ol: (props) => <ol className="mb-2 list-decimal pl-5" {...props} />,
          strong: (props) => <strong className="font-semibold text-white" {...props} />,
          code: (props) => <code className="rounded-sm bg-white/[0.06] px-1 py-0.5 font-mono text-[11px] text-cyan-200/80" {...props} />,
          table: (props) => <table className="my-3 w-full border-collapse text-xs" {...props} />,
          th: (props) => <th className="border border-white/10 bg-white/[0.03] px-2 py-1 text-left font-medium text-white/70" {...props} />,
          td: (props) => <td className="border border-white/[0.08] px-2 py-1" {...props} />,
          a: ({ href, children, ...props }) => {
            if (onWikiLink && typeof href === 'string' && href.startsWith('entity:')) {
              const name = decodeURIComponent(href.slice('entity:'.length))
              const resolved = resolveWikiLink ? resolveWikiLink(name) : true
              return (
                <button
                  type="button"
                  onClick={() => onWikiLink(name)}
                  title={resolved ? `跳转到「${name}」` : `未找到实体「${name}」`}
                  className={
                    resolved
                      ? 'text-cyan-300/85 underline decoration-cyan-300/40 underline-offset-2 hover:text-cyan-100'
                      : 'text-amber-300/75 underline decoration-dotted decoration-amber-300/50 underline-offset-2 hover:text-amber-200'
                  }
                >
                  {children}
                  {!resolved && (
                    <span className="ml-1 font-mono text-[8px] tracking-[0.1em] text-amber-300/55">
                      未解析
                    </span>
                  )}
                </button>
              )
            }
            return (
              <a
                className="text-cyan-300/80 underline underline-offset-2"
                target="_blank"
                rel="noreferrer"
                href={href}
                {...props}
              >
                {children}
              </a>
            )
          },
        }}
      >
        {source}
      </ReactMarkdown>
    </div>
  )
}

export default function CodexArticle({
  entity,
  markdown,
  markdownLoading,
  markdownError,
  supplement,
  locked,
  onWikiLink,
  resolveWikiLink,
}) {
  if (!entity) {
    return (
      <div className="flex h-full items-center justify-center px-6 text-center">
        <p className="max-w-xs text-xs leading-relaxed text-white/30">
          从左侧目录选择一个条目。世界规则与势力档案暂无后端来源，不会用虚构内容填充。
        </p>
      </div>
    )
  }

  return (
    <article className="h-full overflow-y-auto px-5 py-5">
      <header className="mb-4 border-b border-white/[0.08] pb-3">
        <div className="flex items-center gap-2">
          <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/45">
            CODEX // {entity.entity_type === 'faction' ? 'FACTION' : 'CHARACTER'}
          </p>
          {locked && (
            <span className="inline-flex items-center gap-1 rounded-sm border border-amber-300/30 px-1.5 py-[1px] font-mono text-[8px] text-amber-200/75">
              <Lock size={8} strokeWidth={1.8} />
              未解锁
            </span>
          )}
        </div>
        <h1 className="mt-1 text-xl font-semibold text-white">
          {entity.name || '未命名'}
        </h1>
      </header>

      {locked ? (
        <p className="rounded-sm border border-amber-300/20 bg-amber-400/5 px-3 py-2 text-xs text-amber-100/70">
          该条目在当前视角下未解锁。切换到管理员视角可查看完整设定。
        </p>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_190px]">
          <MarkdownBlock
            markdown={markdown}
            loading={markdownLoading}
            error={markdownError}
            onWikiLink={onWikiLink}
            resolveWikiLink={resolveWikiLink}
          />
          <CodexAttributes entity={entity} supplement={supplement} />
        </div>
      )}
    </article>
  )
}
