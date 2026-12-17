import { ArrowLeft, Download, FilePlus2, Share2, Upload } from 'lucide-react'
import RoleToggle from '@/components/RoleToggle'

/** Codex 顶部栏：返回 / 身份切换 / 关系图 / 新建实体 / 导入 / 导出。 */
export default function CodexHeader({ onBack, onCreate, onOpenImport, onOpenGraph, exportState }) {
  const busy = exportState.status === 'loading'
  return (
    <>
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-white/[0.08] px-4">
        <button
          type="button"
          onClick={onBack}
          aria-label="返回中枢"
          className="text-white/40 hover:text-white"
        >
          <ArrowLeft size={16} strokeWidth={1.8} />
        </button>
        <div className="min-w-0">
          <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/40">
            ARCHIVE // 设定档案库
          </p>
          <h1 className="truncate text-sm font-medium text-white">世界设定集</h1>
        </div>

        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          <RoleToggle />
          <button
            type="button"
            onClick={onOpenGraph}
            className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-1 text-[10px] text-cyan-100/80 hover:border-cyan-300/55"
          >
            <Share2 size={11} strokeWidth={1.8} />
            去看关系图
          </button>
          <button
            type="button"
            onClick={onOpenImport}
            className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-1 text-[10px] text-cyan-100/80 hover:border-cyan-300/55"
          >
            <Upload size={11} strokeWidth={1.8} />
            数据接入
          </button>
          <button
            type="button"
            onClick={onCreate}
            className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-1 text-[10px] text-cyan-100/80 hover:border-cyan-300/55"
          >
            <FilePlus2 size={11} strokeWidth={1.8} />
            新建实体
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={exportState.exportMarkdown}
            className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-1 text-[10px] text-white/65 hover:border-white/30 disabled:opacity-40"
          >
            <Download size={11} strokeWidth={1.8} />
            {busy ? '导出中…' : '导出设定集'}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={exportState.exportHtml}
            className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-1 text-[10px] text-white/65 hover:border-white/30 disabled:opacity-40"
          >
            <Download size={11} strokeWidth={1.8} />
            下载 HTML
          </button>
        </div>
      </header>

      {(exportState.status === 'ready' || exportState.status === 'error') && (
        <div className="shrink-0 border-b border-white/[0.06] px-4 py-1 font-mono text-[9px]">
          {exportState.status === 'ready' ? (
            <span className="text-emerald-300/70">
              已导出 {exportState.count} 个条目（HTML 可直接浏览器打印为 PDF）
            </span>
          ) : (
            <span className="text-red-300/70">导出失败：{exportState.error}</span>
          )}
        </div>
      )}
    </>
  )
}
