import { useMemo, useState } from 'react'
import { Loader2, RefreshCw } from 'lucide-react'
import HoloDialog from '@/components/HoloDialog'
import { useUserStore } from '@/store/useUserStore'
import TreeNode from './TreeNode'
import { useTreeStore } from './stores/useTreeStore'
import { countTree, filterTreeForRole } from './utils/treeVisibility'

/** 世界树侧栏：磁盘投影 + 新建分类 / 拖拽移动 / 删除。 */
export default function WorldTree({ onOpenFile, onContext, onRefreshed }) {
  const root = useTreeStore((state) => state.root)
  const serverCounts = useTreeStore((state) => state.counts)
  const status = useTreeStore((state) => state.status)
  const error = useTreeStore((state) => state.error)
  const expanded = useTreeStore((state) => state.expanded)
  const load = useTreeStore((state) => state.load)
  const toggle = useTreeStore((state) => state.toggle)
  const createDir = useTreeStore((state) => state.createDir)
  const moveNode = useTreeStore((state) => state.moveNode)
  const removeNode = useTreeStore((state) => state.removeNode)
  const role = useUserStore((state) => state.role)

  const [notice, setNotice] = useState(null)
  const [dialog, setDialog] = useState(null)

  const handleCreate = (node) => {
    setDialog({
      mode: 'prompt',
      title: `在「${node.name || '根目录'}」下新建分类`,
      confirmLabel: '创建',
      onConfirm: async (name) => {
        const result = await createDir(node.path, name)
        if (!result.ok) setNotice(`新建失败：${result.error || `HTTP ${result.status}`}`)
      },
    })
  }

  const handleDelete = (node) => {
    const isDir = node.type === 'dir'
    setDialog({
      mode: 'confirm',
      title: `确认删除${isDir ? '目录' : '文件'}「${node.name}」？`,
      description: isDir
        ? '目录删除会递归处理其下所有文件，且无法从界面恢复。'
        : '删除后无法从界面恢复。',
      confirmLabel: '删除',
      destructive: true,
      onConfirm: async () => {
        const result = await removeNode(node)
        if (!result.ok) setNotice(`删除失败：${result.error || `HTTP ${result.status}`}`)
      },
    })
  }

  const handleMove = async (source, targetDir) => {
    if (!source || !targetDir) return
    const result = await moveNode(source, targetDir)
    if (!result.ok) setNotice(`移动失败：${result.error || `HTTP ${result.status}`}`)
  }

  // role 变化时 useMemo 立即重算，无需刷新页面。
  const visibleRoot = useMemo(() => filterTreeForRole(root, role), [root, role])
  const visibleCounts = useMemo(
    () => (role === 'admin' ? serverCounts : countTree(visibleRoot)),
    [role, serverCounts, visibleRoot],
  )
  const children = visibleRoot?.children || []

  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-white/[0.06]">
      <div className="flex shrink-0 items-center gap-2 border-b border-white/[0.06] px-3 py-2">
        <p className="font-mono text-[9px] tracking-[0.18em] text-white/35">WORLD TREE</p>
        {visibleCounts && (
          <span className="font-mono text-[8px] text-white/25">
            {visibleCounts.dirs ?? 0} 目录 / {visibleCounts.files ?? 0} 文件
            {role !== 'admin' ? ' · 玩家视角' : ''}
          </span>
        )}
        <button
          type="button"
          onClick={async () => {
            await load()
            onRefreshed?.()
          }}
          aria-label="刷新世界树"
          className="ml-auto text-white/30 hover:text-white/70"
        >
          <RefreshCw size={11} strokeWidth={1.8} />
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto py-1">
        {status === 'loading' && (
          <div className="flex items-center gap-2 px-3 py-3 text-white/35">
            <Loader2 size={11} strokeWidth={1.8} className="animate-spin" />
            <span className="font-mono text-[9px]">正在扫描世界目录…</span>
          </div>
        )}
        {status === 'error' && (
          <p className="px-3 py-2 text-[10px] leading-relaxed text-white/45">
            数据源读取失败：{error}
          </p>
        )}
        {status === 'ready' && children.length === 0 && (
          <div className="px-3 py-3">
            <p className="text-[10px] leading-relaxed text-white/45">当前数据源为空</p>
            {role === 'admin' ? (
              <p className="mt-1 font-mono text-[8px] leading-relaxed text-white/25">
                GET /api/world/tree 返回空数组；页面只渲染接口返回的内容，不生成虚构节点。
              </p>
            ) : (
              <p className="mt-1 font-mono text-[8px] leading-relaxed text-white/25">
                玩家视角下没有可见的实体或剧情内容；切换管理员视角可查看全量旧数据。
              </p>
            )}
          </div>
        )}
        {status === 'ready' && children.length > 0 && visibleCounts?.files === 0 && (
          <div className="border-b border-white/[0.06] px-3 py-2">
            <p className="text-[10px] text-white/45">当前数据源为空（0 个文件）</p>
            <p className="mt-1 font-mono text-[8px] leading-relaxed text-white/25">
              接口只返回空目录；页面如实渲染，不生成虚构节点。
            </p>
          </div>
        )}
        {status === 'ready' && visibleRoot && (
          <TreeNode
            node={{ ...visibleRoot, children }}
            depth={0}
            expanded={expanded}
            onToggle={toggle}
            onOpenFile={onOpenFile}
            onMove={handleMove}
            onCreate={handleCreate}
            onDelete={handleDelete}
            onContext={onContext}
          />
        )}
      </div>

      <HoloDialog
        key={dialog?.title || 'holo-dialog'}
        open={Boolean(dialog)}
        mode={dialog?.mode}
        title={dialog?.title}
        description={dialog?.description}
        confirmLabel={dialog?.confirmLabel}
        destructive={dialog?.destructive}
        onConfirm={dialog?.onConfirm}
        onClose={() => setDialog(null)}
      />

      {notice && (
        <p className="shrink-0 border-t border-red-400/20 px-3 py-1.5 text-[9px] text-red-300/75">
          {notice}
        </p>
      )}
      <p className="shrink-0 border-t border-white/[0.06] px-3 py-1.5 font-mono text-[8px] leading-relaxed text-white/25">
        树是磁盘投影，每次展开/刷新重新扫描；后端扫描上限 8 层。
      </p>
    </aside>
  )
}
