import { FolderPlus, Pencil, UserPlus } from 'lucide-react'

/**
 * 世界树右键菜单：新建分类 / 新建角色 MD / 重命名。
 * 重命名依赖后端 rename，当前注册表只有 /api/world/move（只能移动目录），
 * 因此这里明确禁用并说明阻塞，不做本地改名。
 */
export default function TreeContextMenu({ menu, onClose, onNewDir, onNewCharacter }) {
  if (!menu) return null
  const { node, x, y } = menu
  const target = node.type === 'dir' ? node.path || '世界目录' : node.path

  const items = [
    {
      key: 'dir',
      label: node.type === 'dir' ? '新建分类（此处）' : '新建分类（同级目录）',
      icon: FolderPlus,
      disabled: false,
      onClick: () => {
        onNewDir(node)
        onClose()
      },
    },
    {
      key: 'character',
      label: '新建角色 MD（此处）',
      icon: UserPlus,
      disabled: false,
      onClick: () => {
        onNewCharacter(node)
        onClose()
      },
    },
    {
      key: 'rename',
      label: '重命名',
      icon: Pencil,
      disabled: true,
      title: '后端暂无 rename 端点：move 只支持移动到已存在目录，不能同目录改名',
    },
  ]

  return (
    <>
      <div className="fixed inset-0 z-[70]" onClick={onClose} aria-hidden />
      <div
        role="menu"
        className="fixed z-[71] w-[196px] rounded-sm border border-white/12 bg-[#050d18] p-1 shadow-[0_10px_30px_rgba(0,0,0,0.5)]"
        style={{ left: Math.min(x, window.innerWidth - 208), top: Math.min(y, window.innerHeight - 150) }}
      >
        <p className="truncate px-2 py-1 font-mono text-[8px] text-white/25" title={target}>
          {node.display_name || node.name}
        </p>
        {items.map(({ key, label, icon: Icon, disabled, title, onClick }) => (
          <button
            key={key}
            type="button"
            role="menuitem"
            disabled={disabled}
            title={title}
            onClick={onClick}
            className={`flex w-full items-center gap-1.5 rounded-sm px-2 py-[5px] text-left text-[10px] ${
              disabled
                ? 'cursor-not-allowed text-white/25'
                : 'text-white/65 hover:bg-white/[0.06] hover:text-white'
            }`}
          >
            <Icon size={10} strokeWidth={1.8} />
            {label}
            {disabled && <span className="ml-auto font-mono text-[7px] text-amber-200/45">无端点</span>}
          </button>
        ))}
      </div>
    </>
  )
}
