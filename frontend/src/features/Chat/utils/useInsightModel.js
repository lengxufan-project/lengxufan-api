/**
 * v2 系统透视面板 —— 数据选取层。
 *
 * 只负责从 store 订阅数据并组合派生模型，不参与渲染、不发起请求：
 *   - useV2ChatStore：最近一轮记录（或气泡指定的 turnId）
 *   - useV2StateStore：/api/v2/state 只读快照（用于 recent_events 初始态）
 */

import { useMemo } from 'react'
import { useChatStore } from '../stores/useChatStore'
import {
  useLatestV2ChatRecord,
  useV2ChatRecord,
  useV2ChatStore,
} from '../stores/useV2ChatStore'
import { useV2StateStore } from '../stores/useV2StateStore'
import { buildContainerModel } from './insightContainers'
import { buildInsightModel } from './v2InsightDerive'

export default function useInsightModel() {
  const latestRecord = useLatestV2ChatRecord()
  const insightTurnId = useChatStore((state) => state.insightTurnId)
  const selectedRecord = useV2ChatRecord(insightTurnId)
  const lastError = useV2ChatStore((state) => state.lastError)
  const latestTurnId = useV2ChatStore((state) => state.latestTurnId)
  const state = useV2StateStore((store) => store.snapshot)

  const record = selectedRecord || latestRecord

  return useMemo(() => {
    const model = buildInsightModel(record, lastError, latestTurnId, state)
    return {
      ...model,
      containers: buildContainerModel(record, state),
    }
  }, [record, lastError, latestTurnId, state])
}
