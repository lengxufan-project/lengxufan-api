import TraceContainerCard from './TraceContainerCard'

/**
 * 一组容器（A/B/C/D 组），每组 6 个节点。
 */
export default function TraceGroupSection({ group }) {
  return (
    <div>
      <h3 className="mb-2 font-mono text-[21px] tracking-widest text-gray-300">
        {group.name}
      </h3>
      <div className="space-y-2">
        {(group.nodes || []).map((node) => (
          <TraceContainerCard key={node.id} node={node} />
        ))}
      </div>
    </div>
  )
}
