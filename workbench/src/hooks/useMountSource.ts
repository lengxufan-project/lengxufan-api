import { useMemo } from 'react';
import type { MountRecord } from '../domain/types';
import { detectFsCapabilities } from '../fs/capability';
import { importSnapshot } from '../services/snapshotImport';
import { createFsaMount } from '../services/mountFactory';
import type { useWorkspace } from './useWorkspace';

type Workspace = ReturnType<typeof useWorkspace>;

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** Mount acquisition: picker, drag-and-drop, snapshot fallback and first sync. */
export function useMountSource(ws: Workspace) {
  const capabilities = useMemo(detectFsCapabilities, []);

  async function runFsaSync(mount: MountRecord, fullRescan: boolean) {
    const storage = ws.storageRef.current;
    if (!storage || !mount.handle) return;
    try {
      const [{ ensurePermission }, { syncFsa }] = await Promise.all([
        import('../fs/fsa'),
        import('../services/syncFsa'),
      ]);
      if (!(await ensurePermission(mount.handle, 'readwrite'))) {
        ws.setPermissionLost(true);
        throw new Error('文件夹权限已失效，请点击「重新授权」');
      }
      ws.setPermissionLost(false);
      const summary = await syncFsa({
        mount,
        storage,
        fullRescan,
        onProgress: (phase, processed, total) =>
          ws.setStatus({ phase, processed, total, fileCount: mount.fileCount }),
      });
      const [updated, list] = await Promise.all([storage.getMount(mount.id), storage.listMounts()]);
      if (updated) ws.setActiveMount(updated);
      ws.setMounts(list);
      await ws.loadData(storage, mount.id);
      ws.setStatus({ phase: 'synced', fileCount: summary.fileCount, at: summary.at });
      ws.setNotice(summary.errorCount ? `同步完成，${summary.errorCount} 个解析错误已记录` : null);
    } catch (error) {
      const message = messageOf(error);
      ws.setStatus({ phase: 'error', message });
      ws.setNotice(message);
    }
  }

  async function mountDirectory(handle: FileSystemDirectoryHandle) {
    const storage = ws.storageRef.current;
    if (!storage) return;
    const { ensurePermission } = await import('../fs/fsa');
    if (!(await ensurePermission(handle, 'readwrite'))) {
      ws.setNotice('未获得文件夹写权限');
      return;
    }
    const mount = await createFsaMount(storage, handle);
    ws.setActiveMount(mount);
    ws.setMounts(await storage.listMounts());
    ws.setDocuments([]);
    ws.setEntities([]);
    ws.setErrors([]);
    ws.setRelations([]);
    ws.setSelectedId(null);
    await runFsaSync(mount, true);
  }

  async function chooseDirectory() {
    if (!capabilities.caps.folderPick || capabilities.caps.folderPick !== 'native') {
      ws.setNotice(capabilities.reason);
      return;
    }
    try {
      const { pickDirectory } = await import('../fs/picker');
      const handle = await pickDirectory();
      if (handle) await mountDirectory(handle);
    } catch (error) {
      ws.setNotice(messageOf(error));
    }
  }

  async function dropDirectory(items: DataTransferItemList) {
    if (!capabilities.caps.folderPick || capabilities.caps.folderPick !== 'native') {
      ws.setNotice('当前环境不支持拖拽文件夹句柄，请使用「选择文件夹」');
      return;
    }
    try {
      const { directoryFromDrop } = await import('../fs/picker');
      const handle = await directoryFromDrop(items);
      if (!handle) {
        ws.setNotice('未检测到文件夹，请直接拖入包含 Markdown 的文件夹');
        return;
      }
      await mountDirectory(handle);
    } catch (error) {
      ws.setNotice(messageOf(error));
    }
  }

  async function chooseSnapshot(files: FileList) {
    const storage = ws.storageRef.current;
    if (!storage) return;
    try {
      ws.setStatus({ phase: 'parsing', processed: 0, total: files.length });
      const { mount, summary } = await importSnapshot({
        storage,
        files,
        onProgress: (phase, processed, total) => ws.setStatus({ phase, processed, total }),
      });
      ws.setActiveMount(mount);
      ws.setMounts(await storage.listMounts());
      await ws.loadData(storage, mount.id);
      ws.setStatus({ phase: 'synced', fileCount: summary.fileCount, at: summary.at });
      ws.setNotice('只读快照已载入：不支持写回，刷新数据需重新选择文件夹');
    } catch (error) {
      const message = messageOf(error);
      ws.setStatus({ phase: 'error', message });
      ws.setNotice(message);
    }
  }

  return { capabilities, runFsaSync, chooseDirectory, dropDirectory, chooseSnapshot };
}
