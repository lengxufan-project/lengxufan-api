import { useState } from 'react';
import type { DocumentRecord, ParseErrorRecord } from '../domain/types';

interface Props {
  documents: DocumentRecord[];
  selectedId: string | null;
  errors: ParseErrorRecord[];
  onSelect: (id: string) => void;
}

export function DocList(props: Props) {
  const [showErrors, setShowErrors] = useState(false);
  const errorCount = props.errors.filter((item) => item.severity === 'error').length;
  const warningCount = props.errors.length - errorCount;

  return (
    <div className="wb-doclist-inner">
      <h2 className="wb-section-title">文档（{props.documents.length}）</h2>
      <div className="wb-doc-items">
        {props.documents.map((doc) => {
          const docErrors = props.errors.filter((item) => item.documentId === doc.id);
          const hasError = docErrors.some((item) => item.severity === 'error');
          return (
            <button
              key={doc.id}
              className={`wb-doc-item ${props.selectedId === doc.id ? 'is-active' : ''}`}
              onClick={() => props.onSelect(doc.id)}
            >
              <span className="wb-doc-name">
                {doc.parsed.name}
                {hasError && <span className="wb-doc-bad">!</span>}
              </span>
              <span className="wb-doc-path">{doc.path}</span>
              <span className={`wb-kind wb-kind-${doc.parsed.kind}`}>
                {doc.parsed.kind === 'faction' ? '派系' : '角色'}
              </span>
            </button>
          );
        })}
        {props.documents.length === 0 && <p className="wb-muted">暂无文档</p>}
      </div>

      <section className="wb-issues">
        <button className="wb-issues-toggle" onClick={() => setShowErrors((prev) => !prev)}>
          解析问题：{errorCount} 错误 / {warningCount} 告警
        </button>
        {showErrors && (
          <div className="wb-issues-list">
            {props.errors.length === 0 && <p className="wb-muted">没有记录</p>}
            {props.errors.map((error) => (
              <div key={error.id} className={`wb-issue wb-issue-${error.severity}`}>
                <strong>{error.path}{error.line ? `:${error.line}` : ''}</strong>
                <span>{error.message}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
