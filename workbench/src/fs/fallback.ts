export interface SnapshotFile {
  path: string;
  text: string;
  mtime: number;
  size: number;
}

export interface SnapshotReadFailure {
  path: string;
  message: string;
}

const MARKDOWN = /\.(md|markdown)$/i;

/** One-shot fallback for browsers without the File System Access API. */
export async function collectSnapshotFiles(
  files: FileList | File[],
): Promise<{ files: SnapshotFile[]; failures: SnapshotReadFailure[] }> {
  const picked = Array.from(files).filter((file) => MARKDOWN.test(file.name));
  const results: SnapshotFile[] = [];
  const failures: SnapshotReadFailure[] = [];
  for (const file of picked) {
    const path =
      (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name;
    try {
      results.push({ path, text: await file.text(), mtime: file.lastModified, size: file.size });
    } catch (error) {
      failures.push({ path, message: error instanceof Error ? error.message : String(error) });
    }
  }
  return { files: results, failures };
}
