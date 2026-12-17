import type { EntityRecord, Relation } from '../domain/types';

/** Resolves edge targets by name: mounted entity first, then coalition aggregate, else unknown. */
export function resolveRelationTargets(relations: Relation[], entities: EntityRecord[]): Relation[] {
  const entityByKey = new Map(entities.map((entity) => [entity.entityKey, entity]));
  const entityKeyByName = new Map<string, string>();
  const coalitionNames = new Set<string>();
  for (const entity of entities) {
    if (!entityKeyByName.has(entity.name)) entityKeyByName.set(entity.name, entity.entityKey);
    if (entity.coalition) coalitionNames.add(entity.coalition);
  }
  return relations.map((relation) => {
    const targetEntityKey = entityKeyByName.get(relation.targetName) ?? null;
    const targetType: Relation['targetType'] = targetEntityKey
      ? 'entity'
      : coalitionNames.has(relation.targetName)
        ? 'coalition'
        : 'unknown';
    return {
      ...relation,
      reason: relation.reason ?? null,
      sourceType: relation.sourceType ?? entityByKey.get(relation.sourceEntityKey)?.kind ?? 'character',
      targetType,
      targetEntityKey,
    };
  });
}
