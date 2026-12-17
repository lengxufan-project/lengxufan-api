import type { WriteAnchor } from '../domain/types';

export interface LineIndex {
  lines: string[];
  offsets: number[];
}

/** Split on `\n` only, so each line keeps its `\r` and offsets stay byte-exact. */
export function indexLines(text: string): LineIndex {
  const lines = text.split('\n');
  const offsets: number[] = [];
  let cursor = 0;
  for (const line of lines) {
    offsets.push(cursor);
    cursor += line.length + 1;
  }
  return { lines, offsets };
}

export function lineSnippet(index: LineIndex, start: number, end: number): string {
  return index.lines.slice(start, end).join('\n');
}

export function makeAnchor(args: {
  filePath: string;
  baseHash: string;
  headingPath: string[];
  nodeKind: WriteAnchor['nodeKind'];
  occurrence: number;
  startLine: number;
  endLine: number;
  index: LineIndex;
}): WriteAnchor {
  const snippet = lineSnippet(args.index, args.startLine, args.endLine);
  const startOffset = args.index.offsets[args.startLine] ?? 0;
  return {
    filePath: args.filePath,
    baseHash: args.baseHash,
    headingPath: args.headingPath,
    nodeKind: args.nodeKind,
    occurrence: args.occurrence,
    startOffset,
    endOffset: startOffset + snippet.length,
    rawSnippet: snippet,
  };
}
