import type { EntityRecord, Relation } from '../../domain/types';

export type CauseWeight = 'escalate' | 'neutral';

/** One explainable cause of a conflict. `available: false` means "数据不足", never guessed. */
export interface CauseRow {
  code: string;
  title: string;
  detail: string;
  available: boolean;
  weight: CauseWeight;
}

export interface MemberConflictRow {
  sourceName: string;
  targetName: string;
  reason: string;
}

export interface ConflictAggregation {
  count: number;
  members: MemberConflictRow[];
}

const MISSING = '数据不足';

function cause(code: string, title: string, detail: string, available: boolean, weight: CauseWeight): CauseRow {
  return { code, title, detail: available ? detail : MISSING, available, weight };
}

function coalitionOf(entity: EntityRecord, byName: Map<string, EntityRecord>): string | null {
  if (entity.kind === 'faction') return entity.coalition;
  const faction = entity.factionMembership?.faction;
  return faction ? byName.get(faction)?.coalition ?? null : null;
}

function memberKeys(relations: Relation[], factionKey: string): Set<string> {
  return new Set(
    relations
      .filter((relation) => relation.type === 'member_of' && relation.targetEntityKey === factionKey)
      .map((relation) => relation.sourceEntityKey),
  );
}

/** Faction-vs-faction conflicts roll up from member-level conflict edges. */
export function aggregateFactionConflict(
  source: EntityRecord | null,
  target: EntityRecord | null,
  relations: Relation[],
  byKey: Map<string, EntityRecord>,
): ConflictAggregation | null {
  if (!source || !target || source.kind !== 'faction' || target.kind !== 'faction') return null;
  const left = memberKeys(relations, source.entityKey);
  const right = memberKeys(relations, target.entityKey);
  const seen = new Set<string>();
  const members: MemberConflictRow[] = [];
  for (const relation of relations) {
    if (relation.type !== 'conflict' || !left.has(relation.sourceEntityKey)) continue;
    const targetKey = relation.targetEntityKey;
    if (!targetKey || !right.has(targetKey)) continue;
    const pairKey = [relation.sourceEntityKey, targetKey].sort().join('::');
    if (seen.has(pairKey)) continue;
    seen.add(pairKey);
    members.push({
      sourceName: byKey.get(relation.sourceEntityKey)?.name ?? relation.sourceEntityKey,
      targetName: byKey.get(targetKey)?.name ?? relation.targetName,
      reason: relation.reason ?? '未注明原因',
    });
  }
  members.sort((a, b) => a.sourceName.localeCompare(b.sourceName, 'zh-Hans-CN'));
  return { count: members.length, members };
}

/** Derived signals only; missing values yield an explicit "数据不足" row. */
export function collectCauses(
  source: EntityRecord | null,
  target: EntityRecord | null,
  relation: Relation,
  byName: Map<string, EntityRecord>,
): CauseRow[] {
  const causes: CauseRow[] = [];
  const moralA = source?.moralSpectrum ?? null;
  const moralB = target?.moralSpectrum ?? null;
  const gap = moralA !== null && moralB !== null ? Math.abs(moralA - moralB) : null;
  causes.push(
    cause('moral_gap', '道德光谱差', gap !== null ? `差值 ${gap}（${moralA} vs ${moralB}）` : '',
      gap !== null, gap !== null && gap >= 40 ? 'escalate' : 'neutral'),
  );

  const raceA = source?.race ?? null;
  const raceB = target?.race ?? null;
  const hasRace = Boolean(raceA && raceB);
  causes.push(
    cause('race', '种族关系', hasRace ? (raceA === raceB ? `同种族（${raceA}）` : `异族（${raceA} / ${raceB}）`) : '',
      hasRace, 'neutral'),
  );

  const factionA = source?.factionMembership?.faction ?? null;
  const factionB = target?.factionMembership?.faction ?? null;
  const hasFaction = Boolean(factionA && factionB);
  causes.push(
    cause('affiliation', '势力归属', hasFaction ? (factionA === factionB ? `同属 ${factionA}` : `${factionA} vs ${factionB}`) : '',
      hasFaction, hasFaction && factionA !== factionB ? 'escalate' : 'neutral'),
  );

  const coalitionA = source ? coalitionOf(source, byName) : null;
  const coalitionB = target ? coalitionOf(target, byName) : null;
  const hasCoalition = Boolean(coalitionA && coalitionB);
  causes.push(
    cause('coalition', '阵营关系',
      hasCoalition ? (coalitionA === coalitionB ? `同属阵营 ${coalitionA}` : `阵营对立（${coalitionA} / ${coalitionB}）`) : '',
      hasCoalition, hasCoalition && coalitionA !== coalitionB ? 'escalate' : 'neutral'),
  );

  const leftTargets = new Set((source?.conflictTargets ?? []).map((item) => item.target));
  const rightTargets = new Set((target?.conflictTargets ?? []).map((item) => item.target));
  const mutual = leftTargets.has(relation.targetName) && Boolean(source?.name && rightTargets.has(source.name));
  const shared = [...leftTargets].filter(
    (name) => rightTargets.has(name) && name !== source?.name && name !== target?.name,
  );
  const hasTargets = Boolean(source && target && (leftTargets.size > 0 || rightTargets.size > 0));
  const targetDetail = [
    mutual ? '双方互相列为冲突目标' : '',
    shared.length ? `共同冲突目标：${shared.join('、')}` : '',
  ].filter(Boolean).join('；') || '未发现共同冲突目标';
  causes.push(
    cause('shared_target', '冲突目标交集', targetDetail, hasTargets, mutual || shared.length ? 'escalate' : 'neutral'),
  );
  return causes;
}
