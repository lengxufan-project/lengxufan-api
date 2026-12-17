import type { WorkbenchDatabase } from './db';
import type { ApplySyncInput } from './adapters';

/** Persists a sync batch atomically: changed docs, entities, errors and removals. */
export async function applySyncToDb(db: WorkbenchDatabase, input: ApplySyncInput): Promise<void> {
  const stores = ['documents', 'characters', 'factions', 'parse_errors', 'relations'] as const;
  const tx = db.transaction(stores, 'readwrite');
  const documents = tx.objectStore('documents');
  const characters = tx.objectStore('characters');
  const factions = tx.objectStore('factions');
  const errors = tx.objectStore('parse_errors');
  const relations = tx.objectStore('relations');

  for (const doc of input.documents) {
    await documents.put(doc);
  }
  for (const entity of input.entities) {
    await characters.put(entity);
    await factions.delete(entity.id);
    if (entity.kind === 'faction') {
      await factions.put(entity);
      await characters.delete(entity.id);
    }
  }
  for (const documentId of input.removedDocumentIds) {
    await documents.delete(documentId);
    await characters.delete(documentId);
    await factions.delete(documentId);
    const keys = await errors.index('by-document').getAllKeys(documentId);
    for (const key of keys) await errors.delete(key);
    const edgeKeys = await relations.index('by-source').getAllKeys(documentId);
    for (const key of edgeKeys) await relations.delete(key);
  }
  for (const documentId of input.replaceRelationSourceIds) {
    const edgeKeys = await relations.index('by-source').getAllKeys(documentId);
    for (const key of edgeKeys) await relations.delete(key);
  }
  for (const documentId of input.replaceErrorDocIds) {
    const keys = await errors.index('by-document').getAllKeys(documentId);
    for (const key of keys) await errors.delete(key);
  }
  // Conflict rows are recomputed only by full syncs, so stale entries must not accumulate there.
  if (input.clearConflicts) {
    const mountErrors = await errors.index('by-mount').getAll(input.mountId);
    for (const error of mountErrors) {
      if (error.code === 'entity_name_conflict') await errors.delete(error.id);
    }
  }
  for (const error of input.errors) {
    await errors.put(error);
  }
  for (const relation of input.relations) {
    await relations.put(relation);
  }
  await tx.done;
}
