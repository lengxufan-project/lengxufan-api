import type { AttributeNode, ExtensionBlock, ParseIssue, ParsedDocument, WriteAnchor } from '../domain/types';
import { makeAnchor, type LineIndex } from './anchors';
import { trimBlank, type Fence, type Heading } from './tokenize';
import type { RawJsonBlock } from './extensionBlocks';

export interface AnchorContext {
  path: string;
  hash: string;
  name: string;
  index: LineIndex;
}

/** P2: `## key` headings become attributes; each value range is line-anchored. */
export function buildAttributes(
  ctx: AnchorContext,
  lines: string[],
  headings: Heading[],
  fences: Fence[],
): { attributes: AttributeNode[]; issues: ParseIssue[] } {
  const boundaryLines = [
    ...headings.filter((heading) => heading.level <= 2).map((heading) => heading.line),
    ...fences.map((fence) => fence.start),
  ];
  const attributes: AttributeNode[] = [];
  const occurrences = new Map<string, number>();
  const issues: ParseIssue[] = [];

  for (const heading of headings) {
    if (heading.level !== 2) continue;
    const boundary =
      boundaryLines.filter((line) => line > heading.line).sort((a, b) => a - b)[0] ?? lines.length;
    const [valueStart, valueEnd] = trimBlank(lines, heading.line + 1, boundary);
    const occurrence = occurrences.get(heading.label) ?? 0;
    occurrences.set(heading.label, occurrence + 1);
    if (occurrence > 0) {
      issues.push({
        severity: 'warning',
        line: heading.line + 1,
        message: `属性重复：${heading.label}`,
        code: 'attribute_duplicate',
      });
    }
    attributes.push({
      key: heading.label,
      headingLevel: heading.level,
      headingLine: heading.line,
      valueStart,
      valueEnd,
      // Display values drop the CR of CRLF files; raw line ranges keep it for byte-exact writes.
      value: lines.slice(valueStart, valueEnd).map((line) => line.replace(/\r$/, '')).join('\n'),
      anchor: makeAnchor({
        filePath: ctx.path,
        baseHash: ctx.hash,
        headingPath: [ctx.name, heading.label],
        nodeKind: 'keyLine',
        occurrence,
        startLine: valueStart,
        endLine: valueEnd,
        index: ctx.index,
      }),
    });
  }

  return { attributes, issues };
}

export function buildExtensionBlocks(ctx: AnchorContext, blocks: RawJsonBlock[]): ExtensionBlock[] {
  return blocks.map((block, blockIndex) => ({
    blockIndex,
    startLine: block.startLine,
    contentStart: block.contentStart,
    contentEnd: block.contentEnd,
    data: block.data,
    anchor: makeAnchor({
      filePath: ctx.path,
      baseHash: ctx.hash,
      headingPath: [ctx.name, 'json'],
      nodeKind: 'jsonBlock',
      occurrence: blockIndex,
      startLine: block.contentStart,
      endLine: block.contentEnd,
      index: ctx.index,
    }),
  }));
}

export function buildNameAnchor(
  ctx: AnchorContext,
  identity: Pick<ParsedDocument, 'name' | 'nameSource'>,
  nameHeading: Heading | null,
  frontmatterEndLine: number,
  extensionBlocks: ExtensionBlock[],
): WriteAnchor {
  if (identity.nameSource === 'heading' && nameHeading) {
    return makeAnchor({
      filePath: ctx.path,
      baseHash: ctx.hash,
      headingPath: [identity.name],
      nodeKind: 'headingLine',
      occurrence: 0,
      startLine: nameHeading.line,
      endLine: nameHeading.line + 1,
      index: ctx.index,
    });
  }
  if (identity.nameSource === 'frontmatter' && frontmatterEndLine >= 0) {
    return makeAnchor({
      filePath: ctx.path,
      baseHash: ctx.hash,
      headingPath: ['frontmatter'],
      nodeKind: 'frontmatter',
      occurrence: 0,
      startLine: 0,
      endLine: frontmatterEndLine + 1,
      index: ctx.index,
    });
  }
  if (identity.nameSource === 'json' && extensionBlocks[0]) return extensionBlocks[0].anchor;
  return makeAnchor({
    filePath: ctx.path,
    baseHash: ctx.hash,
    headingPath: [identity.name],
    nodeKind: 'headingLine',
    occurrence: 0,
    startLine: 0,
    endLine: 1,
    index: ctx.index,
  });
}
