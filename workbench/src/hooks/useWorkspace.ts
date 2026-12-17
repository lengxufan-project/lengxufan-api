import { useEffect, useRef, useState } from 'react';
import type {
  DocumentRecord,
  EntityRecord,
  MountRecord,
  ParseErrorRecord,
  Relation,
  WorkbenchStatus,
} from '../domain/types';
import type { StorageAdapter } from '../storage/adapters';
import { getStorage } from '../storage/repository';

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** Owns mount/document state and handle restoration. Actions live in useWorkbench. */
export function useWorkspace() {
  const storageRef = useRef<StorageAdapter | null>(null);
  const [ready, setReady] = useState(false);
  const [mounts, setMounts] = useState<MountRecord[]>([]);
  const [activeMount, setActiveMount] = useState<MountRecord | null>(null);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [entities, setEntities] = useState<EntityRecord[]>([]);
  const [errors, setErrors] = useState<ParseErrorRecord[]>([]);
  const [relations, setRelations] = useState<Relation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [status, setStatus] = useState<WorkbenchStatus>({ phase: 'idle' });
  const [notice, setNotice] = useState<string | null>(null);
  const [permissionLost, setPermissionLost] = useState(false);

  async function loadData(storage: StorageAdapter, mountId: string) {
    const [docs, ents, errs, rels] = await Promise.all([
      storage.listDocuments(mountId),
      storage.getEntities(mountId),
      storage.listParseErrors(mountId),
      storage.getRelations(mountId),
    ]);
    setDocuments(docs);
    setEntities(ents);
    setErrors(errs);
    setRelations(rels);
    setSelectedId((prev) => (prev && docs.some((doc) => doc.id === prev) ? prev : docs[0]?.id ?? null));
  }

  async function activate(mount: MountRecord) {
    const storage = storageRef.current;
    if (!storage) return;
    setActiveMount(mount);
    setSelectedId(null);
    await loadData(storage, mount.id);
    if (mount.kind === 'fsa' && mount.handle) {
      // Loaded dynamically so mobile/snapshot bundles never touch FSA-only code.
      const { queryPermission } = await import('../fs/fsa');
      const permission = await queryPermission(mount.handle, 'readwrite');
      setPermissionLost(permission !== null && permission !== 'granted');
    } else {
      setPermissionLost(false);
    }
    setStatus(
      mount.lastSyncAt
        ? { phase: 'synced', fileCount: mount.fileCount, at: mount.lastSyncAt }
        : { phase: 'idle' },
    );
  }

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const storage = await getStorage();
        if (cancelled) return;
        storageRef.current = storage;
        const list = await storage.listMounts();
        setMounts(list);
        if (list[0]) await activate(list[0]);
        setReady(true);
      } catch (error) {
        setNotice(`本地库初始化失败：${messageOf(error)}`);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return {
    storageRef,
    ready,
    mounts,
    setMounts,
    activeMount,
    setActiveMount,
    documents,
    setDocuments,
    entities,
    setEntities,
    errors,
    setErrors,
    relations,
    setRelations,
    selectedId,
    setSelectedId,
    status,
    setStatus,
    notice,
    setNotice,
    permissionLost,
    setPermissionLost,
    loadData,
    activate,
  };
}
