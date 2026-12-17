import { useState } from 'react'

/**
 * 可展开的容器卡片：底部「全部 24 容器」面板复用。
 * node: { name, label, status, details, data }
 *
 * 三态颜色：已接入=青，警告/秘密=红，未接入=灰。
 * 字号在本次改版中整体放大到原来的 1.5 倍，便于在底部面板中阅读。
 */
const STATUS_META = {
  active: { dot: 'bg-cyan-400', text: 'text-cyan-200/85', label: '已接入' },
  secret: { dot: 'bg-rose-500', text: 'text-rose-300/85', label: '警告/秘密' },
  none: { dot: 'bg-gray-500', text: 'text-gray-500', label: '未接入' },
}

export default function TraceContainerCard({ node }) {
  const [open, setOpen] = useState(false)
  const meta = STATUS_META[node.status] || STATUS_META.none

  return (
    <div className="overflow-hidden rounded-lg border border-white/10 bg-gray-900/50">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-gray-800/60"
      >
        <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${meta.dot}`} />
        <span className="font-mono text-lg text-gray-500">[{node.label}]</span>
        <span className="flex-1 text-[21px] leading-tight text-gray-200">
          {node.name}
        </span>
        <span className={`shrink-0 font-mono text-base ${meta.text}`}>
          {meta.label}
        </span>
        <span className="text-base text-gray-500">{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div className="border-t border-white/10 px-3 py-3">
          <p className="mb-2 text-lg leading-relaxed text-gray-400">
            {node.details}
          </p>
          <pre className="overflow-x-auto rounded-md bg-[#0a0c10] p-3 font-mono text-lg leading-relaxed text-emerald-300">
            {JSON.stringify(node.data, null, 2)}
          </pre>
        </div>
      )}
    </div>
  )
}
