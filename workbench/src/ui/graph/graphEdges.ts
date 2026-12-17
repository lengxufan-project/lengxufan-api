import { MarkerType } from '@xyflow/react';
import type { EntityRecord, Relation } from '../../domain/types';
import type { GraphEdge, GraphEdgeData } from './graphTypes';

const CONFLICT = { stroke: '#e5484d', width: 2 };
const COALITION = { stroke: '#a78bfa', width: 1.6 };
const MEMBER = { stroke: '#8b9bb5', width: 1.2 };
const MOUNTED = { stroke: '#5b8def', width: 1.5 };
const GHOST = { stroke: '#7d8aa0', width: 1.5 };
const LABEL_FILL = '#0f1420';

/** Conflict, membership and coalition edges must never share the plain relation style. */
function edgeStyle(relation: Relation, mounted: boolean) {
  if (relation.type === 'conflict') return { ...CONFLICT, color: CONFLICT.stroke, dash: undefined };
  if (relation.type === 'belongs_to') return { ...COALITION, color: COALITION.stroke, dash: undefined };
  if (relation.type === 'member_of') return { ...MEMBER, color: MEMBER.stroke, dash: '2 3' };
  if (mounted) return { ...MOUNTED, color: MOUNTED.stroke, dash: undefined };
  return { ...GHOST, color: GHOST.stroke, dash: '6 4' };
}

function edgeLabel(relation: Relation, mounted: boolean): string {
  if (relation.type === 'conflict') return `冲突 · ${relation.reason ?? '未注明原因'}`;
  if (relation.type === 'belongs_to') return '隶属阵营';
  if (relation.type === 'member_of') return '成员';
  return mounted ? relation.type : `${relation.type} · 未挂载`;
}

export function buildEdges(
  entities: EntityRecord[],
  relations: Relation[],
  nodeIds: Set<string>,
): GraphEdge[] {
  const entityByKey = new Map(entities.map((entity) => [entity.entityKey, entity]));
  const edges: GraphEdge[] = [];
  for (const relation of relations) {
    const source = entityByKey.get(relation.sourceEntityKey);
    if (!source) continue;
    const sourceId = `entity:${source.entityKey}`;
    let targetId: string;
    if (relation.targetEntityKey) targetId = `entity:${relation.targetEntityKey}`;
    else if (relation.targetType === 'coalition') targetId = `coalition:${relation.targetName}`;
    else targetId = `ghost:${relation.targetName}`;
    if (!nodeIds.has(sourceId) || !nodeIds.has(targetId)) continue;

    const mounted = Boolean(relation.targetEntityKey);
    const style = edgeStyle(relation, mounted);
    const data: GraphEdgeData = {
      relationType: relation.type,
      sourceName: source.name,
      targetName: relation.targetName,
      mounted,
      reason: relation.reason,
      targetType: relation.targetType,
    };
    edges.push({
      id: relation.id,
      source: sourceId,
      target: targetId,
      type: 'default',
      label: edgeLabel(relation, mounted),
      markerEnd: { type: MarkerType.ArrowClosed, color: style.color, width: 14, height: 14 },
      style: { stroke: style.color, strokeWidth: style.width, strokeDasharray: style.dash },
      labelStyle: {
        fill: relation.type === 'conflict' ? '#ffb4b4' : mounted ? '#b6c8e6' : '#9aa4b8',
        fontSize: 11,
      },
      labelBgStyle: { fill: LABEL_FILL, fillOpacity: 0.85 },
      data,
    });
  }
  return edges;
}
