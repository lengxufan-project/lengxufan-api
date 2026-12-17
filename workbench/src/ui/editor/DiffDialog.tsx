import type { EditPreview } from '../../parser/markdownEdit';

interface Props {
  edits: EditPreview[];
  baseHash: string;
  saving: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function DiffDialog({ edits, baseHash, saving, onConfirm, onCancel }: Props) {
  return (
    <div className="wb-modal-mask" role="dialog" aria-modal="true">
      <div className="wb-modal">
        <header className="wb-modal-head">
          <h2>写回预览</h2>
          <span className="wb-muted">{edits.length} 处局部替换</span>
        </header>
        <div className="wb-modal-body">
          {edits.map((edit, index) => (
            <section key={`${edit.label}-${index}`} className="wb-diff">
              <h3>
                {edit.label} <span className="wb-muted">第 {edit.start + 1} 行起</span>
              </h3>
              {edit.before && <pre className="wb-diff-old">- {edit.before}</pre>}
              {edit.after && <pre className="wb-diff-new">+ {edit.after}</pre>}
            </section>
          ))}
        </div>
        <footer className="wb-modal-foot">
          <span className="wb-muted">
            仅替换上述行区间，正文其余内容保持原样。baseHash {baseHash.slice(0, 12)}
          </span>
          <div>
            <button className="wb-btn wb-btn-ghost" onClick={onCancel} disabled={saving}>
              取消
            </button>
            <button className="wb-btn wb-btn-primary" onClick={onConfirm} disabled={saving}>
              {saving ? '写入中…' : '确认写回'}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
