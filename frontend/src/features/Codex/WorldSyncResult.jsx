import { AlertTriangle } from 'lucide-react'

function Stat({ label, value }) {
  return (
    <div className="rounded-sm border border-white/[0.07] px-2 py-1.5 text-center">
      <p className="font-mono text-[8px] tracking-[0.14em] text-white/25">{label}</p>
      <p className="mt-0.5 text-[13px] text-white/75">{value ?? 0}</p>
    </div>
  )
}

/** rescan 结果：数字统计 + 冲突 + 跳过原因。 */
export default function WorldSyncResult({ result }) {
  const skipped = Array.isArray(result.skipped) ? result.skipped : []
  const conflicts = Array.isArray(result.conflicts) ? result.conflicts : []

  return (
    <div className="mt-2 rounded-sm border border-white/[0.08] p-2.5">
      <div className="grid grid-cols-4 gap-1.5">
        <Stat label="扫描" value={result.scanned} />
        <Stat label="新增" value={result.added} />
        <Stat label="更新" value={result.updated} />
        <Stat label="未变" value={result.unchanged} />
      </div>
      <p className="mt-1.5 font-mono text-[9px] text-white/30">
        耗时 {result.elapsed_ms ?? '—'} ms
      </p>

      {conflicts.length > 0 && (
        <div className="mt-2">
          <p className="font-mono text-[9px] text-amber-200/60">冲突（{conflicts.length}）</p>
          <ul className="mt-1 space-y-0.5">
            {conflicts.map((conflict, index) => (
              <li key={index} className="text-[10px] text-white/50">
                <AlertTriangle size={9} strokeWidth={1.7} className="mr-1 inline text-amber-300/60" />
                {conflict.field}：{String(conflict.old ?? '空')} → {String(conflict.new ?? '空')}
                {conflict.file ? `（${conflict.file}）` : ''}
              </li>
            ))}
          </ul>
        </div>
      )}

      {skipped.length > 0 && (
        <div className="mt-2">
          <p className="font-mono text-[9px] text-white/35">跳过（{skipped.length}）</p>
          <ul className="mt-1 space-y-0.5">
            {skipped.map((item, index) => (
              <li key={index} className="text-[10px] text-white/40">
                {item.file}：{item.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      <p className="mt-2 text-[9px] leading-relaxed text-white/30">
        文件删除只会标记源缺失，不会删除实体。
      </p>
    </div>
  )
}
