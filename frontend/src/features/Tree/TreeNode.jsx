import { useState } from 'react'
import { ChevronRight, FileText, Folder, FolderPlus, Trash2 } from 'lucide-react'

const ROW = 'group flex items-center gap-1 rounded-sm px-1 py-[3px] text-[10px]'

/** 单个世界树节点：目录可折叠 / 拖放，文件可拖拽并打开详情。 */
export default function TreeNode({
  node,
  depth = 0,
  expanded,
  onToggle,
  onOpenFile,
  onMove,
  onCreate,
  onDelete,
  onContext,
}) {
  const [over, setOver] = useState(false)
  const isDir = node.type === 'dir'
  const isOpen = expanded.includes(node.path)
  const missing = node.source_missing === true
  const indent = { paddingLeft: `${depth * 12 + 4}px` }

  if (isDir) {
    return (
      <div>
        <div
          style={indent}
          onDoubleClick={() => onToggle(node.path)}
          onDragOver={(event) => {
            event.preventDefault()
            setOver(true)
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(event) => {
            event.preventDefault()
            setOver(false)
            onMove(event.dataTransfer.getData('text/plain'), node.path)
          }}
          onContextMenu={(event) => {
            event.preventDefault()
            event.stopPropagation()
            onContext?.(node, event)
          }}
          className={`${ROW} cursor-pointer ${
            over ? 'bg-cyan-400/15 text-cyan-100' : 'text-white/60 hover:bg-white/[0.04]'
          }`}
        >
          <ChevronRight
            size={10}
            strokeWidth={2}
            onClick={(event) => {
              event.stopPropagation()
              onToggle(node.path)
            }}
            className={`shrink-0 text-white/30 transition-transform ${isOpen ? 'rotate-90' : ''}`}
          />
          <Folder size={11} strokeWidth={1.7} className="shrink-0 text-cyan-200/45" />
          <span className="min-w-0 flex-1 truncate">{node.name || '未命名目录'}</span>
          <button
            type="button"
            aria-label="新建分类"
            onClick={(event) => {
              event.stopPropagation()
              onCreate(node)
            }}
            className="text-white/20 opacity-0 hover:text-white/60 group-hover:opacity-100"
          >
            <FolderPlus size={10} strokeWidth={1.7} />
          </button>
          <button
            type="button"
            aria-label="删除目录"
            onClick={(event) => {
              event.stopPropagation()
              onDelete(node)
            }}
            className="text-white/20 opacity-0 hover:text-red-300/70 group-hover:opacity-100"
          >
            <Trash2 size={10} strokeWidth={1.7} />
          </button>
        </div>

        {isOpen &&
          (node.children || []).map((child) => (
            <TreeNode
              key={child.path}
              node={child}
              depth={depth + 1}
              expanded={expanded}
              onToggle={onToggle}
              onOpenFile={onOpenFile}
              onMove={onMove}
              onCreate={onCreate}
              onDelete={onDelete}
              onContext={onContext}
            />
          ))}
      </div>
    )
  }

  return (
    <div
      draggable
      onDragStart={(event) => event.dataTransfer.setData('text/plain', node.path)}
      onClick={() => onOpenFile(node)}
      onContextMenu={(event) => {
        event.preventDefault()
        event.stopPropagation()
        onContext?.(node, event)
      }}
      style={{ ...indent, paddingLeft: `${depth * 12 + 16}px` }}
      className={`${ROW} cursor-pointer ${
        missing ? 'text-white/25' : 'text-white/65 hover:bg-white/[0.04]'
      }`}
    >
      <FileText size={11} strokeWidth={1.7} className="shrink-0 text-white/35" />
      <span className="min-w-0 flex-1 truncate">
        {node.display_name || node.name}
      </span>
      {missing && (
        <span className="shrink-0 rounded-sm border border-amber-300/30 px-1 font-mono text-[7px] text-amber-200/60">
          源文件缺失
        </span>
      )}
      <button
        type="button"
        aria-label="删除文件"
        onClick={(event) => {
          event.stopPropagation()
          onDelete(node)
        }}
        className="text-white/20 opacity-0 hover:text-red-300/70 group-hover:opacity-100"
      >
        <Trash2 size={10} strokeWidth={1.7} />
      </button>
    </div>
  )
}
