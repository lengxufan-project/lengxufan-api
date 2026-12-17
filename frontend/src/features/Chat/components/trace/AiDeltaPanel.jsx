import CandidateList from './CandidateList'
import DeltaCard from './DeltaCard'

/**
 * 溯源页左侧：本轮 AI 认知变化 + 候选推测链（纯 UI）。
 */
export default function AiDeltaPanel({ delta, candidates }) {
  return (
    <div className="rounded-xl border border-white/10 bg-gray-900/70 p-4">
      <h3 className="mb-3 font-mono text-sm tracking-widest text-gray-200">
        [ 冷旭帆的认知变化 ]
      </h3>

      <h4 className="mb-2 font-mono text-xs text-gray-500">本轮认知变动</h4>
      {delta.length > 0 ? (
        <div className="space-y-2">
          {delta.map((item, index) => (
            <DeltaCard key={`${item.container}-${index}`} item={item} />
          ))}
        </div>
      ) : (
        <p className="text-sm text-gray-500">本轮无认知变动。</p>
      )}

      <h4 className="mb-2 mt-5 font-mono text-xs text-gray-500">候选推测链</h4>
      {candidates.length > 0 ? (
        <CandidateList candidates={candidates} />
      ) : (
        <p className="text-sm text-gray-500">暂无候选推测。</p>
      )}
    </div>
  )
}
