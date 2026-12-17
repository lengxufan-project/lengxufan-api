import { Link2, X } from 'lucide-react'

function otherId(edge, nodeId) {
  return edge.source === nodeId ? edge.target : edge.source
}

function RelationLine({ label, value, tone = 'text-white/55' }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-white/[0.05] py-1 last:border-0">
      <span className="shrink-0 font-mono text-[9px] tracking-[0.14em] text-white/25">
        {label}
      </span>
      <span className={`text-right text-[10px] leading-relaxed ${tone}`}>{value}</span>
    </div>
  )
}

/**
 * 右侧详情：势力节点列出成员与相关冲突；冲突边展示 reason（空 → 无原因记录）。
 */
export default function NodeDetail({
  selection,
  nodes,
  edges,
  onClose,
  onEstablishLink,
}) {
  if (!selection) return null

  const nodeMap = new Map(nodes.map((node) => [node.id, node]))
  const labelOf = (id) => nodeMap.get(id)?.data?.label ?? String(id)

  if (selection.kind === 'edge') {
    const edge = selection.edge
    const type = edge.data?.relationType ?? 'related'
    const reason = edge.data?.reason
    return (
      <aside className="absolute bottom-3 right-3 z-20 w-[248px] rounded-sm border border-white/10 bg-[#030b16]/85 p-3 backdrop-blur-md">
        <Header title="关系详情" onClose={onClose} />
        <div className="mt-2 space-y-0.5">
          <RelationLine label="类型" value={type} />
          <RelationLine label="起点" value={labelOf(edge.source)} />
          <RelationLine label="终点" value={labelOf(edge.target)} />
          <RelationLine
            label="原因"
            value={reason || '无原因记录'}
            tone={reason ? 'text-rose-200/80' : 'text-white/35'}
          />
          <RelationLine
            label="来源"
            value={edge.data?.origin === 'matrix' ? '理念矩阵生成（虚线端点）' : '手写 / 数据接入'}
          />
        </div>
        {type !== 'conflict' && (
          <p className="mt-2 text-[9px] leading-relaxed text-white/25">
            仅冲突边会附带原因；其他关系类型后端暂未提供描述字段。
          </p>
        )}
      </aside>
    )
  }

  const node = selection.node
  const data = node.data ?? {}
  const related = edges.filter((edge) => edge.source === node.id || edge.target === node.id)
  const nameOf = (edge) => labelOf(otherId(edge, node.id))
  const members = related.filter((edge) => edge.data?.relationType === 'member_of')
  const conflicts = related.filter((edge) => edge.data?.relationType === 'conflict')
  const isFaction = data.kind === 'faction'
  // 真实字段来自 buildGraph 的 entityType（后端 entity_type）；ghost 是占位节点不建链。
  const isCharacter = data.entityType === 'character' && !data.ghost

  return (
    <aside className="absolute bottom-3 right-3 z-20 w-[248px] rounded-sm border border-white/10 bg-[#030b16]/85 p-3 backdrop-blur-md">
      <Header title="节点详情" onClose={onClose} />
      <p className="mt-2 text-[12px] text-white/85">{data.label}</p>
      <div className="mt-1.5 space-y-0.5">
        <RelationLine label="类型" value={data.kind === 'faction' ? '势力' : data.ghost ? '未解析' : '角色'} />
        <RelationLine label="实体ID" value={data.entityId} tone="font-mono text-cyan-200/60" />
      </div>

      {isFaction ? (
        <>
          <Section title={`成员（${members.length}）`} items={members.map(nameOf)} empty="暂无成员关系" />
          <Section
            title={`相关冲突（${conflicts.length}）`}
            items={conflicts.map((edge) => `${nameOf(edge)}${edge.data?.reason ? ` · ${edge.data.reason}` : ' · 无原因记录'}`)}
            empty="暂无冲突记录"
          />
        </>
      ) : (
        <Section
          title={`关联关系（${related.length}）`}
          items={related.map((edge) => `${edge.data?.relationType ?? 'related'} → ${nameOf(edge)}`)}
          empty="未解析到关系"
        />
      )}

      {isCharacter && (
        <button
          type="button"
          onClick={() =>
            onEstablishLink?.({
              id: data.entityId,
              name: data.label,
              entityId: data.entityId,
              entityType: data.entityType,
              source: 'graph',
            })
          }
          className="mt-3 flex w-full items-center justify-center gap-2 rounded-sm border border-rose-300/50 bg-rose-500/10 py-2 font-mono text-[10px] tracking-[0.2em] text-rose-50 transition-colors hover:border-rose-200/80 hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-rose-300/70"
        >
          <Link2 size={12} strokeWidth={1.8} />
          建立深层链接
        </button>
      )}
    </aside>
  )
}

function Header({ title, onClose }) {
  return (
    <div className="flex items-center justify-between">
      <span className="font-mono text-[9px] tracking-[0.2em] text-cyan-200/45">{title}</span>
      <button type="button" onClick={onClose} aria-label="关闭详情" className="text-white/35 hover:text-white/70">
        <X size={12} strokeWidth={1.8} />
      </button>
    </div>
  )
}

function Section({ title, items, empty }) {
  return (
    <div className="mt-2.5">
      <p className="font-mono text-[9px] tracking-[0.14em] text-white/25">{title}</p>
      {items.length > 0 ? (
        <ul className="mt-1 space-y-0.5">
          {items.map((item, index) => (
            <li key={`${item}-${index}`} className="text-[10px] text-white/55">
              · {item}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 text-[10px] text-white/30">{empty}</p>
      )}
    </div>
  )
}
