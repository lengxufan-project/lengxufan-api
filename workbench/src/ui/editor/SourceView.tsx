import { useMemo } from 'react';
import type { DocumentRecord } from '../../domain/types';
import { highlightMarkdown } from '../../parser/markdownHighlight';

export function SourceView({ doc }: { doc: DocumentRecord }) {
  const html = useMemo(() => highlightMarkdown(doc.text), [doc.text]);
  return (
    <div className="wb-source-wrap">
      <div className="wb-source-meta">
        {doc.parsed.lineCount} 行 · {doc.size} bytes · SHA-256 {doc.hash.slice(0, 10)}
      </div>
      <pre className="wb-source" dangerouslySetInnerHTML={{ __html: html }} />
    </div>
  );
}
