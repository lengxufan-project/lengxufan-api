/**
 * 24 容器清单 → 三态映射（纯函数，可独立测试）。
 *
 * 数据来源只有三处：
 *   - /api/v2/state 只读快照（character / user / cognition_snapshot / recent_events / scene_state）
 *   - useV2ChatStore 最近一轮记录（secrets / recalls / trace / reply）
 *   - 无来源 → 明确标记“未接入”，不伪造数值。
 *
 * source：real 直接可展示 / derived 由真实字段推导 / none 无后端来源。
 */

import {
  CONTAINER_GROUPS,
  CONTAINER_NAMES,
} from './insightContainerDefs'

const MISSING = { value: '未接入', source: 'none', note: '' }

function percent(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.round(Math.min(0.95, Math.max(0, number)) * 100)
}

/** 汇总 record 与 state：state 提供快照，record 提供本轮细节。 */
export function buildContainerModel(record, state) {
  const character = state?.character || record?.character || null
  const user = state?.user || record?.user || null
  const scene = state?.scene || record?.scene || null
  const cognition = state?.cognition || record?.cognition || null
  const recentEvents = Array.isArray(state?.recentEvents)
    ? state.recentEvents
    : []
  const turnEvents = Array.isArray(record?.events?.list)
    ? record.events.list
    : []
  const events = recentEvents.length ? recentEvents : turnEvents
  const recalled = Array.isArray(record?.recalledMemories)
    ? record.recalledMemories
    : []
  const trace = Array.isArray(record?.trace) ? record.trace : []
  const secrets = record?.secrets || null
  const hasTurn = Boolean(record)

  const resolve = (key) => {
    switch (key) {
      case 'char':
        return character?.name
          ? {
              value: character.name,
              source: 'real',
              note: `public_attributes ${Object.keys(character.public_attributes || {}).length} 项`,
            }
          : MISSING
      case 'user':
        return user?.name
          ? { value: user.name, source: 'real', note: '' }
          : MISSING
      case 'scene':
        return scene
          ? { value: scene.location || '默认场景', source: 'real', note: scene.sceneId }
          : MISSING
      case 'event':
        return events.length
          ? {
              value: `${events.length} 条近期事件`,
              source: 'real',
              note: recentEvents.length ? '最新在前' : '本轮事件',
            }
          : MISSING
      case 'time':
        return scene?.narrativeTime
          ? { value: scene.narrativeTime, source: 'real', note: '无时区' }
          : MISSING
      case 'place':
        return scene?.location
          ? { value: scene.location, source: 'real', note: '可显式指定' }
          : MISSING
      case 'cognition':
        return cognition
          ? {
              value: `活跃 ${cognition.activeBeliefs?.length || 0} · TOP ${percent(cognition.topConfidence)}%`,
              source: 'real',
              note: `误解 ${cognition.misconceptions?.length || 0}`,
            }
          : MISSING
      case 'memory':
        return hasTurn
          ? {
              value: `召回 ${recalled.length} 条`,
              source: 'real',
              note: record?.memory?.total ? `库内 ${record.memory.total}` : '',
            }
          : MISSING
      case 'secret':
        return hasTurn || cognition
          ? {
              value: `私密笔记 ${cognition?.privateNoteCount || 0} · 拦截 ${
                secrets ? (secrets.guardTriggered ? '是' : '否') : '未知'
              }`,
              source: 'derived',
              note: '仅计数与拦截状态，内容不可读',
            }
          : MISSING
      case 'timeAdvancer':
        return Number.isFinite(scene?.tick)
          ? { value: `tick ${scene.tick}`, source: 'real', note: '每轮 +1 分钟' }
          : { value: 'tick —', source: 'derived', note: '场景钟由本轮推进' }
      case 'reasoningEngine':
        return trace.length
          ? {
              value: `${trace.length} 阶段 trace`,
              source: 'derived',
              note: '按 trace 阶段数推导',
            }
          : MISSING
      case 'langGenerator':
        return record?.reply
          ? { value: 'reply 已生成', source: 'derived', note: '无逐步生成 trace' }
          : MISSING
      default:
        return MISSING
    }
  }

  const entries = {}
  const groups = CONTAINER_GROUPS.map((group) => ({
    ...group,
    items: group.keys.map((key) => {
      const item = { key, name: CONTAINER_NAMES[key], ...resolve(key) }
      entries[key] = item
      return item
    }),
  }))

  const counts = { real: 0, derived: 0, none: 0 }
  Object.values(entries).forEach((item) => {
    counts[item.source] += 1
  })

  return { groups, entries, counts, hasTurn, hasData: Boolean(record || state) }
}
