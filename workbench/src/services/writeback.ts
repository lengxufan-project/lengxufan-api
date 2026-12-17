import type { DocumentRecord, MountRecord, WriteJournalEntry } from '../domain/types';
import type { StorageAdapter } from '../storage/adapters';
import { getFileHandleByPath, writeFileText } from '../fs/fsa';
import { decodeText, encodeText, hashText } from '../fs/textCodec';
import { parseFiles } from '../parser/parseClient';
import { verifyDocumentAnchors } from '../parser/anchorsVerify';
import { buildSyncBundle } from './syncRecords';

class WritebackError extends Error {
  constructor(readonly code: string, message: string) {
    super(message);
  }
}

async function restoreSource(
  root: FileSystemDirectoryHandle,
  path: string,
  journal: WriteJournalEntry,
  storage: StorageAdapter,
): Promise<boolean> {
  try {
    await writeFileText(root, path, journal.beforeContent);
    await storage.markJournalRestored(journal.journalId);
    return true;
  } catch {
    return false;
  }
}

/** baseHash + WriteAnchor validation, journal-first commit, verify-and-rollback. */
export async function saveDocument(args: {
  mount: MountRecord;
  storage: StorageAdapter;
  doc: DocumentRecord;
  nextText: string;
}): Promise<DocumentRecord> {
  const { mount, storage, doc, nextText } = args;
  if (mount.kind !== 'fsa' || !mount.handle) {
    throw new WritebackError('write_unsupported', '当前为只读快照挂载，无法写回源文件');
  }
  if (doc.encoding !== 'utf-8') {
    throw new WritebackError('encoding_unsupported', '源文件编码无法确认，已禁止写回');
  }

  const root = mount.handle;
  const file = await getFileHandleByPath(root, doc.path);
  const disk = decodeText(await (await file.getFile()).text());
  const diskHash = await hashText(disk.text);
  if (diskHash !== doc.hash) {
    throw new WritebackError('stale_content', '源文件哈希与本地库不一致，请先执行「扫描更新」');
  }
  verifyDocumentAnchors(doc, disk.text);

  const preview = await parseFiles([
    { path: doc.path, text: nextText, mtime: doc.mtime, size: doc.size },
  ]);
  if (preview.failures.length) {
    throw new WritebackError('preview_parse_failed', `写回前解析失败：${preview.failures[0].message}`);
  }
  const parsed = preview.results[0];
  const nextHash = await hashText(nextText);
  const journal: WriteJournalEntry = {
    journalId: crypto.randomUUID(),
    mountId: mount.id,
    filePath: doc.path,
    beforeContent: encodeText(disk.text, disk.bom),
    beforeHash: diskHash,
    afterHash: nextHash,
    createdAt: Date.now(),
  };
  await storage.journalWrite(journal);

  let meta: { mtime: number; size: number };
  try {
    meta = await writeFileText(root, doc.path, encodeText(nextText, disk.bom));
  } catch (error) {
    const restored = await restoreSource(root, doc.path, journal, storage);
    throw new WritebackError(
      'write_failed',
      `写回失败${restored ? '，已通过 journal 回滚' : `，回滚未成功（journal ${journal.journalId}）`}：${
        error instanceof Error ? error.message : String(error)
      }`,
    );
  }

  const afterFile = await getFileHandleByPath(root, doc.path);
  const after = decodeText(await (await afterFile.getFile()).text());
  if ((await hashText(after.text)) !== nextHash) {
    const restored = await restoreSource(root, doc.path, journal, storage);
    throw new WritebackError(
      'write_verify_failed',
      restored ? '写入校验失败，已通过 journal 回滚' : `写入校验失败且回滚未成功（journal ${journal.journalId}）`,
    );
  }

  const now = Date.now();
  const updated: DocumentRecord = {
    ...doc,
    text: nextText,
    bom: disk.bom,
    eol: after.eol,
    encoding: after.encoding,
    mtime: meta.mtime,
    size: meta.size,
    hash: nextHash,
    parsed: { ...parsed, mtime: meta.mtime, size: meta.size },
    parsedAt: now,
  };
  const bundle = buildSyncBundle({
    mountId: mount.id,
    results: [updated.parsed],
    textByPath: new Map([[doc.path, nextText]]),
    metaByPath: new Map([[doc.path, { bom: disk.bom, eol: after.eol, encoding: after.encoding }]]),
    failures: [],
    now,
  });
  await storage.applySync({
    mountId: mount.id,
    documents: [updated],
    entities: bundle.entities,
    removedDocumentIds: [],
    errors: bundle.errors,
    replaceErrorDocIds: bundle.replaceDocIds,
    relations: bundle.relations,
    replaceRelationSourceIds: bundle.relationSourceIds,
  });
  return updated;
}
