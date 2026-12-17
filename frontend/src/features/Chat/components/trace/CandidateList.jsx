/**
 * AI 候选推测链 + 置信度进度条。
 * candidates: [{ text, confidence }]，confidence 为 0~1。
 */
export default function CandidateList({ candidates = [] }) {
  return (
    <div className="space-y-3">
      {candidates.map((candidate, index) => {
        const pct = Math.round((candidate.confidence || 0) * 100)
        return (
          <div key={`${candidate.text}-${index}`}>
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm text-gray-300">{candidate.text}</span>
              <span className="font-mono text-xs text-accent-blue">{pct}%</span>
            </div>
            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
              <div
                className="h-full rounded-full bg-accent-blue transition-all duration-500"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
