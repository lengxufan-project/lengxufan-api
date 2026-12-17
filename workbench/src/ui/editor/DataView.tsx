import type { DocumentRecord } from '../../domain/types';
import type { Draft, DraftAttribute, DraftExtension } from '../../parser/markdownEdit';
import { AttributeCard } from './AttributeCard';
import { ExtensionEditor } from './ExtensionEditor';

interface Props {
  doc: DocumentRecord;
  draft: Draft;
  disabled: boolean;
  onChange: (next: Draft) => void;
}

export function DataView({ doc, draft, disabled, onChange }: Props) {
  function patchAttribute(index: number, next: DraftAttribute) {
    onChange({
      ...draft,
      attributes: draft.attributes.map((attr, i) => (i === index ? next : attr)),
    });
  }

  function patchExtension(index: number, next: DraftExtension) {
    onChange({
      ...draft,
      extensions: draft.extensions.map((ext, i) => (i === index ? next : ext)),
    });
  }

  return (
    <div className="wb-data">
      <section className="wb-card wb-entity">
        <div className="wb-card-head">
          <span className="wb-tag"># 实体</span>
          <span className={`wb-kind wb-kind-${doc.parsed.kind}`}>
            {doc.parsed.kind === 'faction' ? '派系' : '角色'}
          </span>
          <span className="wb-tag">来源：{doc.parsed.nameSource}</span>
          <span className="wb-muted">第 {draft.nameLine + 1} 行</span>
        </div>
        <input
          className="wb-input wb-entity-name"
          value={draft.name}
          disabled={disabled || doc.parsed.nameSource !== 'heading'}
          onChange={(event) => onChange({ ...draft, name: event.target.value })}
        />
        {doc.parsed.nameSource !== 'heading' && (
          <p className="wb-muted">实体名由 frontmatter / JSON 覆盖，标题改名已锁定以避免双源冲突。</p>
        )}
      </section>

      <section>
        <h3 className="wb-section-title">属性（##）：{draft.attributes.length}</h3>
        {draft.attributes.length === 0 && (
          <p className="wb-muted">没有二级标题属性，可直接在源码模式编辑。</p>
        )}
        {draft.attributes.map((attr, index) => (
          <AttributeCard
            key={`${attr.headingLine}-${index}`}
            attr={attr}
            disabled={disabled}
            onChange={(next) => patchAttribute(index, next)}
          />
        ))}
      </section>

      <section>
        <h3 className="wb-section-title">JSON 扩展：{draft.extensions.length}</h3>
        {draft.extensions.length === 0 && (
          <p className="wb-muted">未发现 ```json 代码块。新增扩展请在源码模式添加代码块后重新解析。</p>
        )}
        {draft.extensions.map((ext, index) => (
          <ExtensionEditor
            key={`${doc.id}-${ext.blockIndex}-${index}`}
            ext={ext}
            disabled={disabled}
            onChange={(next) => patchExtension(index, next)}
          />
        ))}
      </section>

      {doc.parsed.issues.length > 0 && (
        <section className="wb-card wb-doc-issues">
          <h3 className="wb-section-title">本文档解析问题</h3>
          {doc.parsed.issues.map((issue, index) => (
            <p key={index} className={`wb-issue-line wb-issue-${issue.severity}`}>
              {issue.line ? `第 ${issue.line} 行 · ` : ''}
              {issue.message}
            </p>
          ))}
        </section>
      )}
    </div>
  );
}
