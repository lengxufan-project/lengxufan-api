import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, FolderOpen, RefreshCw, Share2, SlidersHorizontal } from 'lucide-react'
import { createEntity } from '@/api/codexApi'
import { describeImportResult } from '@/api/importApi'
import { openWorldFolder } from '@/api/worldConsoleApi'
import { fetchWorldFileMarkdown } from '@/api/worldTreeApi'
import HoloDialog from '@/components/HoloDialog'
import { useCodexStore } from '@/features/Codex/stores/useCodexStore'
import { useTreeStore } from '@/features/Tree/stores/useTreeStore'
import ConsoleDetail from './ConsoleDetail'
import ConsoleImportDialog from './ConsoleImportDialog'
import ConsoleLeftPane from './ConsoleLeftPane'
import ConsoleRightPane from './ConsoleRightPane'
import TreeContextMenu from './TreeContextMenu'

const nameKey = (value) => String(value || '').trim().toLowerCase()

function flattenFiles(node, out = []) {
  if (!node) return out
  if (node.type === 'file') out.push(node)
  ;(node.children || []).forEach((child) => flattenFiles(child, out))
  return out
}

/** 名称 → 实体（同名保留多行，按“待裁决”处理，不自动合并）。 */
function buildIndex(files, items) {
  const map = new Map()
  const push = (name, entry) => {
    const key = nameKey(name)
    if (!key) return
    const rows = map.get(key) || []
    if (!rows.some((row) => row.entity_id === entry.entity_id)) rows.push(entry)
    map.set(key, rows)
  }
  files.forEach((file) => {
    if (!file.entity_id) return
    const entry = {
      entity_id: file.entity_id,
      entity_type: file.entity_type || 'character',
      name: file.display_name || file.name,
    }
    push(file.name, entry)
    push(file.display_name, entry)
  })
  items.forEach((item) => push(item.name, item))
  return map
}

/** 右键目标落点：文件取其所在目录，目录取自身。 */
function dirOf(node) {
  if (!node) return ''
  if (node.type === 'dir') return node.path || ''
  const path = String(node.path || '')
  const index = path.lastIndexOf('/')
  return index === -1 ? '' : path.slice(0, index)
}

/**
 * 创世终端：左栏（世界树 / 阵营 / 世界规则）+ 中栏（正文 / 双向链接 / 反向链接）
 * + 右栏（理念矩阵与操作指南）。三栏只是既有视图的重新编排，不新增后端端点。
 */
export default function CreatorConsoleView({ onBack, onOpenCodex, onOpenGraph }) {
  const root = useTreeStore((state) => state.root)
  const counts = useTreeStore((state) => state.counts)
  const loadTree = useTreeStore((state) => state.load)
  const createDir = useTreeStore((state) => state.createDir)
  const moveNode = useTreeStore((state) => state.moveNode)
  const items = useCodexStore((state) => state.items)
  const total = useCodexStore((state) => state.total)
  const selected = useCodexStore((state) => state.selected)
  const selectEntity = useCodexStore((state) => state.selectEntity)
  const loadList = useCodexStore((state) => state.loadList)

  const [tab, setTab] = useState('tree')
  const [menu, setMenu] = useState(null)
  const [importOpen, setImportOpen] = useState(false)
  const [toolsOpen, setToolsOpen] = useState(false)
  const [notice, setNotice] = useState(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [wikiNotice, setWikiNotice] = useState(null)
  const [dialog, setDialog] = useState(null)
  const [rawDoc, setRawDoc] = useState(null)
  const rawRequestRef = useRef('')

  useEffect(() => {
    Promise.resolve().then(async () => {
      await loadTree()
      await loadList('character', 50)
    })
  }, [loadTree, loadList])

  useEffect(() => {
    if (!notice) return undefined
    const timer = window.setTimeout(() => setNotice(null), 3600)
    return () => window.clearTimeout(timer)
  }, [notice])

  const refreshAll = useCallback(async () => {
    await loadTree()
    await loadList('character', 50)
    const current = useCodexStore.getState().selected
    if (current?.entity_id) await useCodexStore.getState().selectEntity(current)
    setRefreshToken((value) => value + 1)
  }, [loadTree, loadList])

  /** 数据接入成功：刷新左侧树，并用 Toast 展示后端返回的四个计数字段。 */
  const handleImported = useCallback(async (data) => {
    await refreshAll()
    setNotice(`接入完成：${describeImportResult(data)}`)
  }, [refreshAll])

  const files = useMemo(() => flattenFiles(root), [root])
  const index = useMemo(() => buildIndex(files, items), [files, items])

  const resolveWikiLink = useCallback(
    (name) => (index.get(nameKey(name)) || []).length,
    [index],
  )

  const openEntity = useCallback((entity) => {
    setWikiNotice(null)
    rawRequestRef.current = ''
    setRawDoc(null)
    selectEntity({
      entity_id: entity.entity_id,
      entity_type: entity.entity_type || 'character',
      name: entity.name || entity.display_name || entity.entity_id,
    })
  }, [selectEntity])

  const loadRawDoc = useCallback(async (node) => {
    const path = String(node?.path || '')
    if (!path) return
    rawRequestRef.current = path
    const base = {
      path,
      name: node?.display_name || node?.name || path,
      status: 'loading',
      markdown: '',
      error: null,
      truncated: false,
      chars: null,
    }
    setRawDoc(base)

    const result = await fetchWorldFileMarkdown(path)
    if (rawRequestRef.current !== path) return

    if (result.ok) {
      const data = result.data
      const markdown =
        typeof data === 'string'
          ? data
          : data?.markdown || data?.content || ''
      setRawDoc({
        ...base,
        status: 'ready',
        markdown,
        truncated: typeof data === 'object' && data ? Boolean(data.truncated) : false,
        chars:
          typeof data === 'object' && data && typeof data.chars === 'number'
            ? data.chars
            : null,
      })
      return
    }

    const message = result.error?.message || result.error || `HTTP ${result.status}`
    setRawDoc({
      ...base,
      status: result.notReady ? 'notReady' : 'error',
      error: result.notReady
        ? '正文读取接口待后端上线：世界树已真实显示该文件，但按路径读取 Markdown 的路由暂不可用（未伪造正文）。'
        : `正文读取失败：${message}`,
    })
  }, [])

  /** 同步结果：成功刷新树与当前文档，404/405 只提示“同步能力待后端上线”。 */
  const handleSynced = useCallback(async (summary = {}) => {
    if (!summary.ok) {
      setNotice(
        summary.notReady
          ? '同步能力待后端上线'
          : `同步失败：${summary.error || '未知错误'}`,
      )
      return
    }
    await refreshAll()
    if (rawDoc?.path) await loadRawDoc({ path: rawDoc.path, name: rawDoc.name })
    setNotice(
      summary.changedCount == null
        ? '同步完成'
        : `同步完成：${summary.changedCount} 项变更`,
    )
  }, [refreshAll, rawDoc, loadRawDoc])

  const handleWikiLink = useCallback((name) => {
    const rows = index.get(nameKey(name)) || []
    if (rows.length === 1) {
      openEntity(rows[0])
      return
    }
    setWikiNotice(rows.length > 1 ? { type: 'ambiguous', name, rows } : { type: 'missing', name })
  }, [index, openEntity])

  const handleCreateMissing = useCallback(async () => {
    if (wikiNotice?.type !== 'missing') return
    const result = await createEntity({ name: wikiNotice.name, entityType: 'character' })
    if (!result.ok) {
      setNotice(`新建失败：${result.error || `HTTP ${result.status}`}`)
      return
    }
    const entity = result.data?.entity || result.data?.item || result.data
    setWikiNotice(null)
    await refreshAll()
    if (entity?.entity_id) openEntity(entity)
    setNotice(`已新建「${wikiNotice.name}」`)
  }, [wikiNotice, refreshAll, openEntity])

  /** 只做中栏局部内容替换：有 entity_id 走既有实体 Markdown，否则走原始文档读取。 */
  const handleOpenFile = useCallback((node) => {
    if (node?.entity_id) {
      openEntity({
        entity_id: node.entity_id,
        entity_type: node.entity_type,
        name: node.display_name || node.name,
      })
      return
    }
    setWikiNotice(null)
    useCodexStore.setState({
      selected: null,
      markdown: '',
      markdownError: null,
      supplement: null,
    })
    loadRawDoc(node)
  }, [openEntity, loadRawDoc])

  const handleContext = useCallback((node, event) => {
    setMenu({ node, x: event.clientX, y: event.clientY })
  }, [])

  const handleOpenFolder = useCallback(async () => {
    const result = await openWorldFolder()
    if (result.ok) {
      setNotice('已请求后端打开世界目录，请在系统资源管理器中确认')
      return
    }
    setNotice(
      result.notReady
        ? '后端未就绪：/api/world/open_folder 尚未注册（404/405）'
        : `打开本地文件夹失败：${result.error || `HTTP ${result.status}`}`,
    )
  }, [])

  const handleNewDir = useCallback((node) => {
    setDialog({
      mode: 'prompt',
      title: '新建分类名称',
      confirmLabel: '创建',
      onConfirm: async (name) => {
        const result = await createDir(dirOf(node), name)
        if (!result.ok) setNotice(`新建分类失败：${result.error || `HTTP ${result.status}`}`)
        else await refreshAll()
      },
    })
  }, [createDir, refreshAll])

  const handleNewCharacter = useCallback((node) => {
    setDialog({
      mode: 'prompt',
      title: '新建角色名称',
      confirmLabel: '创建',
      onConfirm: async (name) => {
        const created = await createEntity({ name, entityType: 'character' })
        if (!created.ok) {
          // 不伪造成功：后端不可用时只提示失败，数据未落盘。
          setNotice(
            `新建角色失败：${created.error || `HTTP ${created.status}`} · 未落盘，已降级为本地暂存（仅当前会话）`,
          )
          return
        }
        const entity = created.data?.entity || created.data?.item || created.data
        const markdownPath = entity?.markdown_path || created.data?.markdown_path
        if (!markdownPath) {
          setNotice('角色已创建，但响应缺少 markdown_path，无法移入目标目录')
          await refreshAll()
          return
        }
        const moved = await moveNode(markdownPath, dirOf(node))
        await refreshAll()
        if (!moved.ok) setNotice(`角色已创建，但移动到目标目录失败：${moved.error || `HTTP ${moved.status}`}`)
        else if (entity?.entity_id) openEntity(entity)
      },
    })
  }, [moveNode, refreshAll, openEntity])

  return (
    <section className="absolute inset-0 z-40 flex flex-col overflow-hidden bg-tech-bg">
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-white/[0.08] px-3 sm:px-4">
        <button type="button" onClick={onBack} aria-label="返回中枢" className="text-white/40 hover:text-white">
          <ArrowLeft size={16} strokeWidth={1.8} />
        </button>
        <div className="min-w-0">
          <p className="font-mono text-[8px] tracking-[0.2em] text-cyan-200/40">
            CREATOR TERMINAL // 创世终端
          </p>
          <h1 className="truncate text-sm font-medium text-white">世界树 · 档案 · 理念矩阵</h1>
        </div>

        <div className="ml-auto flex items-center gap-2">
          <button
            type="button"
            onClick={handleOpenFolder}
            className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-1 text-[10px] text-white/55 hover:border-white/30"
            title="由后端打开它配置的世界目录，不是浏览器授权的本地目录"
          >
            <FolderOpen size={10} strokeWidth={1.8} />
            <span className="hidden sm:inline">打开本地文件夹</span>
          </button>
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-1 text-[10px] text-white/55 hover:border-white/30"
          >
            <RefreshCw size={10} strokeWidth={1.8} />
            刷新
          </button>
          <button
            type="button"
            onClick={() => setToolsOpen(true)}
            className="inline-flex items-center gap-1 rounded-sm border border-white/12 px-2 py-1 text-[10px] text-white/55 hover:border-white/30 xl:hidden"
          >
            <SlidersHorizontal size={10} strokeWidth={1.8} />
            工具
          </button>
          <button
            type="button"
            onClick={onOpenGraph}
            className="hidden items-center gap-1 rounded-sm border border-cyan-300/30 px-2 py-1 text-[10px] text-cyan-100/80 hover:border-cyan-300/55 sm:inline-flex"
          >
            <Share2 size={10} strokeWidth={1.8} />
            关系图
          </button>
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <div className="w-[228px] shrink-0 border-r border-white/[0.06] sm:w-[288px]">
          <ConsoleLeftPane
            tab={tab}
            onTabChange={setTab}
            onOpenFile={handleOpenFile}
            onContext={handleContext}
            onRefreshed={refreshAll}
            onSynced={handleSynced}
            onImport={() => setImportOpen(true)}
            refreshToken={refreshToken}
            onSelectFaction={openEntity}
            onPickDir={() => setTab('tree')}
          />
        </div>

        <div className="min-w-0 flex-1">
          <ConsoleDetail
            treeFileCount={counts?.files || 0}
            listTotal={total}
            wikiNotice={wikiNotice}
            onWikiLink={handleWikiLink}
            resolveWikiLink={resolveWikiLink}
            onCreateMissing={handleCreateMissing}
            onDismissWiki={() => setWikiNotice(null)}
            onImport={() => setImportOpen(true)}
            onCreateEntity={() => handleNewCharacter({ path: '' })}
            onOpenBacklink={openEntity}
            rawDoc={rawDoc}
          />
        </div>

        <div className="hidden w-[356px] shrink-0 border-l border-white/[0.06] xl:flex">
          <ConsoleRightPane
            onOpenGraph={onOpenGraph}
            onRefresh={refreshAll}
            entity={selected}
            resolveWikiLink={resolveWikiLink}
          />
        </div>
      </div>

      {menu && (
        <TreeContextMenu
          menu={menu}
          onClose={() => setMenu(null)}
          onNewDir={handleNewDir}
          onNewCharacter={handleNewCharacter}
        />
      )}

      {importOpen && (
        <ConsoleImportDialog
          onClose={() => setImportOpen(false)}
          onImported={handleImported}
          onOpenCodex={onOpenCodex}
          onOpenGraph={onOpenGraph}
        />
      )}

      {toolsOpen && (
        <div className="fixed inset-0 z-[80] flex justify-end bg-black/60 xl:hidden">
          <div className="flex h-full w-full max-w-[520px] flex-col border-l border-white/12 bg-tech-bg">
            <button
              type="button"
              onClick={() => setToolsOpen(false)}
              className="shrink-0 border-b border-white/[0.06] px-3 py-1.5 text-left font-mono text-[10px] text-white/40 hover:text-white/70"
            >
              关闭工具面板
            </button>
            <div className="min-h-0 flex-1">
              <ConsoleRightPane
                onOpenGraph={onOpenGraph}
                onRefresh={refreshAll}
                entity={selected}
                resolveWikiLink={resolveWikiLink}
              />
            </div>
          </div>
        </div>
      )}

      <HoloDialog
        key={dialog?.title || 'creator-dialog'}
        open={Boolean(dialog)}
        mode={dialog?.mode}
        title={dialog?.title}
        confirmLabel={dialog?.confirmLabel}
        onConfirm={dialog?.onConfirm}
        onClose={() => setDialog(null)}
      />

      {notice && (
        <div className="pointer-events-none absolute inset-x-0 bottom-5 z-[85] flex justify-center px-4">
          <p className="pointer-events-auto rounded-sm border border-cyan-300/25 bg-cyan-950/20 px-3 py-1.5 text-[10px] text-white/80 backdrop-blur-md">
            {notice}
          </p>
        </div>
      )}
    </section>
  )
}
