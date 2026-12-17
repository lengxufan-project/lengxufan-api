import MarkdownIt from 'markdown-it';
import type { ParseIssue } from '../domain/types';

const md = new MarkdownIt({ html: false });
const NO_SPACE_HEADING = /^(#{1,6})([^#\s].*)$/;

export interface Heading {
  line: number;
  level: number;
  label: string;
}

export interface Fence {
  start: number;
  end: number;
  info: string;
}

export interface StructureReport {
  headings: Heading[];
  fences: Fence[];
  issues: ParseIssue[];
}

/** Missing-space headings are normalized only for tokenization; raw lines stay untouched. */
export function normalizeForTokens(lines: string[]): string {
  return lines.map((line) => line.replace(NO_SPACE_HEADING, '$1 $2')).join('\n');
}

function collectHeadings(tokens: ReturnType<MarkdownIt['parse']>, minLine: number): Heading[] {
  const out: Heading[] = [];
  tokens.forEach((token, index) => {
    if (token.type !== 'heading_open') return;
    const line = token.map?.[0] ?? 0;
    if (line <= minLine) return;
    const inline = tokens[index + 1];
    out.push({
      line,
      level: Number(token.tag.slice(1)),
      label: inline?.type === 'inline' ? inline.content.trim() : '',
    });
  });
  return out;
}

/** Trims blank boundary lines inside a raw line range. */
export function trimBlank(lines: string[], start: number, end: number): [number, number] {
  let s = start;
  let e = end;
  while (s < e && !lines[s].trim()) s += 1;
  while (e > s && !lines[e - 1].trim()) e -= 1;
  return [s, e];
}

function collectFences(tokens: ReturnType<MarkdownIt['parse']>, lines: string[], minLine: number, issues: ParseIssue[]): Fence[] {
  const fences: Fence[] = [];
  for (const token of tokens) {
    if (token.type !== 'fence') continue;
    const start = token.map?.[0] ?? 0;
    if (start <= minLine) continue;
    const end = token.map?.[1] ?? lines.length;
    fences.push({ start, end, info: token.info.trim().toLowerCase() });
    if (end <= start + 1 || !/^\s*(```|~~~)/.test(lines[end - 1] ?? '')) {
      issues.push({ severity: 'warning', line: start + 1, message: '代码块未正确闭合', code: 'fence_unclosed' });
    }
  }
  return fences;
}

function addHeadingIssues(lines: string[], headings: Heading[], fences: Fence[], minLine: number, issues: ParseIssue[]): void {
  const codeLines = new Set<number>();
  for (const fence of fences) {
    for (let line = fence.start; line < fence.end; line += 1) codeLines.add(line);
  }
  lines.forEach((line, lineIndex) => {
    if (lineIndex <= minLine || codeLines.has(lineIndex)) return;
    if (NO_SPACE_HEADING.test(line)) {
      issues.push({
        severity: 'info',
        line: lineIndex + 1,
        message: '标题缺少空格，已按标题容错识别',
        code: 'heading_missing_space',
      });
    }
  });
  for (let i = 1; i < headings.length; i += 1) {
    const prev = headings[i - 1];
    const curr = headings[i];
    if (curr.level > prev.level + 1) {
      issues.push({
        severity: 'info',
        line: curr.line + 1,
        message: `标题层级跳跃：H${prev.level} → H${curr.level}`,
        code: 'heading_level_jump',
      });
    }
  }
  const extraH1 = headings.filter((heading) => heading.level === 1).slice(1);
  if (extraH1.length) {
    issues.push({
      severity: 'warning',
      line: extraH1[0].line + 1,
      message: '存在多个一级标题，仅第一个用于实体名',
      code: 'multiple_h1',
    });
  }
}

export function scanDocument(lines: string[], frontmatterEndLine: number): StructureReport {
  const issues: ParseIssue[] = [];
  const tokens = md.parse(normalizeForTokens(lines), {});
  const headings = collectHeadings(tokens, frontmatterEndLine);
  const fences = collectFences(tokens, lines, frontmatterEndLine, issues);
  addHeadingIssues(lines, headings, fences, frontmatterEndLine, issues);
  return { headings, fences, issues };
}
