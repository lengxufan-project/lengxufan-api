// Shared domain contracts. UI, parser, storage and fs layers all speak these types only.

export type EntityKind = 'character' | 'faction';

export interface ParseIssue {
  severity: 'error' | 'warning' | 'info';
  /** 1-based line for display; null for file-level failures. */
  line: number | null;
  message: string;
  code?: string;
}

/** Anchors are built against the original bytes; write-back verifies hash + snippet. */
export interface WriteAnchor {
  filePath: string;
  baseHash: string;
  headingPath: string[];
  nodeKind: 'keyLine' | 'jsonBlock' | 'frontmatter' | 'headingLine' | 'relationLine';
  occurrence: number;
  startOffset: number;
  endOffset: number;
  rawSnippet: string;
}

export interface AttributeNode {
  key: string;
  headingLevel: number;
  /** 0-based line of the `##` heading. */
  headingLine: number;
  /** 0-based, inclusive raw value start (line right after heading). */
  valueStart: number;
  /** 0-based, exclusive raw value end (next structural line or EOF). */
  valueEnd: number;
  value: string;
  anchor: WriteAnchor;
}

export interface ExtensionBlock {
  blockIndex: number;
  startLine: number;
  contentStart: number;
  contentEnd: number;
  data: unknown;
  anchor: WriteAnchor;
}

export type ValueSource = 'frontmatter' | 'json' | 'heading' | 'heuristic';

export interface FactionMembership {
  faction: string;
  role: string | null;
}

export interface ConflictTarget {
  target: string;
  reason: string;
}

/** Values extracted from the four-dimension extension (P0/P1/P2 hierarchy). */
export interface DocumentDimensions {
  /** -100..100; labels map to a fixed interval midpoint. */
  moralSpectrum: number | null;
  race: string | null;
  factionMembership: FactionMembership | null;
  conflictTargets: ConflictTarget[];
  coalition: string | null;
}

export interface ParsedDocument {
  path: string;
  name: string;
  nameSource: ValueSource;
  entityKey: string;
  kind: EntityKind;
  nameLine: number;
  nameLevel: number;
  nameAnchor: WriteAnchor;
  attributes: AttributeNode[];
  extensions: Record<string, unknown>;
  frontmatter: Record<string, unknown>;
  extensionBlocks: ExtensionBlock[];
  relations: RawRelation[];
  dimensions: DocumentDimensions;
  issues: ParseIssue[];
  hash: string;
  mtime: number;
  size: number;
  lineCount: number;
}

export interface DocumentRecord {
  id: string;
  mountId: string;
  path: string;
  /** UTF-8 text with BOM stripped; EOL kept byte-for-byte. */
  text: string;
  bom: 'none' | 'utf8';
  eol: 'lf' | 'crlf' | 'mixed';
  encoding: 'utf-8' | 'unknown';
  mtime: number;
  size: number;
  hash: string;
  parsed: ParsedDocument;
  parsedAt: number;
}

export interface EntityRecord {
  id: string;
  mountId: string;
  documentId: string;
  path: string;
  entityKey: string;
  name: string;
  kind: EntityKind;
  source: ValueSource;
  attributes: Record<string, string | number | boolean | string[]>;
  extensions: Record<string, unknown>;
  moralSpectrum: number | null;
  race: string | null;
  factionMembership: FactionMembership | null;
  conflictTargets: ConflictTarget[];
  coalition: string | null;
  updatedAt: number;
}

export interface MountRecord {
  id: string;
  name: string;
  kind: 'fsa' | 'snapshot';
  handle?: FileSystemDirectoryHandle;
  createdAt: number;
  lastSyncAt?: number;
  fileCount: number;
}

export interface ParseErrorRecord {
  id: string;
  mountId: string;
  documentId: string;
  path: string;
  line: number | null;
  message: string;
  code: string;
  severity: 'error' | 'warning' | 'info';
  at: number;
}

export interface WriteJournalEntry {
  journalId: string;
  mountId: string;
  filePath: string;
  beforeContent: string;
  beforeHash: string;
  afterHash: string;
  createdAt: number;
  restoredAt?: number;
}

/** Raw edge extracted from a P1 JSON `relations` item, before mount identity is known. */
export interface RawRelation {
  targetName: string;
  type: string;
}

/** Frozen contract for the React Flow stage. `targetEntityKey` is null until the target is mounted. */
export interface Relation {
  id: string;
  mountId: string;
  sourceDocId: string;
  sourceEntityKey: string;
  targetName: string;
  targetEntityKey: string | null;
  type: string;
  /** Why the conflict exists; required for `conflict` edges, null otherwise. */
  reason: string | null;
  sourceType: EntityKind;
  /** `unknown` at write time; resolved to entity/coalition on read. */
  targetType: 'entity' | 'coalition' | 'unknown';
  /** Record time; a JSON `at` value is accepted but not persisted. */
  at: number;
}

export type SyncPhase = 'idle' | 'scanning' | 'parsing' | 'saving' | 'synced' | 'error';

export interface WorkbenchStatus {
  phase: SyncPhase;
  processed?: number;
  total?: number;
  fileCount?: number;
  at?: number;
  message?: string;
}

export interface SyncSummary {
  fileCount: number;
  parsedCount: number;
  unchangedCount: number;
  errorCount: number;
  at: number;
}
