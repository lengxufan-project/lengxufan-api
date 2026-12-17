import { useEffect, useState } from 'react'
import { Loader2, Users } from 'lucide-react'
import { fetchEntities } from '@/api/codexApi'
import { useTreeStore } from '@/features/Tree/stores/useTreeStore'
import { filterTreeForRole } from '@/features/Tree/utils/treeVisibility'
import { useUserStore } from '@/store/useUserStore'

/**
 * 「阵营 / 分类」视角：阵营来自既有 GET /api/v2/entities?type=faction，
 * 分类来自既有 GET /api/world/tree 的根目录，不新造数据结构。
 */
export default function FactionIndex({ refreshToken, onSelectFaction, onPickDir }) {
  const root = useTreeStore((state) => state.root)
  const role = useUserStore((state) => state.role)
  const [state, setState] = useState({ status: 'loading', items: [], error: null })

  useEffect(() => {
    let cancelled = false
    Promise.resolve().then(async () => {
      if (cancelled) return
      setState((previous) => ({ ...previous, status: 'loading', error: null }))
      const result = await fetchEntities({ type: 'faction', limit: 50 })
      if (cancelled) return
      if (!result.ok) {
        setState({ status: 'error', items: [], error: result.error || `HTTP ${result.status}` })
        return
      }
      const payload = result.data || {}
      setState({ status: 'ready', items: Array.isArray(payload.items) ? payload.items : [], error: null })
    })
    return () => {
      cancelled = true
    }
  }, [refreshToken])

  // 与世界树保持同一套 role 过滤，切换角色时随渲染立即生效。
  const visibleRoot = filterTreeForRole(root, role)
  const categories = (visibleRoot?.children || []).filter((node) => node.type === 'dir')

  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-3 py-2">
      <p className="font-mono text-[8px] tracking-[0.16em] text-white/25">阵营</p>
      {state.status === 'loading' && (
        <div className="flex items-center gap-1.5 py-2 text-white/35">
          <Loader2 size={10} strokeWidth={1.8} className="animate-spin" />
          <span className="font-mono text-[9px]">读取势力列表…</span>
        </div>
      )}
      {state.status === 'error' && (
        <p className="py-1 text-[10px] text-red-300/75">读取失败：{state.error}</p>
      )}
      {state.status === 'ready' && state.items.length === 0 && (
        <p className="py-1 text-[10px] leading-relaxed text-white/30">
          尚无势力实体。可做数据接入，或在右栏矩阵生成「势力」。
        </p>
      )}
      {state.items.map((item) => (
        <button
          key={item.entity_id}
          type="button"
          onClick={() => onSelectFaction(item)}
          className="flex w-full items-center gap-1.5 rounded-sm px-1 py-[3px] text-left text-[10px] text-white/60 hover:bg-white/[0.04]"
        >
          <Users size={10} strokeWidth={1.7} className="shrink-0 text-cyan-200/40" />
          <span className="min-w-0 flex-1 truncate">{item.name}</span>
        </button>
      ))}

      <p className="mt-3 border-t border-white/[0.06] pt-2 font-mono text-[8px] tracking-[0.16em] text-white/25">
        分类（世界树根目录）
      </p>
      {categories.length === 0 && (
        <p className="py-1 text-[10px] leading-relaxed text-white/30">
          根目录下还没有分类。在左栏世界树右键「新建分类」。
        </p>
      )}
      {categories.map((node) => (
        <button
          key={node.path}
          type="button"
          onClick={() => onPickDir(node.path)}
          className="flex w-full items-center gap-1.5 rounded-sm px-1 py-[3px] text-left text-[10px] text-white/55 hover:bg-white/[0.04]"
        >
          <span className="shrink-0 text-white/25">▸</span>
          <span className="min-w-0 flex-1 truncate">{node.name}</span>
          <span className="shrink-0 font-mono text-[8px] text-white/20">
            {(node.children || []).length}
          </span>
        </button>
      ))}
      <p className="mt-3 font-mono text-[8px] leading-relaxed text-white/20">
        分类点击后切到「世界树」视角，需手动展开目录。
      </p>
    </div>
  )
}
