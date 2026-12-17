import type { Edge, Node } from '@xyflow/react';
import type { EntityKind } from '../../domain/types';

export type GraphNodeKind = EntityKind | 'coalition' | 'ghost';

/** Flat payload kept on each node so the inspector needs no extra storage reads. */
export interface GraphNodeData extends Record<string, unknown> {
  label: string;
  kind: GraphNodeKind;
  entityKey: string | null;
  attributeCount: number;
  inCount: number;
  outCount: number;
  path: string | null;
  race: string | null;
  moralSpectrum: number | null;
  faction: string | null;
  role: string | null;
  coalition: string | null;
  memberCount: number;
  expanded: boolean;
}

export interface GraphEdgeData extends Record<string, unknown> {
  relationType: string;
  sourceName: string;
  targetName: string;
  mounted: boolean;
  reason: string | null;
  targetType: 'entity' | 'coalition' | 'unknown';
}

export type GraphNode = Node<GraphNodeData>;
export type GraphEdge = Edge<GraphEdgeData>;

export type Selection = { kind: 'node' | 'edge'; id: string };

export const KIND_LABEL: Record<GraphNodeKind, string> = {
  faction: '势力',
  character: '角色',
  coalition: '阵营',
  ghost: '未挂载目标',
};

export const RELATION_LABEL: Record<string, string> = {
  member_of: '成员',
  conflict: '冲突',
  belongs_to: '隶属阵营',
};
