import { create } from 'zustand'
import {
  createWorldDir,
  deleteWorldNode,
  fetchWorldTree,
  moveWorldNode,
} from '@/api/worldTreeApi'

const EXPANDED_KEY = 'world-tree::expanded'
const EMPTY_NODE = { name: '世界目录', path: '', type: 'dir', children: [] }

function joinPath(parent, name) {
  if (!parent) return name
  const separator = parent.endsWith('/') || parent.endsWith('\\') ? '' : '/'
  return `${parent}${separator}${name}`
}

function readExpanded() {
  try {
    const raw = window.localStorage.getItem(EXPANDED_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function writeExpanded(paths) {
  try {
    window.localStorage.setItem(EXPANDED_KEY, JSON.stringify(paths))
  } catch {
    // localStorage 不可写时仅丢失展开态，不影响树本身
  }
}

/**
 * 世界树的磁盘投影：结构每次展开 / 刷新都重新拉取，前端不缓存第二份。
 * localStorage 只保存展开的 path 列表，不保存节点内容。
 */
export const useTreeStore = create((set, get) => ({
  root: null,
  counts: null,
  scannedAt: null,
  status: 'loading',
  error: null,
  expanded: readExpanded(),

  load: async () => {
    const result = await fetchWorldTree()
    if (!result.ok) {
      set({ status: 'error', error: result.error || `HTTP ${result.status}` })
      return result
    }
    const payload = result.data || {}
    set({
      root: payload.root || EMPTY_NODE,
      counts: payload.counts || null,
      scannedAt: payload.scanned_at || null,
      status: 'ready',
      error: null,
    })
    return result
  },

  /** 展开 / 折叠后重新拉树，避免本地结构失真。 */
  toggle: async (path) => {
    const expanded = get().expanded
    const next = expanded.includes(path)
      ? expanded.filter((item) => item !== path)
      : [...expanded, path]
    writeExpanded(next)
    set({ expanded: next })
    return get().load()
  },

  isExpanded: (path) => get().expanded.includes(path),

  /** 目录操作全部走接口，成功后重新拉树（不做本地乐观结构修改）。 */
  createDir: async (parentPath, name) => {
    const result = await createWorldDir(joinPath(parentPath, name))
    if (result.ok) await get().load()
    return result
  },

  moveNode: async (source, targetDir) => {
    const result = await moveWorldNode(source, targetDir)
    if (result.ok) await get().load()
    return result
  },

  removeNode: async (node) => {
    const result = await deleteWorldNode(node.path, node.type === 'dir')
    if (result.ok) await get().load()
    return result
  },
}))
