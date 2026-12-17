import type { EntityRecord, Relation } from '../../domain/types';
import type { LayoutResult } from './graphLayout';
import type { GraphNode } from './graphTypes';

/** Builds node payloads from the deterministic layout; counts are edge-degree summaries only. */
export function buildNodes(
  entities: EntityRecord[],
  relations: Relation[],
  layout: LayoutResult,
): GraphNode[] {
  const entityByKey = new Map(entities.map((entity) => [entity.entityKey, entity]));
  const outCount = new Map<string, number>();
  const inCount = new Map<string, number>();
  const ghostNames: string[] = [];
  const ghostIn = new Map<string, number>();
  const coalitionIn = new Map<string, number>();

  for (const relation of relations) {
    if (!entityByKey.has(relation.sourceEntityKey)) continue;
    outCount.set(relation.sourceEntityKey, (outCount.get(relation.sourceEntityKey) ?? 0) + 1);
    if (relation.targetEntityKey) {
      inCount.set(relation.targetEntityKey, (inCount.get(relation.targetEntityKey) ?? 0) + 1);
    } else if (relation.targetType === 'coalition') {
      coalitionIn.set(relation.targetName, (coalitionIn.get(relation.targetName) ?? 0) + 1);
    } else {
      ghostIn.set(relation.targetName, (ghostIn.get(relation.targetName) ?? 0) + 1);
      if (!ghostNames.includes(relation.targetName)) ghostNames.push(relation.targetName);
    }
  }

  const nodes: GraphNode[] = [];
  for (const placed of layout.nodes) {
    if (placed.kind === 'coalition') {
      const coalition = placed.id.slice('coalition:'.length);
      nodes.push({
        id: placed.id,
        type: 'default',
        position: { x: placed.x, y: placed.y },
        className: 'wb-gnode wb-gnode-coalition',
        style: { width: 150 },
        data: {
          label: `${coalition} · 阵营`,
          kind: 'coalition',
          entityKey: null,
          attributeCount: 0,
          inCount: coalitionIn.get(coalition) ?? 0,
          outCount: 0,
          path: null,
          race: null,
          moralSpectrum: null,
          faction: null,
          role: null,
          coalition,
          memberCount: 0,
          expanded: false,
        },
      });
      continue;
    }
    const entity = entityByKey.get(placed.id.slice('entity:'.length));
    if (!entity) continue;
    const memberCount = layout.membersByFaction[entity.entityKey]?.length ?? 0;
    nodes.push({
      id: placed.id,
      type: 'default',
      position: { x: placed.x, y: placed.y },
      className: `wb-gnode wb-gnode-${entity.kind}`,
      style: { width: 150 },
      data: {
        label: entity.kind === 'faction' && memberCount > 0 ? `${entity.name} · ${memberCount} 人` : entity.name,
        kind: entity.kind,
        entityKey: entity.entityKey,
        attributeCount: Object.keys(entity.attributes).length,
        inCount: inCount.get(entity.entityKey) ?? 0,
        outCount: outCount.get(entity.entityKey) ?? 0,
        path: entity.path,
        race: entity.race,
        moralSpectrum: entity.moralSpectrum,
        faction: entity.factionMembership?.faction ?? null,
        role: entity.factionMembership?.role ?? null,
        coalition: entity.coalition,
        memberCount,
        expanded: false,
      },
    });
  }

  ghostNames.sort((a, b) => a.localeCompare(b, 'zh-Hans-CN'));
  ghostNames.forEach((name, index) => {
    nodes.push({
      id: `ghost:${name}`,
      type: 'default',
      position: { x: Math.round((index - (ghostNames.length - 1) / 2) * 200), y: layout.ghostY },
      className: 'wb-gnode wb-gnode-ghost',
      style: { width: 150 },
      data: {
        label: `${name}（未挂载）`,
        kind: 'ghost',
        entityKey: null,
        attributeCount: 0,
        inCount: ghostIn.get(name) ?? 0,
        outCount: 0,
        path: null,
        race: null,
        moralSpectrum: null,
        faction: null,
        role: null,
        coalition: null,
        memberCount: 0,
        expanded: false,
      },
    });
  });

  return nodes;
}
