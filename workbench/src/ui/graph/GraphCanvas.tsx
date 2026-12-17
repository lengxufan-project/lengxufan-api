import { Background, Controls, ReactFlow } from '@xyflow/react';
import type { GraphEdge, GraphNode, Selection } from './graphTypes';

interface Props {
  nodes: GraphNode[];
  edges: GraphEdge[];
  onSelect: (selection: Selection) => void;
  onClear: () => void;
}

/** Read-only canvas: no dragging, no connecting, no write-back imports. */
export function GraphCanvas({ nodes, edges, onSelect, onClear }: Props) {
  return (
    <div className="wb-graph-canvas">
      <ReactFlow<GraphNode, GraphEdge>
        nodes={nodes}
        edges={edges}
        fitView
        fitViewOptions={{ padding: 0.25 }}
        minZoom={0.3}
        maxZoom={1.8}
        nodesDraggable={false}
        nodesConnectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable
        onNodeClick={(_, node) => onSelect({ kind: 'node', id: node.id })}
        onEdgeClick={(_, edge) => onSelect({ kind: 'edge', id: edge.id })}
        onPaneClick={onClear}
      >
        <Background color="#1b2436" gap={22} size={1} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
