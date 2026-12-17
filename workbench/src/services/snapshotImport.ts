import type { MountRecord, SyncSummary } from '../domain/types';
import type { StorageAdapter } from '../storage/adapters';
import { collectSnapshotFiles } from '../fs/fallback';
import { createSnapshotMount } from './mountFactory';
import { syncSnapshot } from './syncSnapshot';
import type { ProgressFn } from './syncShared';

/** Reads a picked folder once, then parses it into a read-only snapshot mount. */
export async function importSnapshot(args: {
  storage: StorageAdapter;
  files: FileList;
  onProgress: ProgressFn;
}): Promise<{ mount: MountRecord; summary: SyncSummary }> {
  const collected = await collectSnapshotFiles(args.files);
  if (!collected.files.length) throw new Error('所选内容中没有 Markdown 文件');
  const mount = await createSnapshotMount(args.storage, args.files, collected.files.length);
  const summary = await syncSnapshot({
    mount,
    storage: args.storage,
    files: collected.files,
    readFailures: collected.failures.map((failure) => ({ ...failure, line: null })),
    onProgress: args.onProgress,
  });
  return { mount, summary };
}
