// Frozen FileSystemAdapter contract from docs/WORKBENCH_ARCH.md chapter 8.1.
// Web-fsa / snapshot implementations plug in behind this interface; Tauri replaces it later.

import type { AdapterCapabilities } from '../domain/capabilities';
import type { DocumentMeta } from '../services/syncShared';

export interface LibraryRoot {
  libraryId: string;
  mountId: string;
  displayName: string;
  rootPath: string | null;
  target: 'web-fsa' | 'web-snapshot' | 'mobile';
}

export interface ScannedFile {
  path: string;
  mtimeMs: number;
  sizeBytes: number;
}

export interface ReadResult extends ScannedFile {
  text: string;
  contentHash: string;
  meta: DocumentMeta;
}

export interface WritePayload {
  path: string;
  expectedHash: string;
  text: string;
  meta: DocumentMeta;
}

export interface WatcherHandle {
  close(): void;
}

export interface FileSystemAdapter {
  readonly capabilities: AdapterCapabilities;
  openLibrary(persistedRoot: FileSystemDirectoryHandle | null): Promise<LibraryRoot>;
  scanFiles(root: LibraryRoot): AsyncIterable<ScannedFile[]>;
  readFile(root: LibraryRoot, path: string): Promise<ReadResult>;
  writeFile(root: LibraryRoot, payload: WritePayload): Promise<ScannedFile>;
  watch(root: LibraryRoot): Promise<WatcherHandle>;
}
