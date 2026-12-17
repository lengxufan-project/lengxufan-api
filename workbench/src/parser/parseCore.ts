import type { ParseIssue, ParsedDocument } from '../domain/types';
import { indexLines } from './anchors';
import { extractFrontmatter } from './frontmatter';
import { scanDocument } from './tokenize';
import { parseJsonFences } from './extensionBlocks';
import { buildAttributes, buildExtensionBlocks, buildNameAnchor } from './anchorFactory';
import { resolveIdentity } from './identity';
import { extractRelations } from './relationExtract';
import { extractDimensions } from './dimensions';

/** Pure parser: frontmatter P0 → JSON P1 → headings P2 → filename P3. */
export function parseMarkdownDocument(input: {
  path: string;
  text: string;
  mtime: number;
  size: number;
  hash: string;
}): ParsedDocument {
  const index = indexLines(input.text);
  const frontmatter = extractFrontmatter(index.lines);
  const structure = scanDocument(index.lines, frontmatter.endLine);
  const json = parseJsonFences(index.lines, structure.fences);

  const issues: ParseIssue[] = [...frontmatter.issues, ...structure.issues, ...json.issues];
  const nameHeading = structure.headings.find((heading) => heading.level === 1) ?? null;
  const identity = resolveIdentity({
    frontmatter: frontmatter.data,
    extensions: json.extensions,
    headingName: nameHeading?.label ?? null,
    path: input.path,
  });
  if (identity.nameSource === 'heuristic') {
    issues.push({
      severity: 'warning',
      line: null,
      message: '缺少一级标题与 frontmatter.name，已使用文件名作为实体名',
      code: 'heuristic_fallback',
    });
  }

  const ctx = { path: input.path, hash: input.hash, name: identity.name, index };
  const attrs = buildAttributes(ctx, index.lines, structure.headings, structure.fences);
  issues.push(...attrs.issues);
  const extensionBlocks = buildExtensionBlocks(ctx, json.blocks);
  const relationLine = json.blocks[0] ? json.blocks[0].startLine + 1 : null;
  const extracted = extractRelations(json.extensions.relations, relationLine);
  issues.push(...extracted.issues);
  const dimensionResult = extractDimensions({
    kind: identity.kind,
    frontmatter: frontmatter.data,
    extensions: json.extensions,
    attributes: attrs.attributes,
    jsonLine: relationLine,
  });
  issues.push(...dimensionResult.issues);

  return {
    path: input.path,
    name: identity.name,
    nameSource: identity.nameSource,
    entityKey: identity.entityKey,
    kind: identity.kind,
    nameLine: nameHeading?.line ?? 0,
    nameLevel: nameHeading?.level ?? 1,
    nameAnchor: buildNameAnchor(ctx, identity, nameHeading, frontmatter.endLine, extensionBlocks),
    attributes: attrs.attributes,
    extensions: json.extensions,
    frontmatter: frontmatter.data,
    extensionBlocks,
    relations: extracted.relations,
    dimensions: dimensionResult.dimensions,
    issues,
    hash: input.hash,
    mtime: input.mtime,
    size: input.size,
    lineCount: index.lines.length,
  };
}
