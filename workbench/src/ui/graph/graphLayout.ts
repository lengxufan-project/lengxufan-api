import type { EntityRecord, Relation } from '../../domain/types';

export type LayoutKind = 'character' | 'faction' | 'coalition';

export interface PlacedNode {
  id: string;
  kind: LayoutKind;
  x: number;
  y: number;
}

export interface LayoutResult {
  nodes: PlacedNode[];
  /** faction entityKey -> member character entityKeys */
  membersByFaction: Record<string, string[]>;
  coalitionNames: string[];
  ghostY: number;
}

const LEFT_MAX = -40;
const RIGHT_MIN = 40;
const COLUMN_X: Record<'left' | 'center' | 'right', number> = { left: -420, center: 0, right: 420 };
const FACTION_ROW = 0;
const COALITION_ROW = -220;
const CHARACTER_TOP = 250;

function sideOf(moral: number | null): 'left' | 'center' | 'right' {
  if (moral === null) return 'center';
  if (moral <= LEFT_MAX) return 'left';
  if (moral >= RIGHT_MIN) return 'right';
  return 'center';
}

function byName(a: EntityRecord, b: EntityRecord): number {
  return a.name.localeCompare(b.name, 'zh-Hans-CN');
}

function groupKey(entity: EntityRecord): string {
  return entity.factionMembership?.faction ?? entity.race ?? '独立';
}

/** Deterministic layered layout: coalition → faction (by coalition) → character columns → ghost row. */
export function layoutEntities(entities: EntityRecord[], relations: Relation[]): LayoutResult {
  const entityByKey = new Map(entities.map((entity) => [entity.entityKey, entity]));
  const entityByName = new Map<string, EntityRecord>();
  for (const entity of entities) if (!entityByName.has(entity.name)) entityByName.set(entity.name, entity);

  const membersByFaction: Record<string, string[]> = {};
  for (const relation of relations) {
    if (relation.type !== 'member_of') continue;
    const source = entityByKey.get(relation.sourceEntityKey);
    const target = relation.targetEntityKey
      ? entityByKey.get(relation.targetEntityKey)
      : entityByName.get(relation.targetName);
    if (!source || !target || source.kind !== 'character' || target.kind !== 'faction') continue;
    const list = membersByFaction[target.entityKey] ?? (membersByFaction[target.entityKey] = []);
    if (!list.includes(source.entityKey)) list.push(source.entityKey);
  }
  for (const list of Object.values(membersByFaction)) list.sort();

  const factions = entities.filter((entity) => entity.kind === 'faction').sort(byName);
  const coalitionNames = [...new Set(factions.map((entity) => entity.coalition).filter((name): name is string => Boolean(name)))];
  coalitionNames.sort((a, b) => a.localeCompare(b, 'zh-Hans-CN'));

  const nodes: PlacedNode[] = coalitionNames.map((name, index) => ({
    id: `coalition:${name}`,
    kind: 'coalition',
    x: Math.round((index - (coalitionNames.length - 1) / 2) * 220),
    y: COALITION_ROW,
  }));

  const groups = new Map<string, EntityRecord[]>();
  for (const faction of factions) {
    const key = faction.coalition ?? '无阵营';
    const list = groups.get(key) ?? [];
    list.push(faction);
    groups.set(key, list);
  }
  let cursor = 0;
  const orderedGroups = [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0], 'zh-Hans-CN'));
  for (const [, list] of orderedGroups) {
    for (const faction of list) {
      nodes.push({ id: `entity:${faction.entityKey}`, kind: 'faction', x: cursor, y: FACTION_ROW });
      cursor += 190;
    }
    cursor += 80;
  }
  const factionOffset = -(cursor - 80) / 2;
  for (const node of nodes) if (node.kind === 'faction') node.x = Math.round(node.x + factionOffset);

  const characters = entities.filter((entity) => entity.kind === 'character').sort((a, b) => {
    const sideA = sideOf(a.moralSpectrum);
    const sideB = sideOf(b.moralSpectrum);
    if (sideA !== sideB) return sideA.localeCompare(sideB);
    const groupCompare = groupKey(a).localeCompare(groupKey(b), 'zh-Hans-CN');
    if (groupCompare !== 0) return groupCompare;
    const raceCompare = (a.race ?? '').localeCompare(b.race ?? '', 'zh-Hans-CN');
    return raceCompare !== 0 ? raceCompare : byName(a, b);
  });

  let bottom = CHARACTER_TOP;
  const cursorBySide: Record<'left' | 'center' | 'right', number> = {
    left: CHARACTER_TOP,
    center: CHARACTER_TOP,
    right: CHARACTER_TOP,
  };
  const groupBySide: Record<'left' | 'center' | 'right', string> = { left: '', center: '', right: '' };
  for (const character of characters) {
    const side = sideOf(character.moralSpectrum);
    const group = groupKey(character);
    if (groupBySide[side] !== '' && groupBySide[side] !== group) cursorBySide[side] += 50;
    groupBySide[side] = group;
    const y = cursorBySide[side];
    nodes.push({ id: `entity:${character.entityKey}`, kind: 'character', x: COLUMN_X[side], y });
    bottom = Math.max(bottom, y);
    cursorBySide[side] += 90;
  }

  return { nodes, membersByFaction, coalitionNames, ghostY: bottom + 150 };
}
