import type { ParseIssue } from '../domain/types';
import type { Fence } from './tokenize';

export interface RawJsonBlock {
  startLine: number;
  contentStart: number;
  contentEnd: number;
  data: unknown;
}

/** P1: fenced ```json blocks feed structured extensions. */
export function parseJsonFences(
  lines: string[],
  fences: Fence[],
): { extensions: Record<string, unknown>; blocks: RawJsonBlock[]; issues: ParseIssue[] } {
  const extensions: Record<string, unknown> = {};
  const blocks: RawJsonBlock[] = [];
  const issues: ParseIssue[] = [];

  for (const fence of fences) {
    if (!fence.info.startsWith('json')) continue;
    const contentStart = fence.start + 1;
    const contentEnd = Math.max(contentStart, fence.end - 1);
    try {
      const data: unknown = JSON.parse(lines.slice(contentStart, contentEnd).join('\n'));
      blocks.push({ startLine: fence.start, contentStart, contentEnd, data });
      if (data && typeof data === 'object' && !Array.isArray(data)) {
        for (const key of Object.keys(data)) {
          if (key in extensions) {
            issues.push({
              severity: 'warning',
              line: fence.start + 1,
              message: `JSON 扩展键冲突：${key}，后者覆盖前者`,
              code: 'json_key_conflict',
            });
          }
          extensions[key] = (data as Record<string, unknown>)[key];
        }
      }
    } catch (error) {
      issues.push({
        severity: 'error',
        line: fence.start + 1,
        message: `JSON 扩展解析失败：${error instanceof Error ? error.message : String(error)}`,
        code: 'json_invalid',
      });
    }
  }

  return { extensions, blocks, issues };
}
