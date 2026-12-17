export type RuntimeTarget = 'tauri' | 'electron' | 'web-fsa' | 'web-snapshot' | 'mobile';

/** Single source of truth for every read/write entry in the UI. */
export interface AdapterCapabilities {
  target: RuntimeTarget;
  folderPick: 'native' | 'unsupported';
  recursiveRead: boolean;
  /** No real change-event API exists in the browser stage, so this stays 'none'. */
  silentWatch: 'native' | 'polling' | 'none';
  writeBack: 'native' | 'permission-regrant' | 'none';
  persistentHandle: boolean;
  atomicReplace: boolean;
  maxFileBytes: number;
}
