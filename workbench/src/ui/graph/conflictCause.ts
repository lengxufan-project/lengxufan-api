import type { EntityRecord, Relation } from '../../domain/types';
import { aggregateFactionConflict, collectCauses } from './conflictSignals';
import type { CauseRow, ConflictAggregation } from './conflictSignals';

export type { CauseRow, ConflictAggregation, MemberConflictRow } from './conflictSignals';

export interface ConflictAnalysis {
  handwritten: string | null;
  causes: CauseRow[];
  narrative: string;
  severity: 'high' | 'medium' | 'low' | 'unknown';
  aggregation: ConflictAggregation | null;
}

/** Pure explanation model for one `conflict` edge: handwriting + derived signals, never guesses. */
export function analyzeConflict(args: {
  relation: Relation;
  entities: EntityRecord[];
  relations: Relation[];
}): ConflictAnalysis {
  const byKey = new Map(args.entities.map((entity) => [entity.entityKey, entity]));
  const byName = new Map<string, EntityRecord>();
  for (const entity of args.entities) if (!byName.has(entity.name)) byName.set(entity.name, entity);

  const source = byKey.get(args.relation.sourceEntityKey) ?? null;
  const target = args.relation.targetEntityKey
    ? byKey.get(args.relation.targetEntityKey) ?? null
    : byName.get(args.relation.targetName) ?? null;

  const causes = collectCauses(source, target, args.relation, byName);
  const aggregation = aggregateFactionConflict(source, target, args.relations, byKey);
  const handwritten = args.relation.reason;
  const escalating = causes.filter((item) => item.available && item.weight === 'escalate');

  let narrative = '数据不足，不推测成因';
  if (handwritten && escalating.length) {
    narrative = `「${handwritten}」 + ${escalating.map((item) => item.detail).join(' + ')} → 冲突升级`;
  } else if (handwritten) {
    narrative = `仅有单一成因：手写原因「${handwritten}」`;
  } else if (escalating.length) {
    narrative = `手写原因缺失；由属性推导：${escalating.map((item) => item.detail).join(' + ')} → 冲突升级`;
  }

  const moralA = source?.moralSpectrum ?? null;
  const moralB = target?.moralSpectrum ?? null;
  const gap = moralA !== null && moralB !== null ? Math.abs(moralA - moralB) : null;
  const severity: ConflictAnalysis['severity'] = gap !== null && gap >= 100
    ? 'high'
    : escalating.length > 0
      ? 'medium'
      : handwritten
        ? 'low'
        : 'unknown';

  return { handwritten, causes, narrative, severity, aggregation };
}
