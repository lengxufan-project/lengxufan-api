import { openDB, type DBSchema, type IDBPDatabase } from 'idb';
import type {
  DocumentRecord,
  EntityRecord,
  MountRecord,
  ParseErrorRecord,
  Relation,
  WriteJournalEntry,
} from '../domain/types';

interface WorkbenchDB extends DBSchema {
  mounts: { key: string; value: MountRecord };
  documents: {
    key: string;
    value: DocumentRecord;
    indexes: { 'by-mount': string; 'by-mount-path': [string, string] };
  };
  characters: { key: string; value: EntityRecord; indexes: { 'by-mount': string } };
  factions: { key: string; value: EntityRecord; indexes: { 'by-mount': string } };
  parse_errors: {
    key: string;
    value: ParseErrorRecord;
    indexes: { 'by-mount': string; 'by-document': string };
  };
  relations: {
    key: string;
    value: Relation;
    indexes: { 'by-mount': string; 'by-source': string };
  };
  write_journal: {
    key: string;
    value: WriteJournalEntry;
    indexes: { 'by-mount': string };
  };
}

let connection: Promise<IDBPDatabase<WorkbenchDB>> | null = null;

export function getDb(): Promise<IDBPDatabase<WorkbenchDB>> {
  if (connection) return connection;
  connection = openDB<WorkbenchDB>('genesis-workbench', 3, {
    upgrade(db, oldVersion) {
      if (oldVersion < 1) {
        db.createObjectStore('mounts', { keyPath: 'id' });
        const documents = db.createObjectStore('documents', { keyPath: 'id' });
        documents.createIndex('by-mount', 'mountId');
        documents.createIndex('by-mount-path', ['mountId', 'path']);
        for (const name of ['characters', 'factions'] as const) {
          const store = db.createObjectStore(name, { keyPath: 'id' });
          store.createIndex('by-mount', 'mountId');
        }
        const errors = db.createObjectStore('parse_errors', { keyPath: 'id' });
        errors.createIndex('by-mount', 'mountId');
        errors.createIndex('by-document', 'documentId');
      }
      if (oldVersion < 2) {
        const journal = db.createObjectStore('write_journal', { keyPath: 'journalId' });
        journal.createIndex('by-mount', 'mountId');
      }
      // v3 is additive only: v2 data (mounts/documents/entities/errors/journal) stays intact.
      if (oldVersion < 3) {
        const relations = db.createObjectStore('relations', { keyPath: 'id' });
        relations.createIndex('by-mount', 'mountId');
        relations.createIndex('by-source', 'sourceDocId');
      }
    },
  });
  return connection;
}

export type WorkbenchDatabase = IDBPDatabase<WorkbenchDB>;
