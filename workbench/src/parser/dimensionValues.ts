import type { AttributeNode, ConflictTarget, FactionMembership, ParseIssue } from '../domain/types';

/** Labels map to an interval; the stored score is the interval midpoint. */
const MORAL_LABELS: Record<string, [number, number]> = {
  守序善良: [60, 100],
  善良: [40, 100],
  中立善良: [20, 60],
  守序: [20, 100],
  中立: [-20, 20],
  绝对中立: [-20, 20],
  混乱: [-60, -20],
  邪恶: [-100, -40],
  混乱邪恶: [-100, -60],
};

export const MORAL_KEYS = ['moral_spectrum', 'moral'];
export const RACE_KEYS = ['race', 'species'];
export const MEMBERSHIP_KEYS = ['faction', 'affiliation'];
export const COALITION_KEYS = ['coalition', '阵营'];

type Json = Record<string, unknown>;

export function isRecord(value: unknown): value is Json {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function asText(value: unknown): string | null {
  if (typeof value !== 'string') return null;
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

export function pick(source: Json, keys: string[]): unknown {
  for (const key of keys) {
    if (Object.prototype.hasOwnProperty.call(source, key) && source[key] !== undefined && source[key] !== null) {
      return source[key];
    }
  }
  return undefined;
}

export function findAttribute(attributes: AttributeNode[], keys: string[]): AttributeNode | null {
  return attributes.find((item) => keys.includes(item.key.trim())) ?? null;
}

export function moralScore(value: unknown): { score: number | null; issue: Omit<ParseIssue, 'line'> | null } {
  if (typeof value === 'number' && Number.isFinite(value)) {
    const score = Math.round(value);
    if (score < -100 || score > 100) {
      return {
        score: Math.max(-100, Math.min(100, score)),
        issue: { severity: 'warning', message: `道德光谱越界 ${score}，已收敛到 ±100`, code: 'moral_clamped' },
      };
    }
    return { score, issue: null };
  }
  if (typeof value === 'string') {
    const text = value.trim();
    if (/^[+-]?\d+(\.\d+)?$/.test(text)) return moralScore(Number(text));
    const range = MORAL_LABELS[text];
    if (range) return { score: Math.round((range[0] + range[1]) / 2), issue: null };
  }
  return {
    score: null,
    issue: { severity: 'warning', message: `道德光谱无法识别：${String(value)}`, code: 'moral_invalid' },
  };
}

export function membership(value: unknown): FactionMembership | null {
  if (typeof value === 'string') {
    const faction = asText(value);
    return faction ? { faction, role: null } : null;
  }
  if (isRecord(value)) {
    const faction = asText(value.faction);
    if (!faction) return null;
    return { faction, role: asText(value.role) };
  }
  return null;
}

export function conflictTargets(raw: unknown, line: number | null): { targets: ConflictTarget[]; issues: ParseIssue[] } {
  if (raw === undefined) return { targets: [], issues: [] };
  if (!Array.isArray(raw)) {
    return {
      targets: [],
      issues: [{ severity: 'warning', line, message: 'conflicts 不是数组，已忽略', code: 'conflicts_invalid_shape' }],
    };
  }
  const targets: ConflictTarget[] = [];
  const issues: ParseIssue[] = [];
  for (const item of raw) {
    if (!isRecord(item)) {
      issues.push({ severity: 'warning', line, message: '冲突项不是对象，已跳过', code: 'conflict_invalid_target' });
      continue;
    }
    const target = asText(item.target);
    if (!target) {
      issues.push({ severity: 'warning', line, message: '冲突项缺少 target，已跳过', code: 'conflict_invalid_target' });
      continue;
    }
    const reason = asText(item.reason);
    if (!reason) {
      issues.push({ severity: 'warning', line, message: `冲突目标 ${target} 缺少 reason，已跳过`, code: 'conflict_invalid_reason' });
      continue;
    }
    if (!targets.some((entry) => entry.target === target && entry.reason === reason)) targets.push({ target, reason });
  }
  return { targets, issues };
}
