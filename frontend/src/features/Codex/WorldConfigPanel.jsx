import { useState } from 'react'
import { FolderCog, Loader2, RefreshCw, Save } from 'lucide-react'
import useWorldConfig from './hooks/useWorldConfig'
import WorldSyncResult from './WorldSyncResult'

function Badge({ ok, label }) {
  return (
    <span
      className={`rounded-sm border px-1.5 py-[1px] font-mono text-[8px] ${
        ok ? 'border-emerald-300/30 text-emerald-200/65' : 'border-red-400/30 text-red-300/70'
      }`}
    >
      {label}
    </span>
  )
}

function Count({ label, value }) {
  return (
    <p className="font-mono text-[9px] text-white/35">
      {label} <span className="text-white/70">{value ?? 0}</span>
    </p>
  )
}

/** 世界目录配置：路径由后端配置，浏览器不做目录选择器。 */
export default function WorldConfigPanel() {
  const {
    config, status, error, reload,
    saving, saveError, save,
    rescanning, scanResult, scanError, scan,
  } = useWorldConfig()
  const [draft, setDraft] = useState(null)
  const [full, setFull] = useState(false)

  if (status === 'loading') {
    return (
      <div className="flex items-center gap-2 p-6 text-white/40">
        <Loader2 size={13} strokeWidth={1.8} className="animate-spin" />
        <span className="font-mono text-[10px]">正在读取世界目录配置…</span>
      </div>
    )
  }

  if (status === 'error') {
    return (
      <div className="p-6">
        <p className="text-[11px] text-red-300/75">配置读取失败：{error}</p>
        <button type="button" onClick={reload} className="mt-2 rounded-sm border border-white/15 px-3 py-1 text-[10px] text-white/60">
          重试
        </button>
      </div>
    )
  }

  const pathValue = draft ?? config?.world_dir ?? ''
  const counts = config?.file_counts || {}

  return (
    <div className="space-y-4 p-4">
      <section className="rounded-sm border border-white/[0.08] p-3">
        <div className="flex items-center gap-2">
          <FolderCog size={12} strokeWidth={1.7} className="text-cyan-200/50" />
          <p className="font-mono text-[9px] tracking-[0.16em] text-white/35">WORLD DIR</p>
          <span className="ml-auto flex gap-1.5">
            <Badge ok={config?.exists} label={config?.exists ? '存在' : '不存在'} />
            <Badge ok={config?.writable} label={config?.writable ? '可写' : '不可写'} />
          </span>
        </div>

        <div className="mt-2 flex flex-col gap-1.5 sm:flex-row">
          <input
            value={pathValue}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="后端配置的绝对路径，如 D:\\world"
            className="min-w-0 flex-1 rounded-sm border border-white/10 bg-transparent px-2 py-1 font-mono text-[10px] text-white/70 placeholder:text-white/25 focus:border-cyan-300/40 focus:outline-none"
          />
          <button
            type="button"
            disabled={saving || !pathValue.trim()}
            onClick={async () => {
              const ok = await save(pathValue.trim())
              if (ok) setDraft(null)
            }}
            className="inline-flex items-center justify-center gap-1 rounded-sm border border-cyan-300/35 px-2.5 py-1 text-[10px] text-cyan-100/85 disabled:opacity-40"
          >
            {saving ? <Loader2 size={10} strokeWidth={1.8} className="animate-spin" /> : <Save size={10} strokeWidth={1.8} />}
            保存
          </button>
        </div>

        {saveError && <p className="mt-1.5 text-[10px] text-red-300/75">{saveError}</p>}

        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
          <Count label="角色" value={counts.characters} />
          <Count label="势力" value={counts.factions} />
          <Count label="场景" value={counts.scenes} />
        </div>
      </section>

      <section className="rounded-sm border border-white/[0.08] p-3">
        <div className="flex items-center justify-between gap-2">
          <p className="font-mono text-[9px] tracking-[0.16em] text-white/35">RESCAN</p>
          <label className="flex cursor-pointer items-center gap-1.5 font-mono text-[9px] text-white/40">
            <input
              type="checkbox"
              checked={full}
              onChange={(event) => setFull(event.target.checked)}
              className="h-3 w-3 accent-cyan-400"
            />
            full（完整重扫）
          </label>
        </div>
        <button
          type="button"
          disabled={rescanning}
          onClick={() => scan(full)}
          className="mt-2 inline-flex items-center gap-1.5 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1 text-[10px] text-cyan-100 disabled:opacity-45"
        >
          {rescanning ? <Loader2 size={11} strokeWidth={1.8} className="animate-spin" /> : <RefreshCw size={11} strokeWidth={1.8} />}
          {rescanning ? '同步中…' : '一键同步外部修改'}
        </button>

        {scanError && <p className="mt-2 text-[10px] text-red-300/75">同步失败：{scanError}</p>}
        {scanResult && <WorldSyncResult result={scanResult} />}
      </section>

      <p className="rounded-sm border border-white/[0.06] px-2.5 py-2 text-[9px] leading-relaxed text-white/35">
        修改请用 Typora / Obsidian 编辑该目录下的 .md，保存后点此同步；文件删除只会标记源缺失，不会删除实体。
        目录由后端配置，不在浏览器中选择。
      </p>
    </div>
  )
}
