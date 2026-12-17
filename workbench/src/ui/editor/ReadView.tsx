import { useMemo } from 'react';
import type { DocumentRecord } from '../../domain/types';
import { renderMarkdown } from '../../parser/renderMarkdown';

export function ReadView({ doc }: { doc: DocumentRecord }) {
  const html = useMemo(() => renderMarkdown(doc.text), [doc.text]);
  return (
    <article className="wb-read markdown-body" dangerouslySetInnerHTML={{ __html: html }} />
  );
}
