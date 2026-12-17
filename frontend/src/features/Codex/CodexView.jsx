import { useEffect, useRef, useState } from 'react'
import { useUserStore } from '@/store/useUserStore'
import CodexArticle from './CodexArticle'
import CodexHeader from './CodexHeader'
import CodexTree from './CodexTree'
import EntityWizard from './EntityWizard'
import VisualSettingsPanel from './VisualSettingsPanel'
import WorldConfigPanel from './WorldConfigPanel'
import WorldEventsPanel from './WorldEventsPanel'
import useCodexExport from './hooks/useCodexExport'
import { useCodexStore } from './stores/useCodexStore'
import { isEntryLocked } from './utils/codexAccess'

const PANES = [
  { id: 'archive', label: '档案' },
  { id: 'visual', label: '视觉设定' },
  { id: 'world', label: '世界目录' },
]

/**
 * 设定集阅览室（Codex stage）。
 * 左侧目录、右侧三页签：档案 / 视觉设定 / 世界目录。
 */
export default function CodexView({ onBack, onOpenImport, onOpenGraph }) {
  const role = useUserStore((state) => state.role)
  const unlocked = useUserStore((state) => state.unlocked)
  const activeType = useCodexStore((state) => state.activeType)
  const query = useCodexStore((state) => state.query)
  const items = useCodexStore((state) => state.items)
  const listLoading = useCodexStore((state) => state.listLoading)
  const listError = useCodexStore((state) => state.listError)
  const selected = useCodexStore((state) => state.selected)
  const markdown = useCodexStore((state) => state.markdown)
  const markdownLoading = useCodexStore((state) => state.markdownLoading)
  const markdownError = useCodexStore((state) => state.markdownError)
  const supplement = useCodexStore((state) => state.supplement)
  const setType = useCodexStore((state) => state.setType)
  const setQuery = useCodexStore((state) => state.setQuery)
  const loadList = useCodexStore((state) => state.loadList)
  const selectEntity = useCodexStore((state) => state.selectEntity)

  const [pane, setPane] = useState('archive')
  const [wizardOpen, setWizardOpen] = useState(false)
  const [eventsCollapsed, setEventsCollapsed] = useState(true)
  const searchTimer = useRef(null)
  const exportState = useCodexExport()
  useEffect(() => {
    loadList('character')
  }, [loadList])

  const handleQuery = (value) => {
    setQuery(value)
    clearTimeout(searchTimer.current)
    searchTimer.current = setTimeout(() => loadList(), 450)
  }

  const locked = isEntryLocked(selected, role, unlocked)
  return (
    <section className="absolute inset-0 flex flex-col bg-tech-bg">
      <CodexHeader
        onBack={onBack}
        onOpenImport={onOpenImport}
        onCreate={() => setWizardOpen(true)}
        onOpenGraph={onOpenGraph}
        exportState={exportState}
      />

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <div className="flex min-h-0 flex-col lg:w-[248px] lg:shrink-0">
          <CodexTree
            activeType={activeType}
            onType={setType}
            query={query}
            onQuery={handleQuery}
            items={items}
            loading={listLoading}
            error={listError}
            selected={selected}
            onSelect={selectEntity}
            onReload={() => loadList()}
            role={role}
            unlocked={unlocked}
          />
          {role === 'admin' && (
            <WorldEventsPanel
              collapsed={eventsCollapsed}
              onToggle={() => setEventsCollapsed((value) => !value)}
            />
          )}
        </div>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <div className="flex shrink-0 items-center gap-1 border-b border-white/[0.06] px-3 py-1.5">
            {PANES.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setPane(item.id)}
                className={`rounded-sm border px-2.5 py-[2px] font-mono text-[9px] ${
                  pane === item.id
                    ? 'border-cyan-300/35 bg-cyan-400/10 text-cyan-100'
                    : 'border-white/[0.06] text-white/35 hover:text-white/60'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto">
            {pane === 'archive' && (
              <CodexArticle
                entity={selected}
                markdown={markdown}
                markdownLoading={markdownLoading}
                markdownError={markdownError}
                supplement={supplement}
                locked={locked}
              />
            )}
            {pane === 'visual' && <VisualSettingsPanel />}
            {pane === 'world' && <WorldConfigPanel />}
          </div>
        </div>
      </div>

      {wizardOpen && (
        <EntityWizard
          onClose={() => setWizardOpen(false)}
          onOpenGraph={onOpenGraph}
        />
      )}
    </section>
  )
}
