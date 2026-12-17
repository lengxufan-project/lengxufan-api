import type { EntityRecord, Relation } from '../../domain/types';
import type { GraphEdge, GraphNode, Selection } from './graphTypes';
import { KIND_LABEL, RELATION_LABEL } from './graphTypes';
import { ConflictPanel } from './ConflictPanel';

interface Props {
  selection: Selection | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
  entities: EntityRecord[];
  relations: Relation[];
}

function Row({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="wb-graph-row">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

/** Read-only detail card for the clicked node or edge. */
export function NodeInspector({ selection, nodes, edges, entities, relations }: Props) {
  if (!selection) {
    return (
      <section className="wb-graph-panel">
        <h3>信息卡</h3>
        <p className="wb-graph-hint">点击节点或连线查看详情。此视图只读，不提供图上编辑与写回。</p>
      </section>
    );
  }

  if (selection.kind === 'edge') {
    const edge = edges.find((item) => item.id === selection.id);
    const relation = relations.find((item) => item.id === selection.id);
    if (!edge) return <section className="wb-graph-panel"><p className="wb-graph-hint">该连线已随数据刷新移除。</p></section>;
    if (relation?.type === 'conflict') {
      return <ConflictPanel relation={relation} entities={entities} relations={relations} />;
    }
    const data = edge.data;
    return (
      <section className="wb-graph-panel">
        <h3>关系</h3>
        <p className="wb-graph-name">{data ? RELATION_LABEL[data.relationType] ?? data.relationType : '未命名关系'}</p>
        <Row label="关系类型" value={data?.relationType ?? '未知'} />
        <Row label="源实体" value={data?.sourceName ?? '未知'} />
        <Row label="目标" value={`${data?.targetName ?? '未知'}${data?.mounted ? '' : '（未挂载）'}`} />
        {data?.reason && <Row label="原因" value={data.reason} />}
        <p className="wb-graph-hint">
          {data?.mounted
            ? '目标实体已挂载。'
            : data?.targetType === 'coalition'
              ? '目标是阵营聚合节点，不是独立实体。'
              : '目标实体尚未挂载：保留边并标记「未挂载」，不创建虚构实体、也不删除关系。'}
        </p>
      </section>
    );
  }

  const node = nodes.find((item) => item.id === selection.id);
  if (!node) return <section className="wb-graph-panel"><p className="wb-graph-hint">该节点已随数据刷新移除。</p></section>;
  const { data } = node;
  return (
    <section className="wb-graph-panel">
      <h3>{KIND_LABEL[data.kind]}</h3>
      <p className="wb-graph-name">{data.label}</p>
      <Row label="名称" value={data.label} />
      <Row label="类型" value={KIND_LABEL[data.kind]} />
      {data.race && <Row label="种族" value={data.race} />}
      {data.moralSpectrum !== null && <Row label="道德光谱" value={data.moralSpectrum} />}
      {data.faction && <Row label="隶属势力" value={data.faction} />}
      {data.role && <Row label="身份" value={data.role} />}
      {data.coalition && <Row label="阵营" value={data.coalition} />}
      {data.kind !== 'coalition' && data.kind !== 'ghost' && <Row label="属性条数" value={data.attributeCount} />}
      {data.memberCount > 0 && <Row label="成员" value={`${data.memberCount} 人 · ${data.expanded ? '已展开' : '已折叠'}`} />}
      <Row label="入边" value={data.inCount} />
      <Row label="出边" value={data.outCount} />
      {data.path && <Row label="文档" value={data.path} />}
      {data.kind === 'ghost' && (
        <p className="wb-graph-hint">
          目标「{data.label}」尚未挂载：只显示关系本身，没有属性可读，也不计入实体统计。
        </p>
      )}
      {data.kind === 'coalition' && (
        <p className="wb-graph-hint">阵营由势力的 coalition/阵营 字段聚合而成，不写入实体表。</p>
      )}
    </section>
  );
}
