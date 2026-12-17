/**
 * 确定性分层布局：势力在上、角色居中、未解析目标（ghost）在最下。
 * 不引入任何布局引擎；同一份数据每次产出完全相同的坐标。
 */

const COLUMN_GAP = 210
const LAYER_Y = { faction: 0, character: 260, ghost: 520 }
const EDGE_COLORS = { member_of: '#7f9cb8', conflict: '#ef4444', default: '#64748b' }

const idOf = (item) =>
  item?.entity_id ?? item?.entityId ?? item?.id ?? item?.name ?? null

function relationFields(item) {
  const source =
    item?.source_id ?? item?.sourceId ?? item?.source ?? item?.from_id ?? item?.from
  const target =
    item?.target_id ?? item?.targetId ?? item?.target ?? item?.to_id ?? item?.to
  const type =
    item?.relation_type ?? item?.relationType ?? item?.type ?? item?.kind ?? 'related'
  return {
    source,
    target,
    type,
    reason: item?.reason ?? item?.note ?? '',
    sourceType: item?.source_type ?? item?.sourceType ?? null,
    targetType: item?.target_type ?? item?.targetType ?? null,
    origin: item?.origin ?? item?.source_origin ?? null,
  }
}

function maskLabel(entity, meta, role) {
  if (role === 'admin') return entity.name || '未命名'
  if (meta.ghost) return `未解析实体 ${meta.index}`
  if (meta.kind === 'faction') return `未知势力 ${meta.index}`
  return `未知角色 ${meta.index}`
}

/**
 * @returns {{nodes: Array, edges: Array, entityMap: Map, hasRelations: boolean}}
 */
export function buildGraph(entities = [], relations = [], role = 'user') {
  const entityMap = new Map()
  const counters = { faction: 0, character: 0, ghost: 0 }
  const ordered = [...entities]
    .filter((entity) => idOf(entity))
    .sort((a, b) =>
      String(a.name ?? '').localeCompare(String(b.name ?? '')) ||
      String(idOf(a)).localeCompare(String(idOf(b))),
    )

  ordered.forEach((entity) => entityMap.set(idOf(entity), entity))

  // 补全关系里出现但实体列表中没有的目标 → ghost 节点
  relations.forEach((item) => {
    const { source, target, sourceType, targetType, type } = relationFields(item)
    const register = (id, declaredType) => {
      if (!id || entityMap.has(id)) return
      entityMap.set(id, {
        entity_id: id,
        entity_type:
          declaredType || (type === 'member_of' ? 'faction' : 'unknown'),
        name: String(id),
        __ghost: true,
      })
    }
    register(source, sourceType)
    register(target, targetType)
  })

  const groups = { faction: [], character: [], ghost: [] }
  entityMap.forEach((entity) => {
    if (entity.__ghost) groups.ghost.push(entity)
    else if (entity.entity_type === 'faction') groups.faction.push(entity)
    else groups.character.push(entity)
  })

  const nodes = []
  Object.entries(groups).forEach(([kind, list]) => {
    list.forEach((entity, index) => {
      const meta = { kind, ghost: kind === 'ghost', index: counters[kind] + 1 }
      counters[kind] += 1
      nodes.push({
        id: idOf(entity),
        position: {
          x: (index - (list.length - 1) / 2) * COLUMN_GAP,
          y: LAYER_Y[kind],
        },
        type: 'codex',
        data: {
          label: maskLabel(entity, meta, role),
          kind,
          ghost: meta.ghost,
          entityId: idOf(entity),
          entityType: entity.entity_type || 'unknown',
          locked: Boolean(entity.public_attributes?.locked ?? entity.public_attributes?.hidden),
        },
      })
    })
  })

  const edges = []
  relations.forEach((item, index) => {
    const { source, target, type, reason, origin } = relationFields(item)
    if (!source || !target || !entityMap.has(source) || !entityMap.has(target)) return
    if (idOf(item) && edgeExists(edges, idOf(item))) return
    const ghostEdge =
      Boolean(entityMap.get(source)?.__ghost) || Boolean(entityMap.get(target)?.__ghost)
    const color = EDGE_COLORS[type] ?? EDGE_COLORS.default
    edges.push({
      id: String(idOf(item) ?? `edge-${index}`),
      source,
      target,
      type: 'smoothstep',
      label: type === 'conflict' && reason ? reason : undefined,
      animated: false,
      className: origin === 'matrix' ? 'matrix-origin' : undefined,
      style: {
        stroke: color,
        strokeWidth: type === 'conflict' ? 1.8 : 1,
        strokeDasharray: ghostEdge ? '4 4' : undefined,
      },
      labelStyle: { fill: '#fecaca', fontSize: 10 },
      labelBgStyle: { fill: 'rgba(2,6,23,0.72)' },
      data: { relationType: type, reason, ghost: ghostEdge, origin },
    })
  })

  return { nodes, edges, entityMap, hasRelations: edges.length > 0 }
}

function edgeExists(edges, id) {
  return edges.some((edge) => edge.id === String(id))
}

export { EDGE_COLORS, LAYER_Y }
