import { ReactFlow, Background, Controls } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { KeyRound } from 'lucide-react'
import GraphNode from './GraphNode'
import NodeDetail from './NodeDetail'

const NODE_TYPES = { codex: GraphNode }

/** 关系图画布：只负责渲染节点/边与点击选中，不做数据拉取。 */
export default function GraphCanvas({
  nodes,
  edges,
  hasRelations,
  relationWarning,
  selection,
  onSelection,
  onEstablishLink,
}) {
  return (
    <>
      <style>{`
        .react-flow__edge.matrix-origin .react-flow__edge-path {
          stroke-dasharray: 7 3;
        }
      `}</style>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        nodesDraggable={false}
        nodesConnectable={false}
        fitView
        minZoom={0.2}
        maxZoom={1.6}
        onNodeClick={(_, node) => onSelection({ kind: 'node', node })}
        onEdgeClick={(_, edge) => onSelection({ kind: 'edge', edge })}
        onPaneClick={() => onSelection(null)}
        style={{ background: '#03070f' }}
      >
        <Background color="#132033" gap={22} />
        <Controls showInteractive={false} />
      </ReactFlow>

      {!hasRelations && (
        <div className="pointer-events-none absolute left-1/2 top-3 -translate-x-1/2 rounded-sm border border-amber-300/25 bg-amber-400/5 px-3 py-1.5">
          <p className="flex items-center gap-1.5 text-[10px] text-amber-200/75">
            <KeyRound size={10} strokeWidth={1.8} />
            未解析到关系，检查原文是否含人物关系描述
          </p>
        </div>
      )}

      {relationWarning && (
        <p className="absolute bottom-3 left-3 rounded-sm border border-white/10 px-2 py-1 font-mono text-[9px] text-amber-200/55">
          {relationWarning}
        </p>
      )}

      <NodeDetail
        selection={selection}
        nodes={nodes}
        edges={edges}
        onClose={() => onSelection(null)}
        onEstablishLink={onEstablishLink}
      />
    </>
  )
}
