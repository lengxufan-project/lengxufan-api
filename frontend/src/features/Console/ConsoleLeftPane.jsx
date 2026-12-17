import { Upload } from 'lucide-react'
import WorldTree from '@/features/Tree/WorldTree'
import SyncStatusBar from '@/features/Tree/components/SyncStatusBar'
import FactionIndex from './FactionIndex'
import WorldRulesPanel from './WorldRulesPanel'

const TABS = [
  { id: 'tree', label: '世界树' },
  { id: 'faction', label: '阵营 / 分类' },
  { id: 'rules', label: '世界规则' },
]

/** 左栏：世界树（磁盘目录）/ 阵营分类 / 世界规则 三视角切换 + 导入旧数据。 */
export default function ConsoleLeftPane({
  tab,
  onTabChange,
  onOpenFile,
  onContext,
  onRefreshed,
  onImport,
  onSynced,
  refreshToken,
  onSelectFaction,
  onPickDir,
}) {
  return (
    <aside className="flex h-full min-h-0 flex-col">
      <div className="shrink-0 space-y-1.5 border-b border-white/[0.06] px-2 py-2">
        <div className="flex items-center gap-1">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onTabChange(item.id)}
              className={`rounded-sm border px-2 py-[2px] font-mono text-[9px] ${
                tab === item.id
                  ? 'border-cyan-300/35 bg-cyan-400/10 text-cyan-100'
                  : 'border-white/[0.06] text-white/35 hover:text-white/60'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={onImport}
          className="inline-flex w-full items-center justify-center gap-1.5 rounded-sm border border-cyan-300/30 px-2 py-1 text-[10px] text-cyan-100/85 hover:border-cyan-300/55"
        >
          <Upload size={11} strokeWidth={1.8} />
          数据接入
        </button>
      </div>

      <div className="flex min-h-0 flex-1 flex-col">
        {tab === 'tree' && (
          <WorldTree onOpenFile={onOpenFile} onContext={onContext} onRefreshed={onRefreshed} />
        )}
        {tab === 'faction' && (
          <FactionIndex
            refreshToken={refreshToken}
            onSelectFaction={onSelectFaction}
            onPickDir={onPickDir}
          />
        )}
        {tab === 'rules' && <WorldRulesPanel />}
      </div>

      {tab === 'tree' && (
        <div className="shrink-0 border-t border-white/[0.06] px-2 py-1">
          <SyncStatusBar onSynced={onSynced} />
        </div>
      )}
    </aside>
  )
}
