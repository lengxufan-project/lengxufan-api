import { useMemo, useState } from 'react';
import type { EntityRecord, Relation } from '../../domain/types';
import { analyzeConflict } from './conflictCause';

interface Props {
  relation: Relation;
  entities: EntityRecord[];
  relations: Relation[];
}

const SEVERITY: Record<string, { label: string; high: boolean }> = {
  high: { label: '严重度 · 高', high: true },
  medium: { label: '严重度 · 中', high: false },
  low: { label: '严重度 · 低', high: false },
  unknown: { label: '严重度 · 未知', high: false },
};

/** Read-only conflict explanation: handwriting, derived signals, and member-level drill-down. */
export function ConflictPanel({ relation, entities, relations }: Props) {
  const analysis = useMemo(
    () => analyzeConflict({ relation, entities, relations }),
    [relation, entities, relations],
  );
  const [drilled, setDrilled] = useState(false);
  const severity = SEVERITY[analysis.severity] ?? SEVERITY.unknown;

  return (
    <section className="wb-graph-panel">
      <h3>冲突成因</h3>
      <p className="wb-graph-name">
        {analysis.handwritten ?? '未注明手写原因'}
        <span className={`wb-severity${severity.high ? ' severity-high' : ''}`}>{severity.label}</span>
      </p>

      <div className="wb-cause-row">
        <div>
          <strong>手写原因</strong>
          <small>{analysis.handwritten ?? '数据不足'}</small>
        </div>
        <span className="wb-cause-badge is-missing">手写</span>
      </div>

      {analysis.causes.map((item) => (
        <div className="wb-cause-row" key={item.code}>
          <div>
            <strong>{item.title}</strong>
            <small>{item.detail}</small>
          </div>
          <span className={`wb-cause-badge${item.available ? ' is-derived' : ' is-missing'}`}>
            {item.available ? '由属性推导' : '数据不足'}
          </span>
        </div>
      ))}

      <p className="wb-graph-hint">成因 → 恶化：{analysis.narrative}</p>

      {analysis.aggregation && analysis.aggregation.count > 0 && (
        <>
          <button className="wb-cause-drill" type="button" onClick={() => setDrilled((prev) => !prev)}>
            该冲突来自 {analysis.aggregation.count} 名成员的对立 · {drilled ? '收起' : '展开成员'}
          </button>
          {drilled &&
            analysis.aggregation.members.map((member, index) => (
              <div className="wb-cause-member" key={`${member.sourceName}-${member.targetName}-${index}`}>
                <strong>
                  {member.sourceName} ↔ {member.targetName}
                </strong>
                <br />
                {member.reason}
              </div>
            ))}
        </>
      )}
      <p className="wb-graph-hint">只读推导：缺少道德、种族、势力或冲突目标时显示「数据不足」，不做推测。</p>
    </section>
  );
}
