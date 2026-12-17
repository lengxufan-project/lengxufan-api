import { Link2, Loader2, Plus, Upload } from 'lucide-react'
import CodexArticle from '@/features/Codex/CodexArticle'
import { useCodexStore } from '@/features/Codex/stores/useCodexStore'
import ConsoleRawDoc from './ConsoleRawDoc'
import useBacklinks from './useBacklinks'

const EMPTY_ACTIONS = [
  { key: 'import', label: '数据接入', icon: Upload },
  { key: 'create', label: '新建实体', icon: Plus },
]

/** 中栏：Markdown 正文 + 属性面板（复用 CodexArticle）+ 双向链接提示 + 反向链接。 */
export default function ConsoleDetail({
  treeFileCount,
  listTotal,
  wikiNotice,
  onWikiLink,
  resolveWikiLink,
  onCreateMissing,
  onDismissWiki,
  onImport,
  onCreateEntity,
  onOpenBacklink,
  rawDoc,
}) {
  const entity = useCodexStore((state) => state.selected)
  const markdown = useCodexStore((state) => state.markdown)
  const markdownLoading = useCodexStore((state) => state.markdownLoading)
  const markdownError = useCodexStore((state) => state.markdownError)
  const supplement = useCodexStore((state) => state.supplement)
  const items = useCodexStore((state) => state.items)
  const backlinks = useBacklinks(entity, items)

  const empty = treeFileCount === 0 && listTotal === 0

  return (
    <section className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1">
        {rawDoc ? (
          <ConsoleRawDoc doc={rawDoc} />
        ) : entity ? (
          <CodexArticle
            entity={entity}
            markdown={markdown}
            markdownLoading={markdownLoading}
            markdownError={markdownError}
            supplement={supplement}
            locked={false}
            onWikiLink={onWikiLink}
            resolveWikiLink={resolveWikiLink}
          />
        ) : (
          <div className="flex h-full items-center justify-center px-6 py-8">
            <div className="w-full max-w-sm rounded-sm border border-white/[0.08] px-5 py-5">
              <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/40">
                {empty ? 'LIBRARY EMPTY // 设定库为空' : 'NO SELECTION // 未选择实体'}
              </p>
              <p className="mt-2 text-[12px] leading-relaxed text-white/55">
                {empty
                  ? '当前数据源为空（GET /api/world/tree 返回空数组）。页面不生成虚构节点，做一次数据接入后左栏才会出现可点击内容。'
                  : '点击左栏世界树里的文件，这里会局部显示 Markdown 正文、属性与视觉信息。'}
              </p>

              <div className="mt-4 flex flex-wrap gap-2">
                {EMPTY_ACTIONS.map(({ key, label, icon: Icon }) => (
                  <button
                    key={key}
                    type="button"
                    onClick={key === 'import' ? onImport : onCreateEntity}
                    className="inline-flex items-center gap-1.5 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1.5 text-[11px] text-cyan-100"
                  >
                    <Icon size={11} strokeWidth={1.8} />
                    {label}
                  </button>
                ))}
              </div>
              {empty && (
                <p className="mt-3 font-mono text-[9px] leading-relaxed text-white/30">
                  也可以用右栏「理念矩阵」/「穿搭组合器」生成实体，落盘后点左栏「刷新」。
                </p>
              )}
            </div>
          </div>
        )}
      </div>

      {wikiNotice && (
        <div className="shrink-0 border-t border-amber-300/20 bg-amber-400/[0.04] px-4 py-2">
          {wikiNotice.type === 'missing' ? (
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-[10px] text-amber-100/80">
                未找到实体「{wikiNotice.name}」，是否新建？
              </p>
              <button
                type="button"
                onClick={onCreateMissing}
                className="rounded-sm border border-amber-300/40 px-2 py-[2px] text-[10px] text-amber-100"
              >
                新建角色
              </button>
              <button
                type="button"
                onClick={onDismissWiki}
                className="text-[10px] text-white/35 hover:text-white/60"
              >
                忽略
              </button>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-[10px] text-amber-100/80">
                「{wikiNotice.name}」在库内有 {wikiNotice.rows.length} 个同名实体，按待裁决处理，不自动合并：
              </p>
              {wikiNotice.rows.map((row) => (
                <button
                  key={row.entity_id}
                  type="button"
                  onClick={() => onOpenBacklink(row)}
                  className="rounded-sm border border-white/12 px-2 py-[2px] text-[10px] text-white/60"
                >
                  {row.entity_type || 'character'} · {row.entity_id}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {entity && (
        <div className="shrink-0 border-t border-white/[0.06] px-4 py-2">
          <p className="flex items-center gap-1.5 font-mono text-[8px] tracking-[0.16em] text-white/30">
            <Link2 size={9} strokeWidth={1.8} />
            BACKLINKS // 反向链接 · 基于当前库内 {backlinks.total} 篇（最多扫描{' '}
            {Math.min(16, backlinks.total)} 篇）
            {backlinks.status === 'loading' && (
              <Loader2 size={9} strokeWidth={1.8} className="animate-spin text-cyan-200/50" />
            )}
          </p>
          {backlinks.status === 'ready' && backlinks.entries.length === 0 && (
            <p className="mt-1 text-[10px] text-white/30">
              当前库内暂无其它文档以 [[{entity.name}]] 引用它。
            </p>
          )}
          {backlinks.entries.length > 0 && (
            <ul className="mt-1 max-h-24 space-y-0.5 overflow-y-auto">
              {backlinks.entries.map((entry) => (
                <li key={entry.id}>
                  <button
                    type="button"
                    onClick={() => onOpenBacklink(entry)}
                    className="w-full truncate rounded-sm px-1 py-[2px] text-left text-[10px] text-white/55 hover:bg-white/[0.05] hover:text-white/80"
                    title={entry.snippet}
                  >
                    <span className="text-cyan-200/70">{entry.name}</span>
                    <span className="text-white/30"> · {entry.snippet}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  )
}
