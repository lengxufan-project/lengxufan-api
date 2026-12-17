import type {
  DocumentRecord,
  EntityRecord,
  MountRecord,
  ParseErrorRecord,
  Relation,
  WriteJournalEntry,
} from '../domain/types';

export interface ApplySyncInput {
  mountId: string;
  documents: DocumentRecord[];
  entities: EntityRecord[];
  removedDocumentIds: string[];
  errors: ParseErrorRecord[];
  replaceErrorDocIds: string[];
  /** Edge rows produced by this batch; targets stay unresolved until read time. */
  relations: Relation[];
  /** Source docs whose stored edges must be replaced (parsed or failed). */
  replaceRelationSourceIds: string[];
  /** Full syncs recompute cross-file conflicts; partial writes keep the adjudication queue. */
  clearConflicts?: boolean;
}

/** Storage contract used by services and hooks. Views never touch IndexedDB directly. */
export interface StorageAdapter {
  listMounts(): Promise<MountRecord[]>;
  getMount(id: string): Promise<MountRecord | undefined>;
  saveMount(mount: MountRecord): Promise<void>;
  listDocuments(mountId: string): Promise<DocumentRecord[]>;
  getDocument(id: string): Promise<DocumentRecord | undefined>;
  getCharacters(mountId?: string): Promise<EntityRecord[]>;
  getFactions(mountId?: string): Promise<EntityRecord[]>;
  getEntities(mountId?: string): Promise<EntityRecord[]>;
  upsert(entity: EntityRecord): Promise<void>;
  getRelations(mountId?: string): Promise<Relation[]>;
  listParseErrors(mountId?: string): Promise<ParseErrorRecord[]>;
  applySync(input: ApplySyncInput): Promise<void>;
  journalWrite(entry: WriteJournalEntry): Promise<void>;
  listJournal(mountId: string, limit?: number): Promise<WriteJournalEntry[]>;
  markJournalRestored(journalId: string): Promise<void>;
}

/**
 * Reserved for the Tauri stage. A future `SqliteAdapter` implements the same
 * StorageAdapter interface and swaps in behind `createStorage()`, so services,
 * hooks and views stay unchanged.
 */
export interface SqliteDriver {
  execute(sql: string, params?: unknown[]): Promise<unknown>;
  select<T>(sql: string, params?: unknown[]): Promise<T[]>;
}

export interface SqliteAdapter extends StorageAdapter {
  readonly driver: SqliteDriver;
  close(): Promise<void>;
}
