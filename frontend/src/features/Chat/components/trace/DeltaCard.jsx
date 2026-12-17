/**
 * 单条 AI 认知变动卡片：
 * 容器名：旧值 -> 新值（新值科技蓝高亮）
 */
export default function DeltaCard({ item }) {
  return (
    <div className="rounded-lg border border-white/10 bg-[#141820] p-3">
      <p className="font-mono text-xs text-gray-500">[{item.container}]</p>
      <p className="mt-1.5 flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm">
        <span className="text-gray-500 line-through decoration-gray-600">
          {item.old}
        </span>
        <span className="font-mono text-gray-600">→</span>
        <span className="font-semibold text-accent-blue">{item.new}</span>
      </p>
    </div>
  )
}
