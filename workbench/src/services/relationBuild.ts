import type { ParsedDocument, Relation } from '../domain/types';

interface RelationDraft {
  targetName: string;
  type: string;
  reason: string | null;
  targetType: Relation['targetType'];
}

/**
 * Builds every edge owned by one document: P1 relations, faction membership,
 * conflict reasons, and faction→coalition membership. Targets resolve at read time.
 */
export function buildDocumentRelations(args: {
  docId: string;
  mountId: string;
  sourceEntityKey: string;
  parsed: ParsedDocument;
  now: number;
}): Relation[] {
  const { parsed } = args;
  const drafts: RelationDraft[] = [];
  for (const raw of parsed.relations) {
    drafts.push({ targetName: raw.targetName, type: raw.type, reason: null, targetType: 'unknown' });
  }
  if (parsed.kind === 'character' && parsed.dimensions.factionMembership) {
    drafts.push({
      targetName: parsed.dimensions.factionMembership.faction,
      type: 'member_of',
      reason: null,
      targetType: 'entity',
    });
  }
  for (const conflict of parsed.dimensions.conflictTargets) {
    drafts.push({ targetName: conflict.target, type: 'conflict', reason: conflict.reason, targetType: 'entity' });
  }
  if (parsed.kind === 'faction' && parsed.dimensions.coalition) {
    drafts.push({ targetName: parsed.dimensions.coalition, type: 'belongs_to', reason: null, targetType: 'coalition' });
  }

  return drafts.map((draft, index) => ({
    id: `${args.docId}::rel-${index}`,
    mountId: args.mountId,
    sourceDocId: args.docId,
    sourceEntityKey: args.sourceEntityKey,
    targetName: draft.targetName,
    targetEntityKey: null,
    type: draft.type,
    reason: draft.reason,
    sourceType: parsed.kind,
    targetType: draft.targetType,
    at: args.now,
  }));
}
