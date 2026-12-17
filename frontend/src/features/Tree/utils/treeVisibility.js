/**
 * 世界树视角过滤。
 *
 * Player 视角只保留「实体（带 entity_id）」与「剧情类文档」，
 * 隐藏 `_Old_Draft` / `[旧数据_原稿]` 这类原始旧数据；
 * Admin 视角原样返回，不做任何删减。
 *
 * 过滤在渲染前用纯函数完成，role 变化时由 useMemo 立即重算，不需要刷新页面。
 */

const RAW_MARKERS = ['_old_draft', '[旧数据', '旧数据_原稿', '原稿']
const STORY_RE = /(剧情|故事|主线|事件|正文|大纲|章节|story|plot|chapter|event)/i

function nodeText(node) {
  return [node?.name, node?.display_name, node?.path].filter(Boolean).join(' ')
}

export function isRawSourceNode(node) {
  if (!node) return false
  const text = nodeText(node).toLowerCase()
  return RAW_MARKERS.some((marker) => text.includes(marker.toLowerCase()))
}

export function isPlayerVisibleNode(node) {
  if (!node) return false
  if (isRawSourceNode(node)) return false
  if (node.entity_id) return true
  return STORY_RE.test(nodeText(node))
}

function filterNode(node) {
  if (!node) return null
  if (node.type === 'file') return isPlayerVisibleNode(node) ? node : null

  const children = (node.children || []).map((child) => filterNode(child)).filter(Boolean)
  // 目录本身不是旧数据时，只要还有可见子项就保留；全空目录对玩家隐藏。
  if ((node.children || []).length > 0 && children.length === 0) {
    return isRawSourceNode(node) ? null : { ...node, children: [] }
  }
  return { ...node, children }
}

export function filterTreeForRole(root, role) {
  if (!root) return root
  if (role === 'admin') return root
  if (root.type === 'file') return isPlayerVisibleNode(root) ? root : null
  return {
    ...root,
    children: (root.children || []).map((child) => filterNode(child)).filter(Boolean),
  }
}

export function countTree(node) {
  const counts = { dirs: 0, files: 0 }
  const walk = (current) => {
    if (!current) return
    if (current.type === 'file') {
      counts.files += 1
      return
    }
    ;(current.children || []).forEach((child) => {
      if (child.type === 'file') counts.files += 1
      else {
        counts.dirs += 1
        walk(child)
      }
    })
  }
  walk(node)
  return counts
}
