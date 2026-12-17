import type { DocumentRecord, EntityRecord, ParseErrorRecord, ParsedDocument, Relation } from '../domain/types';
import type { ParseFailure } from '../parser/protocol';
import { documentId, type DocumentMeta } from './syncShared';
import { buildDocumentRelations } from './relationBuild';

const RESERVED = new Set(['name', 'id', 'type', 'relations']);

function isAttributeValue(value: unknown): value is string | number | boolean | string[] {
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return true;
  return Array.isArray(value) && value.every((item) => typeof item === 'string');
}

/** P2 heading values, then P1 JSON, then P0 frontmatter: higher layers overwrite. */
export function effectiveAttributes(parsed: ParsedDocument) {
  const attributes: Record<string, string | number | boolean | string[]> = {};
  for (const attr of parsed.attributes) attributes[attr.key] = attr.value;
  for (const [key, value] of Object.entries(parsed.extensions)) {
    if (!RESERVED.has(key) && isAttributeValue(value)) attributes[key] = value;
  }
  for (const [key, value] of Object.entries(parsed.frontmatter)) {
    if (!RESERVED.has(key) && isAttributeValue(value)) attributes[key] = value;
  }
  return attributes;
}

export function toEntityRecord(mountId: string, doc: DocumentRecord): EntityRecord {
  return {
    id: doc.id,
    mountId,
    documentId: doc.id,
    path: doc.path,
    entityKey: doc.parsed.entityKey,
    name: doc.parsed.name,
    kind: doc.parsed.kind,
    source: doc.parsed.nameSource,
    attributes: effectiveAttributes(doc.parsed),
    extensions: doc.parsed.extensions,
    moralSpectrum: doc.parsed.dimensions.moralSpectrum,
    race: doc.parsed.dimensions.race,
    factionMembership: doc.parsed.dimensions.factionMembership,
    conflictTargets: doc.parsed.dimensions.conflictTargets,
    coalition: doc.parsed.dimensions.coalition,
    updatedAt: doc.parsedAt,
  };
}

export interface SyncBundle {
  documents: DocumentRecord[];
  entities: EntityRecord[];
  relations: Relation[];
  errors: ParseErrorRecord[];
  replaceDocIds: string[];
  /** Docs whose edges must be replaced (parsed or failed); removals are handled separately. */
  relationSourceIds: string[];
}

/** Converts worker results into storage records. Failed files are recorded, never dropped. */
export function buildSyncBundle(args: {
  mountId: string;
  results: ParsedDocument[];
  textByPath: Map<string, string>;
  metaByPath: Map<string, DocumentMeta>;
  failures: ParseFailure[];
  now: number;
}): SyncBundle {
  const documents: DocumentRecord[] = args.results.map((parsed) => {
    const meta = args.metaByPath.get(parsed.path) ?? { bom: 'none', eol: 'lf', encoding: 'utf-8' };
    return {
      id: documentId(args.mountId, parsed.path),
      mountId: args.mountId,
      path: parsed.path,
      text: args.textByPath.get(parsed.path) ?? '',
      ...meta,
      mtime: parsed.mtime,
      size: parsed.size,
      hash: parsed.hash,
      parsed,
      parsedAt: args.now,
    };
  });

  const errors: ParseErrorRecord[] = [];
  const replaceDocIds = new Set<string>();
  const relationSourceIds = new Set<string>();
  const relations: Relation[] = [];
  for (const doc of documents) {
    replaceDocIds.add(doc.id);
    relationSourceIds.add(doc.id);
    relations.push(
      ...buildDocumentRelations({
        docId: doc.id,
        mountId: args.mountId,
        sourceEntityKey: doc.parsed.entityKey,
        parsed: doc.parsed,
        now: args.now,
      }),
    );
    doc.parsed.issues.forEach((issue, index) => {
      errors.push({
        id: `${doc.id}::issue-${index}`,
        mountId: args.mountId,
        documentId: doc.id,
        path: doc.path,
        line: issue.line,
        message: issue.message,
        code: issue.code ?? 'parse_issue',
        severity: issue.severity,
        at: args.now,
      });
    });
  }
  args.failures.forEach((failure, index) => {
    const docId = documentId(args.mountId, failure.path);
    replaceDocIds.add(docId);
    relationSourceIds.add(docId);
    errors.push({
      id: `${docId}::failure-${index}`,
      mountId: args.mountId,
      documentId: docId,
      path: failure.path,
      line: failure.line,
      message: failure.message,
      code: 'file_failed',
      severity: 'error',
      at: args.now,
    });
  });

  return {
    documents,
    entities: documents.map((doc) => toEntityRecord(args.mountId, doc)),
    relations,
    errors,
    replaceDocIds: [...replaceDocIds],
    relationSourceIds: [...relationSourceIds],
  };
}
