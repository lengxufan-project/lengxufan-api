import type { DocumentRecord, WriteAnchor } from '../domain/types';

function check(text: string, anchor: WriteAnchor): void {
  const actual = text.slice(anchor.startOffset, anchor.endOffset);
  if (actual !== anchor.rawSnippet) {
    throw new Error(`锚点校验失败（${anchor.headingPath.join(' / ') || anchor.nodeKind}），源文件可能已被改动`);
  }
}

/** Double-check before every write: baseHash is compared separately, snippets are checked here. */
export function verifyDocumentAnchors(doc: DocumentRecord, text: string): void {
  check(text, doc.parsed.nameAnchor);
  for (const attr of doc.parsed.attributes) check(text, attr.anchor);
  for (const block of doc.parsed.extensionBlocks) check(text, block.anchor);
}
