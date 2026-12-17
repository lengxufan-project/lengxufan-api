import type { WorkbenchDatabase } from './db';
import { applySyncToDb } from './applySync';
import type { ApplySyncInput, StorageAdapter } from './adapters';
import { getDb } from './db';
import { resolveRelationTargets } from './relationResolve';
import type {
  DocumentRecord,
  EntityRecord,
  MountRecord,
  ParseErrorRecord,
  Relation,
  WriteJournalEntry,
} from '../domain/types';

/** Old v3 rows lack the four-dimension fields; normalize them at read time. */
function normalizeEntity(entity: EntityRecord): EntityRecord {
  return {
    ...entity,
    moralSpectrum: entity.moralSpectrum ?? null,
    race: entity.race ?? null,
    factionMembership: entity.factionMembership ?? null,
    conflictTargets: entity.conflictTargets ?? [],
    coalition: entity.coalition ?? null,
  };
}

export class IndexedDbRepository implements StorageAdapter {
  constructor(private readonly db: WorkbenchDatabase) {}

  async listMounts(): Promise<MountRecord[]> {
    const mounts = await this.db.getAll('mounts');
    return mounts.sort((a, b) => b.createdAt - a.createdAt);
  }

  async getMount(id: string): Promise<MountRecord | undefined> {
    return this.db.get('mounts', id);
  }

  async saveMount(mount: MountRecord): Promise<void> {
    await this.db.put('mounts', mount);
  }

  async listDocuments(mountId: string): Promise<DocumentRecord[]> {
    const docs = await this.db.getAllFromIndex('documents', 'by-mount', mountId);
    return docs.sort((a, b) => a.path.localeCompare(b.path));
  }

  async getDocument(id: string): Promise<DocumentRecord | undefined> {
    return this.db.get('documents', id);
  }

  async getCharacters(mountId?: string): Promise<EntityRecord[]> {
    const rows = mountId
      ? await this.db.getAllFromIndex('characters', 'by-mount', mountId)
      : await this.db.getAll('characters');
    return rows.map(normalizeEntity).sort((a, b) => a.name.localeCompare(b.name));
  }

  async getFactions(mountId?: string): Promise<EntityRecord[]> {
    const rows = mountId
      ? await this.db.getAllFromIndex('factions', 'by-mount', mountId)
      : await this.db.getAll('factions');
    return rows.map(normalizeEntity).sort((a, b) => a.name.localeCompare(b.name));
  }

  async getEntities(mountId?: string): Promise<EntityRecord[]> {
    return [...(await this.getCharacters(mountId)), ...(await this.getFactions(mountId))];
  }

  async upsert(entity: EntityRecord): Promise<void> {
    const tx = this.db.transaction(['characters', 'factions'], 'readwrite');
    const characters = tx.objectStore('characters');
    const factions = tx.objectStore('factions');
    await characters.delete(entity.id);
    await factions.delete(entity.id);
    if (entity.kind === 'faction') await factions.put(entity);
    else await characters.put(entity);
    await tx.done;
  }

  /** View-layer entry point; targets are resolved by name against mounted entities. */
  async getRelations(mountId?: string): Promise<Relation[]> {
    const rows = mountId
      ? await this.db.getAllFromIndex('relations', 'by-mount', mountId)
      : await this.db.getAll('relations');
    if (mountId) return resolveRelationTargets(rows, await this.getEntities(mountId));
    const mountIds = [...new Set(rows.map((row) => row.mountId))];
    const groups = await Promise.all(
      mountIds.map(async (id) => resolveRelationTargets(rows.filter((row) => row.mountId === id), await this.getEntities(id))),
    );
    return groups.flat();
  }

  async listParseErrors(mountId?: string): Promise<ParseErrorRecord[]> {
    const rows = mountId
      ? await this.db.getAllFromIndex('parse_errors', 'by-mount', mountId)
      : await this.db.getAll('parse_errors');
    return rows.sort((a, b) => b.at - a.at);
  }

  async applySync(input: ApplySyncInput): Promise<void> {
    await applySyncToDb(this.db, input);
  }

  async journalWrite(entry: WriteJournalEntry): Promise<void> {
    await this.db.put('write_journal', entry);
  }

  async listJournal(mountId: string, limit = 20): Promise<WriteJournalEntry[]> {
    const rows = await this.db.getAllFromIndex('write_journal', 'by-mount', mountId);
    return rows.sort((a, b) => b.createdAt - a.createdAt).slice(0, limit);
  }

  async markJournalRestored(journalId: string): Promise<void> {
    const entry = await this.db.get('write_journal', journalId);
    if (entry) await this.db.put('write_journal', { ...entry, restoredAt: Date.now() });
  }
}

let instance: IndexedDbRepository | null = null;

export async function getStorage(): Promise<IndexedDbRepository> {
  if (!instance) instance = new IndexedDbRepository(await getDb());
  return instance;
}
