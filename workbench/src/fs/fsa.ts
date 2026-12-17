export type PermissionMode = 'read' | 'readwrite';

export interface MountedFile {
  path: string;
  handle: FileSystemFileHandle;
  mtime: number;
  size: number;
}

const MARKDOWN = /\.(md|markdown)$/i;
const SKIP_DIRS = new Set(['node_modules', 'dist', 'build', 'coverage']);

type PermissionApi = {
  queryPermission?: (descriptor?: { mode?: PermissionMode }) => Promise<PermissionState>;
  requestPermission?: (descriptor?: { mode?: PermissionMode }) => Promise<PermissionState>;
};

type DirectoryEntries = {
  entries(): AsyncIterableIterator<[string, FileSystemHandle]>;
};

/** Queries permission and only requests it when a user gesture is on the call stack. */
export async function ensurePermission(
  handle: FileSystemDirectoryHandle,
  mode: PermissionMode,
): Promise<boolean> {
  const api = handle as unknown as PermissionApi;
  if (!api.queryPermission) return true;
  const state = await api.queryPermission({ mode });
  if (state === 'granted') return true;
  if (state === 'denied' || !api.requestPermission) return false;
  try {
    return (await api.requestPermission({ mode })) === 'granted';
  } catch {
    return false;
  }
}

/** Read-only permission probe used during restore; never triggers a prompt. */
export async function queryPermission(
  handle: FileSystemDirectoryHandle,
  mode: PermissionMode,
): Promise<PermissionState | null> {
  const api = handle as unknown as PermissionApi;
  if (!api.queryPermission) return null;
  return api.queryPermission({ mode });
}

export async function scanMarkdownTree(
  root: FileSystemDirectoryHandle,
  onCount?: (count: number) => void,
): Promise<MountedFile[]> {
  const out: MountedFile[] = [];
  async function walk(dir: FileSystemDirectoryHandle, prefix: string): Promise<void> {
    const iterator = (dir as unknown as DirectoryEntries).entries();
    for await (const [name, entry] of iterator) {
      if (entry.kind === 'directory') {
        if (name.startsWith('.') || SKIP_DIRS.has(name)) continue;
        await walk(entry as FileSystemDirectoryHandle, `${prefix}${name}/`);
        continue;
      }
      if (!MARKDOWN.test(name)) continue;
      const fileHandle = entry as FileSystemFileHandle;
      const file = await fileHandle.getFile();
      out.push({ path: `${prefix}${name}`, handle: fileHandle, mtime: file.lastModified, size: file.size });
      onCount?.(out.length);
    }
  }
  await walk(root, '');
  return out;
}

export async function readFileText(handle: FileSystemFileHandle): Promise<string> {
  return (await handle.getFile()).text();
}

function safeSegments(path: string): string[] {
  const parts = path.split('/').filter(Boolean);
  if (!parts.length || parts.some((part) => part === '..')) throw new Error(`非法文件路径：${path}`);
  return parts;
}

export async function getFileHandleByPath(
  root: FileSystemDirectoryHandle,
  path: string,
): Promise<FileSystemFileHandle> {
  const parts = safeSegments(path);
  let dir = root;
  for (const part of parts.slice(0, -1)) {
    dir = await dir.getDirectoryHandle(part);
  }
  return dir.getFileHandle(parts[parts.length - 1]);
}

/** Writes through createWritable so the browser commits only after close(). */
export async function writeFileText(
  root: FileSystemDirectoryHandle,
  path: string,
  text: string,
): Promise<{ mtime: number; size: number }> {
  const permitted = await ensurePermission(root, 'readwrite');
  if (!permitted) throw new Error('文件夹写权限未授权，请重新授权后重试');
  const handle = await getFileHandleByPath(root, path);
  const writable = await handle.createWritable();
  try {
    await writable.write(text);
    await writable.close();
  } catch (error) {
    try {
      await writable.abort();
    } catch {
      /* abort best effort */
    }
    throw error;
  }
  const file = await handle.getFile();
  return { mtime: file.lastModified, size: file.size };
}
