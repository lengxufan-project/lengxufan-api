import type { DocumentRecord } from '../domain/types';

export interface DraftAttribute {
  key: string;
  value: string;
  headingLine: number;
  headingLevel: number;
  valueStart: number;
  valueEnd: number;
}

export interface DraftExtension {
  blockIndex: number;
  contentStart: number;
  contentEnd: number;
  original: unknown;
  value: unknown;
  text: string;
  error: string | null;
}

export interface Draft {
  name: string;
  nameLine: number;
  nameLevel: number;
  attributes: DraftAttribute[];
  extensions: DraftExtension[];
}

export interface EditPreview {
  label: string;
  start: number;
  end: number;
  before: string;
  after: string;
}

export function draftFromDocument(doc: DocumentRecord): Draft {
  const parsed = doc.parsed;
  return {
    name: parsed.name,
    nameLine: parsed.nameLine,
    nameLevel: parsed.nameLevel,
    attributes: parsed.attributes.map((attr) => ({
      key: attr.key,
      value: attr.value,
      headingLine: attr.headingLine,
      headingLevel: attr.headingLevel,
      valueStart: attr.valueStart,
      valueEnd: attr.valueEnd,
    })),
    extensions: parsed.extensionBlocks.map((block) => ({
      blockIndex: block.blockIndex,
      contentStart: block.contentStart,
      contentEnd: block.contentEnd,
      original: block.data,
      value: block.data,
      text: JSON.stringify(block.data, null, 2),
      error: null,
    })),
  };
}

function detectEol(text: string): string {
  const crlf = (text.match(/\r\n/g) ?? []).length;
  const lf = (text.match(/\n/g) ?? []).length - crlf;
  // Mixed files follow the majority, as specified in the architecture doc.
  return crlf > lf ? '\r\n' : '\n';
}

function contentLines(value: string): string[] {
  const normalized = value.replace(/\r\n/g, '\n').replace(/\n+$/, '');
  return normalized === '' ? [] : normalized.split('\n');
}

function editName(draft: Draft, lines: string[]): { start: number; end: number; replacement: string[]; label: string } | null {
  const original = (lines[draft.nameLine] ?? '').trim();
  const hashes = '#'.repeat(Math.max(1, draft.nameLevel));
  const next = `${hashes} ${draft.name.trim()}`;
  if (original === next) return null;
  if (!draft.name.trim()) throw new Error('实体名不能为空');
  return { start: draft.nameLine, end: draft.nameLine + 1, replacement: [next], label: '实体名' };
}

/**
 * Builds a list of line-range edits. Every edit is anchored to a specific heading or
 * attribute range in the original source; the document body is never regenerated.
 */
export function buildWrite(
  doc: DocumentRecord,
  draft: Draft,
): { text: string; edits: EditPreview[] } {
  const eol = detectEol(doc.text);
  const lines = doc.text.split(eol);
  const raw: Array<{ start: number; end: number; replacement: string[]; label: string }> = [];

  // The heading is not the source of truth when frontmatter/JSON overrides the name.
  if (doc.parsed.nameSource === 'heading') {
    const nameEdit = editName(draft, lines);
    if (nameEdit) raw.push(nameEdit);
  }

  draft.attributes.forEach((attr, index) => {
    const original = doc.parsed.attributes[index];
    if (!original) return;
    if (attr.key.trim() !== original.key) {
      if (!attr.key.trim() || attr.key.includes('\n')) throw new Error('属性名不能为空且不能换行');
      const heading = `${'#'.repeat(attr.headingLevel)} ${attr.key.trim()}`;
      raw.push({ start: attr.headingLine, end: attr.headingLine + 1, replacement: [heading], label: `属性名 · ${original.key}` });
    }
    if (attr.value !== original.value) {
      raw.push({
        start: attr.valueStart,
        end: attr.valueEnd,
        replacement: contentLines(attr.value),
        label: `属性值 · ${attr.key}`,
      });
    }
  });

  draft.extensions.forEach((ext) => {
    if (ext.error) throw new Error(`JSON 扩展格式错误：${ext.error}`);
    const same = JSON.stringify(ext.value) === JSON.stringify(ext.original);
    if (same) return;
    const replacement = JSON.stringify(ext.value, null, 2).split('\n');
    raw.push({ start: ext.contentStart, end: ext.contentEnd, replacement, label: `JSON 扩展 #${ext.blockIndex + 1}` });
  });

  const sorted = raw.slice().sort((a, b) => b.start - a.start);
  for (let i = 1; i < sorted.length; i += 1) {
    if (sorted[i].end > sorted[i - 1].start) throw new Error('写回区间重叠，已拒绝覆盖正文');
  }

  const nextLines = lines.slice();
  const edits: EditPreview[] = [];
  for (const edit of sorted) {
    if (edit.start < 0 || edit.end > nextLines.length || edit.start > edit.end) {
      throw new Error(`写回定位越界：${edit.label}`);
    }
    const before = nextLines.slice(edit.start, edit.end).join('\n');
    nextLines.splice(edit.start, edit.end - edit.start, ...edit.replacement);
    edits.unshift({
      label: edit.label,
      start: edit.start,
      end: edit.end,
      before,
      after: edit.replacement.join('\n'),
    });
  }

  return { text: nextLines.join(eol), edits };
}
