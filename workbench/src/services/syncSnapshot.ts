import type { MountRecord, SyncSummary } from '../domain/types';
import type { StorageAdapter } from '../storage/adapters';
import type { SnapshotFile } from '../fs/fallback';
import { decodeText } from '../fs/textCodec';
import { parseFiles } from '../parser/parseClient';
import type { ParseFailure, ParseInputFile } from '../parser/protocol';
import { detectNameConflicts, type DocumentMeta, type ProgressFn } from './syncShared';
import { buildSyncBundle } from './syncRecords';

/** One-shot read-only sync for Safari/Firefox/mobile snapshots. */
export async function syncSnapshot(args: {
  mount: MountRecord;
  storage: StorageAdapter;
  files: SnapshotFile[];
  readFailures: ParseFailure[];
  onProgress: ProgressFn;
}): Promise<SyncSummary> {
  const { mount, storage, files, readFailures, onProgress } = args;
  const existing = await storage.listDocuments(mount.id);
  const currentPaths = new Set(files.map((file) => file.path));
  const textByPath = new Map<string, string>();
  const metaByPath = new Map<string, DocumentMeta>();
  const inputs: ParseInputFile[] = files.map((file) => {
    const decoded = decodeText(file.text);
    textByPath.set(file.path, decoded.text);
    metaByPath.set(file.path, { bom: decoded.bom, eol: decoded.eol, encoding: decoded.encoding });
    return { path: file.path, text: decoded.text, mtime: file.mtime, size: file.size };
  });

  onProgress('parsing', 0, inputs.length);
  const parsed = await parseFiles(inputs, (processed, total) => onProgress('parsing', processed, total));
  const now = Date.now();
  const bundle = buildSyncBundle({
    mountId: mount.id,
    results: parsed.results,
    textByPath,
    metaByPath,
    failures: [...readFailures, ...parsed.failures],
    now,
  });

  const nameEntries = [
    ...existing.map((doc) => ({ path: doc.path, name: doc.parsed.name })),
    ...parsed.results.map((result) => ({ path: result.path, name: result.name })),
  ];
  const maps = new Map(nameEntries.map((entry) => [`${entry.path}::${entry.name}`, entry]));
  bundle.errors.push(...detectNameConflicts(mount.id, [...maps.values()], now));

  onProgress('saving', 0, 0);
  await storage.applySync({
    mountId: mount.id,
    documents: bundle.documents,
    entities: bundle.entities,
    removedDocumentIds: existing.filter((doc) => !currentPaths.has(doc.path)).map((doc) => doc.id),
    errors: bundle.errors,
    replaceErrorDocIds: bundle.replaceDocIds,
    relations: bundle.relations,
    replaceRelationSourceIds: bundle.relationSourceIds,
    clearConflicts: true,
  });
  const at = Date.now();
  await storage.saveMount({ ...mount, lastSyncAt: at, fileCount: files.length });

  return {
    fileCount: files.length,
    parsedCount: parsed.results.length,
    unchangedCount: 0,
    errorCount: bundle.errors.filter((error) => error.severity === 'error').length,
    at,
  };
}
