import type { AttributeNode, DocumentDimensions, EntityKind, FactionMembership, ParseIssue } from '../domain/types';
import {
  asText,
  COALITION_KEYS,
  conflictTargets,
  findAttribute,
  MEMBERSHIP_KEYS,
  membership,
  MORAL_KEYS,
  moralScore,
  pick,
  RACE_KEYS,
} from './dimensionValues';

type Json = Record<string, unknown>;

/** Extracts the four extra dimensions within the existing P0 > P1 > P2 priority system. */
export function extractDimensions(args: {
  kind: EntityKind;
  frontmatter: Json;
  extensions: Json;
  attributes: AttributeNode[];
  jsonLine: number | null;
}): { dimensions: DocumentDimensions; issues: ParseIssue[] } {
  const issues: ParseIssue[] = [];

  let moralRaw = pick(args.extensions, MORAL_KEYS);
  let moralLine = args.jsonLine;
  if (moralRaw === undefined) {
    const node = findAttribute(args.attributes, ['道德光谱']);
    moralRaw = node?.value;
    moralLine = node ? node.headingLine + 1 : null;
  }
  let moralSpectrum: number | null = null;
  if (moralRaw !== undefined) {
    const parsed = moralScore(moralRaw);
    moralSpectrum = parsed.score;
    if (parsed.issue) issues.push({ ...parsed.issue, line: moralLine });
  }

  const raceSources = [
    { value: pick(args.frontmatter, ['race']), line: null as number | null },
    { value: pick(args.extensions, RACE_KEYS), line: args.jsonLine },
    { node: findAttribute(args.attributes, ['种族']) },
  ];
  let race: string | null = null;
  for (const source of raceSources) {
    const node = 'node' in source ? source.node : null;
    const value = 'node' in source ? node?.value : source.value;
    const line = 'node' in source ? (node ? node.headingLine + 1 : null) : source.line;
    if (value === undefined || value === null) continue;
    const text = asText(value);
    if (text) {
      race = text;
      break;
    }
    issues.push({ severity: 'warning', line, message: `种族值无效：${String(value)}，尝试下一优先级`, code: 'race_invalid' });
  }

  const membershipSources = [
    { value: pick(args.extensions, MEMBERSHIP_KEYS), line: args.jsonLine },
    { node: findAttribute(args.attributes, ['隶属势力']) },
  ];
  let factionMembership: FactionMembership | null = null;
  for (const source of membershipSources) {
    const node = 'node' in source ? source.node : null;
    const value = 'node' in source ? node?.value : source.value;
    const line = 'node' in source ? (node ? node.headingLine + 1 : null) : source.line;
    if (value === undefined || value === null) continue;
    const parsed = membership(value);
    if (parsed) {
      factionMembership = parsed;
      break;
    }
    issues.push({ severity: 'warning', line, message: '隶属势力格式无效，尝试下一优先级', code: 'membership_invalid' });
  }

  const conflicts = conflictTargets(args.extensions.conflicts, args.jsonLine);

  let coalition: string | null = null;
  if (args.kind === 'faction') {
    const coalitionSources = [
      { value: pick(args.extensions, COALITION_KEYS), line: args.jsonLine },
      { node: findAttribute(args.attributes, ['阵营']) },
    ];
    for (const source of coalitionSources) {
      const node = 'node' in source ? source.node : null;
      const value = 'node' in source ? node?.value : source.value;
      const line = 'node' in source ? (node ? node.headingLine + 1 : null) : source.line;
      if (value === undefined || value === null) continue;
      const text = asText(value);
      if (text) {
        coalition = text;
        break;
      }
      issues.push({ severity: 'warning', line, message: '阵营值无效，尝试下一优先级', code: 'coalition_invalid' });
    }
  }

  return {
    dimensions: { moralSpectrum, race, factionMembership, conflictTargets: conflicts.targets, coalition },
    issues: [...issues, ...conflicts.issues],
  };
}
