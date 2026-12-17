import InsightCognition from './InsightCognition'
import InsightContainers from './InsightContainers'
import InsightEventCards from './InsightEventCards'
import InsightRedline from './InsightRedline'
import InsightPlaceholder, { InsightError } from './InsightStatus'

function MetaItem({ code, value }) {
  return (
    <div className="min-w-0">
      <p className="font-mono text-[7px] tracking-[0.14em] text-white/25">
        {code}
      </p>
      <p className="truncate font-mono text-[9px] text-white/60" title={value}>
        {value}
      </p>
    </div>
  )
}

/**
 * 右侧抽屉正文。
 * 数据 = useV2ChatStore 最近一轮记录（或气泡指定轮次）+ /api/v2/state 快照。
 * 24 容器逐项按真实 / 推导 / 未接入三态渲染，不补造数值。
 */
export default function InsightDrawerBody({ model }) {
  if (!model.hasRecord) {
    return (
      <div className="space-y-3 px-3 py-3">
        {model.error && <InsightError error={model.error} />}
        <InsightPlaceholder />
      </div>
    )
  }

  return (
    <div className="space-y-3 px-3 py-3">
      {model.error && <InsightError error={model.error} />}

      <div className="grid grid-cols-2 gap-x-3 gap-y-1.5">
        <MetaItem code="CHAR" value={model.meta.charId} />
        <MetaItem code="USER" value={model.meta.userId} />
        <MetaItem code="SESSION" value={model.meta.sessionId} />
        <MetaItem code="LOCATION" value={model.scene?.location || '—'} />
        <MetaItem code="TICK" value={String(model.scene?.tick ?? '—')} />
        <MetaItem code="ELAPSED" value={model.meta.elapsedLabel} />
      </div>

      {model.scene && (
        <div className="rounded-sm border border-cyan-300/10 px-2 py-1.5">
          <p className="font-mono text-[7px] tracking-[0.14em] text-white/25">
            MAINLINE
          </p>
          <p
            className={`mt-0.5 text-[10px] ${
              model.scene.mainlineActive
                ? 'font-medium text-cyan-200'
                : 'text-white/35'
            }`}
          >
            {model.scene.mainlineGoal || '无进行中主线'}
          </p>
        </div>
      )}

      <InsightContainers containers={model.containers} />

      <InsightCognition cognition={model.cognition} />

      {model.hasTurn ? (
        <InsightRedline redline={model.redline} />
      ) : (
        <p className="rounded-sm border border-white/[0.06] px-2 py-1.5 font-mono text-[8px] leading-relaxed text-white/30">
          SECRET GUARD // 尚未产生本轮对话，拦截状态未知，不显示“安全”。
        </p>
      )}

      <InsightEventCards
        events={model.events}
        title={model.eventTitle}
        staleSuccess={model.staleSuccess}
      />
    </div>
  )
}
