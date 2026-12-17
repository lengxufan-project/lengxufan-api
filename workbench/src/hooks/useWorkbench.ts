import type { DocumentRecord } from '../domain/types';
import { useWorkspace } from './useWorkspace';
import { useMountSource } from './useMountSource';

export function useWorkbench() {
  const ws = useWorkspace();
  const source = useMountSource(ws);

  async function rescan(fullRescan = false) {
    if (!ws.activeMount) return;
    if (ws.activeMount.kind === 'snapshot') {
      ws.setNotice('只读快照无法重新扫描，请重新选择文件夹');
      return;
    }
    await source.runFsaSync(ws.activeMount, fullRescan);
  }

  async function reauthorize() {
    if (!ws.activeMount?.handle) return;
    const { ensurePermission } = await import('../fs/fsa');
    if (!(await ensurePermission(ws.activeMount.handle, 'readwrite'))) {
      ws.setNotice('重新授权被拒绝，请再次选择文件夹');
      return;
    }
    ws.setPermissionLost(false);
    await source.runFsaSync(ws.activeMount, false);
  }

  async function save(doc: DocumentRecord, nextText: string): Promise<DocumentRecord> {
    const storage = ws.storageRef.current;
    if (!storage || !ws.activeMount) throw new Error('存储尚未就绪');
    if (source.capabilities.caps.writeBack === 'none' || ws.activeMount.kind !== 'fsa') {
      throw new Error('当前能力矩阵不允许写回源文件');
    }
    const { saveDocument } = await import('../services/writeback');
    const updated = await saveDocument({ mount: ws.activeMount, storage, doc, nextText });
    ws.setDocuments((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    ws.setEntities(await storage.getEntities(ws.activeMount.id));
    ws.setErrors(await storage.listParseErrors(ws.activeMount.id));
    ws.setRelations(await storage.getRelations(ws.activeMount.id));
    ws.setStatus({ phase: 'synced', fileCount: ws.activeMount.fileCount, at: Date.now() });
    return updated;
  }

  return {
    ready: ws.ready,
    capabilities: source.capabilities,
    mounts: ws.mounts,
    activeMount: ws.activeMount,
    documents: ws.documents,
    entities: ws.entities,
    relations: ws.relations,
    errors: ws.errors,
    selectedId: ws.selectedId,
    status: ws.status,
    notice: ws.notice,
    permissionLost: ws.permissionLost,
    selectDocument: ws.setSelectedId,
    clearNotice: () => ws.setNotice(null),
    chooseDirectory: source.chooseDirectory,
    dropDirectory: source.dropDirectory,
    chooseSnapshot: source.chooseSnapshot,
    activate: ws.activate,
    rescan,
    reauthorize,
    save,
  };
}
