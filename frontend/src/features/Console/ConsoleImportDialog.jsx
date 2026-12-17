import { useState } from 'react'
import { X } from 'lucide-react'
import { describeImportResult } from '@/api/importApi'
import ImportDropzone from '@/features/Import/ImportDropzone'

/** 左栏「数据接入」弹层：只提交绝对路径，由后端读取，不打开浏览器文件选择器。 */
export default function ConsoleImportDialog({ onClose, onImported }) {
  const [done, setDone] = useState(null)

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/60 px-4">
      <div className="max-h-[88vh] w-full max-w-xl overflow-y-auto rounded-sm border border-white/12 bg-[#040b16] p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/40">
              INGEST // 数据接入
            </p>
            <h2 className="mt-0.5 text-sm text-white/90">按绝对路径接入设定</h2>
            <p className="mt-1 font-mono text-[8px] leading-relaxed text-white/25">
              仅管理员可用。前端不读取本地文件，路径由后端解析；后端缺少
              /api/import/from_path 时会明确失败，不伪造写入。
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="关闭" className="text-white/35 hover:text-white/70">
            <X size={14} strokeWidth={1.8} />
          </button>
        </div>

        <div className="mt-3 space-y-3">
          {!done && (
            <ImportDropzone
              onResult={(data) => {
                setDone(data || {})
                onImported?.(data || {})
              }}
            />
          )}
          {done && (
            <p className="rounded-sm border border-cyan-300/20 px-3 py-2 text-[10px] text-cyan-100/70">
              接入完成：{describeImportResult(done)}
              <span className="mt-1 block text-white/35">左栏世界树已即时刷新。</span>
            </p>
          )}
          {done && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={onClose}
                className="rounded-sm border border-cyan-300/30 px-3 py-1.5 text-[11px] text-cyan-100"
              >
                关闭
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
