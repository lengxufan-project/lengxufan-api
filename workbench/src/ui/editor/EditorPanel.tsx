import { useEffect, useState } from 'react';
import type { DocumentRecord } from '../../domain/types';
import {
  buildWrite,
  draftFromDocument,
  type Draft,
  type EditPreview,
} from '../../parser/markdownEdit';
import { ReadView } from './ReadView';
import { SourceView } from './SourceView';
import { DataView } from './DataView';
import { DiffDialog } from './DiffDialog';

type Tab = 'read' | 'source' | 'data';

interface Props {
  doc: DocumentRecord;
  readOnly: boolean;
  onSave: (doc: DocumentRecord, nextText: string) => Promise<DocumentRecord>;
}

const TABS: Array<{ id: Tab; label: string }> = [
  { id: 'read', label: '阅读' },
  { id: 'source', label: '源码' },
  { id: 'data', label: '数据' },
];

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function EditorPanel({ doc, readOnly, onSave }: Props) {
  const [tab, setTab] = useState<Tab>('read');
  const [draft, setDraft] = useState<Draft>(() => draftFromDocument(doc));
  const [baseline, setBaseline] = useState<Draft>(() => draftFromDocument(doc));
  const [dirty, setDirty] = useState(false);
  const [preview, setPreview] = useState<{ text: string; edits: EditPreview[] } | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const next = draftFromDocument(doc);
    setDraft(next);
    setBaseline(next);
    setDirty(false);
    setError(null);
    setPreview(null);
  }, [doc.id, doc.hash]);

  function update(next: Draft) {
    setDraft(next);
    setDirty(true);
    setError(null);
  }

  function openPreview() {
    if (readOnly) return;
    try {
      const built = buildWrite(doc, draft);
      if (!built.edits.length) {
        setError('没有检测到可写回的改动');
        return;
      }
      setPreview(built);
    } catch (writeError) {
      setError(messageOf(writeError));
    }
  }

  async function confirmWrite() {
    if (!preview) return;
    setSaving(true);
    try {
      await onSave(doc, preview.text);
      setPreview(null);
      setDirty(false);
      setError(null);
    } catch (writeError) {
      setDraft(baseline);
      setDirty(false);
      setPreview(null);
      setError(`写回失败，界面已回滚：${messageOf(writeError)}`);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="wb-editor">
      <header className="wb-editor-head">
        <div>
          <h2>{doc.parsed.name}</h2>
          <p className="wb-editor-path">{doc.path}</p>
        </div>
        <div className="wb-tabs">
          {TABS.map((item) => (
            <button
              key={item.id}
              className={`wb-tab ${tab === item.id ? 'is-active' : ''}`}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div className="wb-editor-actions">
          {dirty && <span className="wb-dirty">未保存</span>}
          {!readOnly && (
            <button className="wb-btn wb-btn-primary" disabled={!dirty} onClick={openPreview}>
              写回源文件
            </button>
          )}
        </div>
      </header>

      {readOnly && (
        <div className="wb-banner">只读快照模式：可阅读与查看三元数据，但不会调用不存在的写回 API。</div>
      )}
      {error && <div className="wb-banner wb-banner-error">{error}</div>}

      <div className="wb-editor-body">
        {tab === 'read' && <ReadView doc={doc} />}
        {tab === 'source' && <SourceView doc={doc} />}
        {tab === 'data' && (
          <DataView doc={doc} draft={draft} disabled={readOnly} onChange={update} />
        )}
      </div>

      {preview && (
        <DiffDialog
          edits={preview.edits}
          baseHash={doc.hash}
          saving={saving}
          onConfirm={() => void confirmWrite()}
          onCancel={() => setPreview(null)}
        />
      )}
    </div>
  );
}
