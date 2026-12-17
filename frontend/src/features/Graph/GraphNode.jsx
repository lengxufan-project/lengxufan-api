import { Handle, Position } from '@xyflow/react'
import { Ghost, Lock } from 'lucide-react'

const KIND_TONE = {
  faction: { border: 'rgba(167,139,250,0.45)', color: 'rgba(221,214,254,0.9)', bg: 'rgba(76,29,149,0.16)' },
  character: { border: 'rgba(125,232,255,0.28)', color: 'rgba(224,252,255,0.88)', bg: 'rgba(8,47,73,0.22)' },
  ghost: { border: 'rgba(148,163,184,0.22)', color: 'rgba(203,213,225,0.6)', bg: 'rgba(15,23,42,0.12)' },
}

export default function GraphNode({ data }) {
  const tone = KIND_TONE[data.kind] ?? KIND_TONE.character
  return (
    <div
      className="flex items-center gap-1.5 rounded-sm border px-2.5 py-1.5 text-[10px] tracking-[0.1em]"
      style={{
        borderColor: tone.border,
        background: tone.bg,
        color: tone.color,
        borderStyle: data.ghost ? 'dashed' : 'solid',
        boxShadow: data.kind === 'faction' ? '0 0 18px rgba(139,92,246,0.16)' : 'none',
        minWidth: 84,
        justifyContent: 'center',
      }}
      title={data.entityId}
    >
      <Handle type="target" position={Position.Top} style={{ opacity: 0 }} />
      {data.ghost && <Ghost size={10} strokeWidth={1.6} className="opacity-60" />}
      {data.locked && <Lock size={9} strokeWidth={1.8} className="text-amber-300/60" />}
      <span className="max-w-[150px] truncate">{data.label}</span>
      <Handle type="source" position={Position.Bottom} style={{ opacity: 0 }} />
    </div>
  )
}
