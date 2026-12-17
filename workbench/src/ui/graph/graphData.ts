import type { EntityRecord, Relation } from '../../domain/types';
import { layoutEntities } from './graphLayout';
import { buildNodes } from './graphNodes';
import { buildEdges } from './graphEdges';
import type { GraphEdge, GraphNode } from './graphTypes';

/** Composes deterministic layout, node payloads and styled edges. Pure; smoke-tested. */
export function buildGraph(
  entities: EntityRecord[],
  relations: Relation[],
): { nodes: GraphNode[]; edges: GraphEdge[]; membersByFaction: Record<string, string[]> } {
  const layout = layoutEntities(entities, relations);
  const nodes = buildNodes(entities, relations, layout);
  const nodeIds = new Set(nodes.map((node) => node.id));
  const edges = buildEdges(entities, relations, nodeIds);
  return { nodes, edges, membersByFaction: layout.membersByFaction };
}
