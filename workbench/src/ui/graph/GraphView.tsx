import { useMemo, useState } from 'react';
import '@xyflow/react/dist/style.css';
import '../../styles/graph.css';
import type { EntityRecord, MountRecord, Relation } from '../../domain/types';
import { buildGraph } from './graphData';
import type { Selection } from './graphTypes';
import { GraphCanvas } from './GraphCanvas';
import { GraphLegend } from './GraphLegend';
import { NodeInspector } from './NodeInspector';

interface Props {
  mount: MountRecord | null;
  entities: EntityRecord[];
  relations: Relation[];
  mobile: boolean;
}

/** God View: read-only relation map; character members stay collapsed under their faction. */
export function GraphView({ mount, entities, relations, mobile }: Props) {
  const graph = useMemo(() => buildGraph(entities, relations), [entities, relations]);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [selection, setSelection] = useState<Selection | null>(null);

  const visible = useMemo(() => {
    const hidden = new Set<string>();
    for (const [factionKey, members] of Object.entries(graph.membersByFaction)) {
      if (expanded.has(factionKey)) continue;
      for (const key of members) hidden.add(`entity:${key}`);
    }
    const nodes = graph.nodes
      .filter((node) => !hidden.has(node.id))
      .map((node) => {
        if (node.data.kind !== 'faction' || !node.data.entityKey) return node;
        if (!expanded.has(node.data.entityKey)) return node;
        return {
          ...node,
          className: `${node.className} is-expanded`,
          data: { ...node.data, expanded: true },
        };
      });
    const ids = new Set(nodes.map((node) => node.id));
    return { nodes, edges: graph.edges.filter((edge) => ids.has(edge.source) && ids.has(edge.target)) };
  }, [graph, expanded]);

  function select(next: Selection) {
    if (next.kind === 'node') {
      const node = graph.nodes.find((item) => item.id === next.id);
      const key = node?.data.entityKey;
      if (node?.data.kind === 'faction' && key) {
        setExpanded((prev) => {
          const result = new Set(prev);
          if (result.has(key)) result.delete(key);
          else result.add(key);
          return result;
        });
      }
    }
    setSelection(next);
  }

  return (
    <div className="wb-graph">
      <header className="wb-graph-head">
        <div>
          <h2>关系图</h2>
          <span className="wb-graph-sub">
            只读 · {entities.length} 个实体 · {relations.length} 条关系
          </span>
          <span className="wb-graph-tip">点击势力节点展开/折叠成员；红色实线为冲突，点击可看原因。</span>
        </div>
        <span className="wb-graph-readonly">只读</span>
      </header>

      {mobile && <div className="wb-banner">移动端只读视图：不加载写回相关代码，只能浏览关系，不能编辑。</div>}

      {!mount && (
        <div className="wb-empty">
          <h2>先挂载文件夹</h2>
          <p>关系图的数据来自已挂载的 Markdown 实体，请先在左侧挂载文件夹或导入只读快照。</p>
        </div>
      )}

      {mount && relations.length === 0 && (
        <div className="wb-empty">
          <h2>未解析到关系</h2>
          <p>
            关系只从 <code>```json</code> 扩展块的 <code>relations</code>、<code>faction</code>、<code>conflicts</code>、
            <code>coalition</code> 字段抽取，没有这些字段时不会生成连线。
          </p>
        </div>
      )}

      {mount && relations.length > 0 && (
        <div className="wb-graph-body">
          <GraphCanvas nodes={visible.nodes} edges={visible.edges} onSelect={select} onClear={() => setSelection(null)} />
          <aside className="wb-graph-side">
            <NodeInspector
              selection={selection}
              nodes={visible.nodes}
              edges={visible.edges}
              entities={entities}
              relations={relations}
            />
            <GraphLegend />
          </aside>
        </div>
      )}
    </div>
  );
}
