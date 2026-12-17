import type { DraftAttribute } from '../../parser/markdownEdit';

interface Props {
  attr: DraftAttribute;
  disabled: boolean;
  onChange: (next: DraftAttribute) => void;
}

export function AttributeCard({ attr, disabled, onChange }: Props) {
  return (
    <div className="wb-card wb-attr">
      <div className="wb-card-head">
        <span className="wb-tag">##</span>
        <input
          className="wb-input wb-attr-key"
          value={attr.key}
          disabled={disabled}
          onChange={(event) => onChange({ ...attr, key: event.target.value })}
          placeholder="属性名"
        />
        <span className="wb-muted">行 {attr.headingLine + 1}</span>
      </div>
      <textarea
        className="wb-textarea"
        rows={Math.min(10, Math.max(2, attr.value.split('\n').length))}
        value={attr.value}
        disabled={disabled}
        onChange={(event) => onChange({ ...attr, value: event.target.value })}
        placeholder="属性值（Markdown 原文）"
      />
    </div>
  );
}
