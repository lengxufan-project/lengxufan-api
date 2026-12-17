import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, Loader2, Upload } from 'lucide-react'
import RoleToggle from '@/components/RoleToggle'
import { useUserStore } from '@/store/useUserStore'
import GraphCanvas from './GraphCanvas'
import Sandbox3D from './Sandbox3D'
import { useGraphStore } from './stores/useGraphStore'
import { buildGraph } from './utils/graphLayout'

/**
 * WorldView：2.5D 世界沙盘（本地占位数据）+ 实体关系图（后端接口）。
 *
 * - 默认进入 2.5D 沙盘：即使 /api/v2/entities 未就绪也能看到世界结构；
 * - 关系图接口失败时只在关系图模式内展示一条非阻塞提示 + 重试，
 *   不再整屏红字报错，也不会把沙盘一起打死；
 * - 路径 / 方法沿用既有契约，不为 404 加兜底假数据。
 */
export default function WorldGraphView({
  onBack,
  onOpenCodex,
  onOpenImport,
  onEstablishLink,
}) {
  const role = useUserStore((state) => state.role)
  const entities = useGraphStore((state) => state.entities)
  const relations = useGraphStore((state) => state.relations)
  const status = useGraphStore((state) => state.status)
  const error = useGraphStore((state) => state.error)
  const relationWarning = useGraphStore((state) => state.relationWarning)
  const load = useGraphStore((state) => state.load)

  const [view, setView] = useState('sandbox')
  const [selection, setSelection] = useState(null)
  const fogRef = useRef(null)

  useEffect(() => {
    load()
  }, [load])

  // 视角切换后旧选中项（含旧标签）不展示；标记 forRole 比在 effect 里清 state 更直接。
  const activeSelection = selection && selection.forRole === role ? selection : null
  const handleSelection = (value) =>
    setSelection(value ? { ...value, forRole: role } : null)

  const { nodes, edges, hasRelations } = useMemo(
    () => buildGraph(entities, relations, role),
    [entities, relations, role],
  )

  const handleMouseMove = (event) => {
    const element = fogRef.current
    if (!element) return
    const rect = element.getBoundingClientRect()
    element.style.setProperty('--fog-x', `${event.clientX - rect.left}px`)
    element.style.setProperty('--fog-y', `${event.clientY - rect.top}px`)
  }

  return (
    <section className="absolute inset-0 flex flex-col bg-tech-bg">
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-white/[0.08] px-4">
        <button type="button" onClick={onBack} aria-label="返回" className="text-white/40 hover:text-white">
          <ArrowLeft size={16} strokeWidth={1.8} />
        </button>
        <div className="min-w-0">
          <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/40">
            GRAPH // 世界关系图
          </p>
          <h1 className="truncate text-sm font-medium text-white">
            {view === 'sandbox' ? '世界沙盘 · 2.5D' : '势力 · 角色关系网'}
          </h1>
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <div className="flex items-center gap-0.5 rounded-sm border border-white/10 p-0.5">
            <button
              type="button"
              onClick={() => setView('sandbox')}
              aria-pressed={view === 'sandbox'}
              className={[
                'rounded-sm px-2 py-0.5 font-mono text-[10px] tracking-[0.08em] transition-colors',
                view === 'sandbox'
                  ? 'bg-white/[0.08] text-cyan-100'
                  : 'text-white/45 hover:text-white/75',
              ].join(' ')}
            >
              2.5D 沙盘
            </button>
            <button
              type="button"
              onClick={() => setView('graph')}
              aria-pressed={view === 'graph'}
              className={[
                'rounded-sm px-2 py-0.5 font-mono text-[10px] tracking-[0.08em] transition-colors',
                view === 'graph'
                  ? 'bg-white/[0.08] text-cyan-100'
                  : 'text-white/45 hover:text-white/75',
              ].join(' ')}
            >
              关系图
            </button>
          </div>
          <RoleToggle />
          {role === 'admin' && (
            <>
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
                onClick={onOpenCodex}
                className="rounded-sm border border-white/12 px-2 py-1 text-[10px] text-white/65 hover:border-white/30"
              >
                档案库
              </button>
            </>
          )}
        </div>
      </header>

      <div
        ref={fogRef}
        onMouseMove={role !== 'admin' && view === 'graph' ? handleMouseMove : undefined}
        className="relative min-h-0 flex-1"
      >
        {view === 'sandbox' && <Sandbox3D />}

        {view === 'graph' && (
          <>
            {/* 非阻塞提示：接口失败不占满屏、不用红色报错打断使用 */}
            {status === 'error' && (
              <div
                role="status"
                className="absolute inset-x-3 top-3 z-20 flex flex-wrap items-center gap-3 border px-3 py-2 font-mono text-[9px] tracking-[0.1em] backdrop-blur-sm"
                style={{
                  borderColor: 'rgba(251,191,36,0.28)',
                  background: 'rgba(255,255,255,0.04)',
                  color: 'rgba(253,230,138,0.72)',
                }}
              >
                <span className="whitespace-nowrap">关系图数据暂不可用</span>
                <span className="whitespace-nowrap text-white/35">{error}</span>
                <button
                  type="button"
                  onClick={load}
                  className="ml-auto rounded-sm border border-white/15 px-2 py-0.5 text-white/60 hover:border-white/30"
                >
                  重试
                </button>
              </div>
            )}

            {status === 'loading' && (
              <div className="flex h-full items-center gap-2 justify-center text-white/40">
                <Loader2 size={14} strokeWidth={1.8} className="animate-spin" />
                <span className="font-mono text-[10px]">正在拉取实体与关系…</span>
              </div>
            )}

            {status === 'error' && (
              <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
                <p className="text-[11px] text-white/55">关系图接口未就绪</p>
                <p className="font-mono text-[10px] text-white/30">{error}</p>
                <p className="mt-1 font-mono text-[9px] tracking-[0.12em] text-cyan-200/40">
                  可先切换到「2.5D 沙盘」浏览本地节点
                </p>
              </div>
            )}

            {status === 'ready' && entities.length === 0 && (
              <div className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
                <p className="text-[12px] text-white/55">
                  {role === 'admin' ? '暂无实体，先做数据接入' : '当前世界尚未建立可见实体'}
                </p>
                {role === 'admin' && (
                  <button
                    type="button"
                    onClick={onOpenImport}
                    className="inline-flex items-center gap-1 rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-3 py-1.5 text-[11px] text-cyan-100"
                  >
                    <Upload size={11} strokeWidth={1.8} />
                    数据接入
                  </button>
                )}
              </div>
            )}

            {status === 'ready' && entities.length > 0 && (
              <GraphCanvas
                nodes={nodes}
                edges={edges}
                hasRelations={hasRelations}
                relationWarning={relationWarning}
                selection={activeSelection}
                onSelection={handleSelection}
                onEstablishLink={onEstablishLink}
              />
            )}

            {role !== 'admin' && status === 'ready' && entities.length > 0 && (
              <div
                aria-hidden
                className="pointer-events-none absolute inset-0 z-10"
                style={{
                  background:
                    'radial-gradient(circle 96px at var(--fog-x, 50%) var(--fog-y, 50%), rgba(2,6,23,0.02) 0%, rgba(2,6,23,0.52) 68%, rgba(2,6,23,0.64) 100%)',
                }}
              />
            )}
          </>
        )}
      </div>
    </section>
  )
}
