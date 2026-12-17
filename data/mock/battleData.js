/**
 * 博弈界面 · 本地兜底数据
 *
 * 真实接口挂载位置：
 * - BattleHUD 接收 target prop，后续可替换为 /api/battle/target 的返回；
 * - MessageList 通过 resolveIntentHint(turnId) 取提示，后续可替换为
 *   /api/battle/intent 的返回。
 *
 * 在没有真实接口、请求失败或字段缺失时，全部回落到这里的数据。
 */

/** 当前对峙目标的状态（Mock） */
export const battleTarget = {
  name: '冷旭帆',
  codename: 'LENGXUFAN',
  emotion: '克制 · 警觉',
  emotionValue: 56,
  hostility: 32,
  vigilance: 68,
  // 微缩趋势图：0 - 100，最后一位为当前值
  emotionTrend: [42, 45, 48, 52, 49, 55, 58, 56],
  hostilityTrend: [18, 24, 28, 25, 30, 34, 31, 32],
  vigilanceTrend: [48, 55, 60, 63, 66, 64, 70, 68],
}

/** 按轮次预留的意图解析提示（Mock，可被真实接口覆盖） */
export const intentHints = {
  'turn-1': '身份核验 · 戒备',
  'turn-2': '回避动机 · 试探',
  'turn-3': '追问真实来意',
}

/** 未命中任何轮次时的兜底解析 */
export const FALLBACK_INTENT_HINT = '情绪波动 · 意图未明'

/**
 * 解析某一轮 AI 回复的意图提示。
 * 未来接入真实接口时，保留同样的返回契约（短文本）即可。
 */
export function resolveIntentHint(turnId) {
  return intentHints[turnId] ?? FALLBACK_INTENT_HINT
}
