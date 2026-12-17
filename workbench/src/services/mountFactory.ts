import type { MountRecord } from '../domain/types';
import type { StorageAdapter } from '../storage/adapters';

export async function createFsaMount(
  storage: StorageAdapter,
  handle: FileSystemDirectoryHandle,
): Promise<MountRecord> {
  const mount: MountRecord = {
    id: crypto.randomUUID(),
    name: handle.name,
    kind: 'fsa',
    handle,
    createdAt: Date.now(),
    fileCount: 0,
  };
  await storage.saveMount(mount);
  return mount;
}

export async function createSnapshotMount(
  storage: StorageAdapter,
  files: FileList,
  fileCount: number,
): Promise<MountRecord> {
  const first = files[0] as (File & { webkitRelativePath?: string }) | undefined;
  const folder = first?.webkitRelativePath?.split('/')[0];
  const mount: MountRecord = {
    id: crypto.randomUUID(),
    name: folder ? `快照 · ${folder}` : '只读快照',
    kind: 'snapshot',
    createdAt: Date.now(),
    fileCount,
  };
  await storage.saveMount(mount);
  return mount;
}
