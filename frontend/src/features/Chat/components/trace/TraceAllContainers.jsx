import { useState } from 'react'
import TraceGroupSection from './TraceGroupSection'

/**
 * 溯源页底部：全部 24 容器的上拉面板。
 *
 * 布局：固定停靠在视图底部，展开后约占 60% 视口高度；24 容器按
 * 实体层(A) / 场景层(B) / 认知层(C) 三列排布，引擎层(D) 归入第三列下方，
 * 保证 4 组 6 个容器一个不少。
 *
 * 颜色：已接入=青，警告/秘密=红，未接入=灰；三态语义保持不变。
 */
const COLUMNS = [['group-A'], ['group-B'], ['group-C', 'group-D']]

export default function TraceAllContainers({ groups }) {
  const [showAll, setShowAll] = useState(false)
  const groupMap = new Map((groups || []).map((group) => [group.id, group]))

  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-0 z-20">
      <div className="pointer-events-auto mx-auto max-w-6xl px-2">
        <button
          type="button"
          onClick={() => setShowAll((value) => !value)}
          className="flex w-full items-center justify-center gap-2 rounded-t-lg border border-b-0 border-white/10 bg-[#0a0c10]/95 px-4 py-3 font-mono text-lg text-gray-300 transition-colors hover:bg-gray-800/70"
        >
          [ 展开查看全部 24 容器 ]
          <span className="text-base text-gray-500">{showAll ? '▲' : '▼'}</span>
        </button>

        {showAll && (
          <div className="h-[60vh] overflow-y-auto rounded-b-lg border border-white/10 bg-[#07090c]/97 px-3 py-4">
            <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
              {COLUMNS.map((ids, index) => (
                <div key={ids.join('-')} className="space-y-5">
                  {ids.map((id) => {
                    const group = groupMap.get(id)
                    return group ? (
                      <TraceGroupSection key={id} group={group} />
                    ) : null
                  })}
                  {index === 2 && (
                    <p className="font-mono text-xs leading-relaxed text-gray-600">
                      认知层与引擎层合并在此列；引擎组不单独占第四列。
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
