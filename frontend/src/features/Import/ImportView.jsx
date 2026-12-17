import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import ImportDropzone from './ImportDropzone'
import ImportResult from './ImportResult'

/** 后端返回结构 → ImportResult 需要的计数结构。缺少字段时按 0 展示，不伪造写入。 */
function toResultView(payload) {
  const data = payload || {}
  const entities = data.entities ?? data.entity_count ?? data.items?.length ?? 0
  const relations = data.relations ?? data.relation_count ?? 0
  return {
    entities: Array.isArray(entities) ? entities.length : entities,
    relations: Array.isArray(relations) ? relations.length : relations,
    skipped: data.skipped || [],
    issues: data.issues || [],
    batchFailures: data.batch_failures || [],
    parseMode: data.parse_mode || data.parseMode || 'rule',
  }
}

/**
 * 数据接入中心（仅管理员）。
 * 前端只提交绝对路径，不打开本地文件选择器；后端未注册 /api/import/from_path 时
 * 由 ImportDropzone 显示明确失败原因。
 */
export default function ImportView({ onBack, onOpenCodex, onOpenGraph }) {
  const [result, setResult] = useState(null)

  return (
    <section className="absolute inset-0 flex flex-col bg-tech-bg">
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-white/[0.08] px-4">
        <button type="button" onClick={onBack} aria-label="返回" className="text-white/40 hover:text-white">
          <ArrowLeft size={16} strokeWidth={1.8} />
        </button>
        <div>
          <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/40">
            INGEST // 数据接入
          </p>
          <h1 className="text-sm font-medium text-white">数据接入 · 绝对路径</h1>
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        <div className="mx-auto max-w-2xl space-y-4">
          {!result && (
            <>
              <ImportDropzone onResult={(payload) => setResult(toResultView(payload))} />
              <p className="font-mono text-[9px] leading-relaxed text-white/25">
                说明：浏览器不会读取本地文件。路径由后端按管理员权限解析；若后端缺少
                /api/import/from_path，界面会明确提示“不存在”，不会伪装成功。
              </p>
            </>
          )}

          {result && (
            <>
              <ImportResult result={result} onOpenCodex={onOpenCodex} onOpenGraph={onOpenGraph} />
              <button
                type="button"
                onClick={() => setResult(null)}
                className="font-mono text-[10px] text-white/40 hover:text-white/70"
              >
                接入其它路径
              </button>
            </>
          )}
        </div>
      </div>
    </section>
  )
}
