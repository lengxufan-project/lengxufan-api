// Frozen contracts from docs/WORKBENCH_ARCH.md chapter 8. No implementation here.

export type SyncPhase =
  | 'idle'
  | 'scanning'
  | 'diffing'
  | 'parsing'
  | 'committing'
  | 'reconciling'
  | 'paused'
  | 'error';

export type SyncTrigger = 'startup' | 'watch' | 'poll' | 'manual' | 'retry' | 'remount';

export interface SyncProgress {
  scanned: number;
  totalKnown: number | null;
  changed: number;
  parsed: number;
  committed: number;
  errors: number;
}

export interface SyncState {
  libraryId: string;
  phase: SyncPhase;
  runId: string | null;
  progress: SyncProgress;
  startedAt: string | null;
  lastError?: { code: string; message: string };
}

export type SyncEvent =
  | { type: 'sync/started'; runId: string; trigger: SyncTrigger; at: string }
  | { type: 'sync/phase'; runId: string; phase: SyncPhase; at: string }
  | { type: 'sync/progress'; runId: string; progress: SyncProgress }
  | { type: 'sync/fileSettled'; runId: string; path: string; status: 'parsed' | 'skipped' | 'failed' | 'deleted'; contentHash?: string; errorIds?: string[] }
  | { type: 'sync/committed'; runId: string; counts: { entities: number; factions: number; relations: number; errors: number } }
  | { type: 'sync/aborted'; runId: string; reason: 'superseded' | 'user' | 'fatal' }
  | { type: 'sync/failed'; runId: string; error: unknown }
  | { type: 'sync/idle'; libraryId: string; at: string };
