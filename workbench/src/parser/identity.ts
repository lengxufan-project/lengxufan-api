import type { EntityKind, ValueSource } from '../domain/types';

export function asText(value: unknown): string | null {
  if (typeof value === 'string' && value.trim()) return value.trim();
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return null;
}

export function slug(path: string): string {
  const base = path.replace(/\.(md|markdown)$/i, '').toLowerCase();
  const key = base.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '');
  return key || 'entity';
}

export function kindFromValue(value: unknown): EntityKind | null {
  if (typeof value !== 'string') return null;
  if (/faction|派系|阵营/i.test(value)) return 'faction';
  if (/character|role|person|npc|角色|人物/i.test(value)) return 'character';
  return null;
}

/** P0 frontmatter > P1 JSON > P2 heading > P3 filename. */
export function resolveIdentity(args: {
  frontmatter: Record<string, unknown>;
  extensions: Record<string, unknown>;
  headingName: string | null;
  path: string;
}): { name: string; nameSource: ValueSource; kind: EntityKind; entityKey: string } {
  const frontName = asText(args.frontmatter.name);
  const jsonName = asText(args.extensions.name);
  const fileName = args.path.split('/').pop()?.replace(/\.(md|markdown)$/i, '') ?? args.path;

  let name: string;
  let nameSource: ValueSource;
  if (frontName) {
    name = frontName;
    nameSource = 'frontmatter';
  } else if (jsonName) {
    name = jsonName;
    nameSource = 'json';
  } else if (args.headingName) {
    name = args.headingName;
    nameSource = 'heading';
  } else {
    name = fileName;
    nameSource = 'heuristic';
  }

  const kind =
    kindFromValue(args.frontmatter.type) ??
    kindFromValue(args.extensions.type) ??
    (/(^|\/)(factions?|派系|阵营)(\/|$)/i.test(args.path) ? 'faction' : 'character');

  const key =
    asText(args.frontmatter.id) ??
    asText(args.extensions.id) ??
    slug(args.path);

  return { name, nameSource, kind, entityKey: key };
}
