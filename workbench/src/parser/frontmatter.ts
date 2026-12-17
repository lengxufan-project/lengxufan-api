import { parse as parseYaml } from 'yaml';
import type { ParseIssue } from '../domain/types';

export interface FrontmatterResult {
  data: Record<string, unknown>;
  /** 0-based closing delimiter line; -1 when no frontmatter exists. */
  endLine: number;
  issues: ParseIssue[];
}

/** P0: YAML frontmatter has the highest authority for identity fields. */
export function extractFrontmatter(lines: string[]): FrontmatterResult {
  if ((lines[0] ?? '').trim() !== '---') return { data: {}, endLine: -1, issues: [] };
  let closing = -1;
  for (let index = 1; index < lines.length; index += 1) {
    const trimmed = lines[index].trim();
    if (trimmed === '---' || trimmed === '...') {
      closing = index;
      break;
    }
  }
  if (closing < 0) {
    return {
      data: {},
      endLine: -1,
      issues: [{ severity: 'warning', line: 1, message: 'frontmatter 缺少结束分隔符', code: 'frontmatter_unclosed' }],
    };
  }
  const source = lines.slice(1, closing).join('\n');
  if (!source.trim()) return { data: {}, endLine: closing, issues: [] };
  try {
    const parsed: unknown = parseYaml(source);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return {
        data: {},
        endLine: closing,
        issues: [{ severity: 'error', line: 1, message: 'frontmatter 不是键值对象', code: 'frontmatter_invalid' }],
      };
    }
    return { data: parsed as Record<string, unknown>, endLine: closing, issues: [] };
  } catch (error) {
    return {
      data: {},
      endLine: closing,
      issues: [
        {
          severity: 'error',
          line: 1,
          message: `frontmatter 解析失败：${error instanceof Error ? error.message : String(error)}`,
          code: 'frontmatter_invalid',
        },
      ],
    };
  }
}
