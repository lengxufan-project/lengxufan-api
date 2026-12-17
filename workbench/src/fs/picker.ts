type PickerWindow = {
  showDirectoryPicker?: (options?: { mode?: 'read' | 'readwrite' }) => Promise<FileSystemDirectoryHandle>;
};

/** Must be called inside a user gesture. Returns null when the user cancels. */
export async function pickDirectory(): Promise<FileSystemDirectoryHandle | null> {
  const picker = (window as unknown as PickerWindow).showDirectoryPicker;
  if (!picker) throw new Error('当前浏览器不支持 showDirectoryPicker');
  try {
    return await picker({ mode: 'readwrite' });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') return null;
    throw error;
  }
}

/** Extracts a directory handle from a Chromium drag-and-drop payload. */
export async function directoryFromDrop(
  items: DataTransferItemList,
): Promise<FileSystemDirectoryHandle | null> {
  const first = items[0] as unknown as { getAsFileSystemHandle?: () => Promise<FileSystemHandle | null> };
  if (!first?.getAsFileSystemHandle) return null;
  const handle = await first.getAsFileSystemHandle();
  return handle && handle.kind === 'directory' ? (handle as FileSystemDirectoryHandle) : null;
}
