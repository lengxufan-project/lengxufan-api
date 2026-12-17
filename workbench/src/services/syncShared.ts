import type { ParseErrorRecord, SyncPhase } from '../domain/types';

export type ProgressFn = (phase: SyncPhase, processed?: number, total?: number) => void;

export interface DocumentMeta {
  bom: 'none' | 'utf8';
  eol: 'lf' | 'crlf' | 'mixed';
  encoding: 'utf-8' | 'unknown';
}

export function documentId(mountId: string, path: string): string {
  return `${mountId}::${path}`;
}

/** Cross-file duplicates are reported for adjudication, never auto-merged. */
export function detectNameConflicts(
  mountId: string,
  entries: Array<{ path: string; name: string }>,
  now: number,
): ParseErrorRecord[] {
  const byName = new Map<string, string[]>();
  for (const entry of entries) {
    const paths = byName.get(entry.name) ?? [];
    if (!paths.includes(entry.path)) paths.push(entry.path);
    byName.set(entry.name, paths);
  }
  const errors: ParseErrorRecord[] = [];
  for (const [name, paths] of byName) {
    if (paths.length < 2) continue;
    errors.push({
      id: `${mountId}::conflict-${name}`,
      mountId,
      documentId: '',
      path: paths.join(' | '),
      line: null,
      message: `实体重名「${name}」出现在 ${paths.length} 个文件，待裁决，未自动合并`,
      code: 'entity_name_conflict',
      severity: 'error',
      at: now,
    });
  }
  return errors;
}
