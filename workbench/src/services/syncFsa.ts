import type { DocumentRecord, MountRecord, SyncSummary } from '../domain/types';
import type { StorageAdapter } from '../storage/adapters';
import { readFileText, scanMarkdownTree } from '../fs/fsa';
import { decodeText, hashText } from '../fs/textCodec';
import { parseFiles } from '../parser/parseClient';
import type { ParseFailure, ParseInputFile } from '../parser/protocol';
import { detectNameConflicts, type DocumentMeta, type ProgressFn } from './syncShared';
import { buildSyncBundle } from './syncRecords';

/** Fixed order: path diff → size+mtime → hash → parse. */
export async function syncFsa(args: {
  mount: MountRecord;
  storage: StorageAdapter;
  fullRescan: boolean;
  onProgress: ProgressFn;
}): Promise<SyncSummary> {
  const { mount, storage, fullRescan, onProgress } = args;
  if (!mount.handle) throw new Error('挂载句柄缺失，请重新授权');

  const existing = await storage.listDocuments(mount.id);
  const existingByPath = new Map(existing.map((doc) => [doc.path, doc]));
  onProgress('scanning', 0, 0);
  const files = await scanMarkdownTree(mount.handle, (count) => onProgress('scanning', count, 0));
  const currentPaths = new Set(files.map((file) => file.path));

  const inputs: ParseInputFile[] = [];
  const failures: ParseFailure[] = [];
  const metadataDocs: DocumentRecord[] = [];
  const textByPath = new Map<string, string>();
  const metaByPath = new Map<string, DocumentMeta>();
  let unchangedCount = 0;

  for (const file of files) {
    const old = existingByPath.get(file.path);
    if (!fullRescan && old && old.mtime === file.mtime && old.size === file.size) {
      unchangedCount += 1;
      continue;
    }
    try {
      const decoded = decodeText(await readFileText(file.handle));
      if (decoded.encoding === 'unknown') {
        failures.push({ path: file.path, line: null, message: '编码无法确认（存在替换字符），已跳过写回' });
      }
      if (!fullRescan && old && (await hashText(decoded.text)) === old.hash) {
        unchangedCount += 1;
        metadataDocs.push({
          ...old,
          mtime: file.mtime,
          size: file.size,
          bom: decoded.bom,
          eol: decoded.eol,
          encoding: decoded.encoding,
          parsed: { ...old.parsed, mtime: file.mtime, size: file.size },
        });
        continue;
      }
      inputs.push({ path: file.path, text: decoded.text, mtime: file.mtime, size: file.size });
      textByPath.set(file.path, decoded.text);
      metaByPath.set(file.path, { bom: decoded.bom, eol: decoded.eol, encoding: decoded.encoding });
    } catch (error) {
      failures.push({ path: file.path, line: null, message: error instanceof Error ? error.message : String(error) });
    }
  }

  onProgress('parsing', 0, inputs.length);
  const parsed = await parseFiles(inputs, (processed, total) => onProgress('parsing', processed, total));
  failures.push(...parsed.failures);
  const now = Date.now();
  const bundle = buildSyncBundle({
    mountId: mount.id,
    results: parsed.results,
    textByPath,
    metaByPath,
    failures,
    now,
  });

  const incomingPaths = new Set(parsed.results.map((result) => result.path));
  const nameEntries = [
    ...existing.filter((doc) => !incomingPaths.has(doc.path)).map((doc) => ({ path: doc.path, name: doc.parsed.name })),
    ...parsed.results.map((result) => ({ path: result.path, name: result.name })),
  ];
  bundle.errors.push(...detectNameConflicts(mount.id, nameEntries, now));

  const removedDocumentIds = existing.filter((doc) => !currentPaths.has(doc.path)).map((doc) => doc.id);
  onProgress('saving', 0, 0);
  await storage.applySync({
    mountId: mount.id,
    documents: [...bundle.documents, ...metadataDocs],
    entities: bundle.entities,
    removedDocumentIds,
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
    unchangedCount,
    errorCount: bundle.errors.filter((error) => error.severity === 'error').length,
    at,
  };
}
