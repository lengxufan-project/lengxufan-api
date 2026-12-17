import type { ParseIssue, RawRelation } from '../domain/types';

const TARGET_KEYS = ['target', 'to', 'name'] as const;
const TYPE_KEYS = ['type', 'kind'] as const;
const DEFAULT_TYPE = 'related';

function issue(line: number | null, message: string, code: string): ParseIssue {
  return { severity: 'warning', line, message, code };
}

function readString(source: Record<string, unknown>, keys: readonly string[]): string | null {
  for (const key of keys) {
    const value = source[key];
    if (typeof value === 'string' && value.trim()) return value.trim();
  }
  return null;
}

/** Accepts one relations item; invalid shapes return null and leave an issue behind. */
function parseItem(item: unknown, index: number, line: number | null): { edge?: RawRelation; issue?: ParseIssue } {
  if (typeof item === 'string') {
    const targetName = item.trim();
    if (!targetName) return { issue: issue(line, `relations[${index}] 目标为空，已跳过`, 'relation_invalid_target') };
    return { edge: { targetName, type: DEFAULT_TYPE } };
  }
  if (!item || typeof item !== 'object' || Array.isArray(item)) {
    return { issue: issue(line, `relations[${index}] 不是对象或字符串，已跳过`, 'relation_invalid_item') };
  }
  const source = item as Record<string, unknown>;
  const targetName = readString(source, TARGET_KEYS);
  if (!targetName) {
    return { issue: issue(line, `relations[${index}] 缺少 target/to/name，已跳过`, 'relation_invalid_target') };
  }
  const rawType = TYPE_KEYS.map((key) => source[key]).find((value) => value !== undefined);
  if (rawType !== undefined && typeof rawType !== 'string') {
    return { issue: issue(line, `relations[${index}] type/kind 不是字符串，已跳过`, 'relation_invalid_type') };
  }
  const type = typeof rawType === 'string' && rawType.trim() ? rawType.trim() : DEFAULT_TYPE;
  return { edge: { targetName, type } };
}

/**
 * P1 extractor: reads the JSON code-block `relations` field only.
 * Bad items are skipped with issues, never surfaced as a document-level failure.
 * `at` on an item is tolerated but not persisted (Relation.at is the record time).
 */
export function extractRelations(
  value: unknown,
  line: number | null,
): { relations: RawRelation[]; issues: ParseIssue[] } {
  if (value === undefined || value === null) return { relations: [], issues: [] };
  if (!Array.isArray(value)) {
    return {
      relations: [],
      issues: [issue(line, 'relations 不是数组，已忽略', 'relations_invalid_shape')],
    };
  }

  const relations: RawRelation[] = [];
  const issues: ParseIssue[] = [];
  const seen = new Set<string>();
  value.forEach((item, index) => {
    const parsed = parseItem(item, index, line);
    if (parsed.issue) issues.push(parsed.issue);
    if (!parsed.edge) return;
    const key = `${parsed.edge.type}\u0000${parsed.edge.targetName}`;
    if (seen.has(key)) return;
    seen.add(key);
    relations.push(parsed.edge);
  });
  return { relations, issues };
}
