/**
 * 入场动画 —— 时间轴与文案集中配置
 * 「电影画面 · 觉醒 v3（极简流）」：
 *   精简掉一切冗余装饰（状态流/进度条/数字瀑布/能量环/多束流光），
 *   只保留电影底图 + 流畅眨眼 + 轻粒子 + 必要文字层次，
 *   按钮移入底部渐变区融入画面，整体干净流畅。
 * 每次进入都触发（SKIP 常驻可跳过）。
 */

export const PHASES = {
  INTRO: 'intro',
  IDLE: 'idle',
}

// 时间轴（ms，相对入场开始）
export const TIMELINE = {
  REVEAL_START: 350, // 底图开始亮起
  REVEAL_END: 2200, // 底图全彩
  FIRST_OPEN: 1600, // 第一次睁眼（红瞳觉醒，只此一次扩散）
  UI_START: 1500, // UI 浮层开始浮现
  HINT_START: 1900, // 中央提示语
  SHOW_ENTER: 2600, // 「进入世界」按钮浮现
  INTRO_END: 3600, // 定格
}

// 眨眼参数（快速合拢 + 缓慢睁开，模拟真实眨眼节奏）
export const BLINK = {
  OPEN_DURATION: 600, // 睁眼时长（ms）
  CLOSE_DURATION: 280, // 闭眼时长（ms）
  CLOSE_HOLD: 420, // 闭眼停留（ms）
  INTERVAL: 8000, // 眨眼周期（ms）
  RING_FLASH: 600, // 首次觉醒红瞳扩散时长（ms）
}

// 终端滚动日志池（打字机完成后缓慢追加，节奏从容）
export const LOG_POOL = [
  '> packet loss 0.0%',
  '> coherence 99.2%',
  '> all channels linked',
  '> reality kernel stable',
]

// 品牌与文案
export const BRAND = 'RCDH'
export const TAGLINE = 'WORLD OBSERVER // AWAKE'
export const KEYWORDS = ['ANALYSIS', 'THINKING', 'SEARCHING', 'CREATING', 'SOLVING']
export const LOG_LINES = [
  '> initializing core...',
  '> loading memory...',
  '> sync complete',
]
export const CENTER_TITLE = '欢迎进入全息世界'
export const CENTER_SUB = 'HOLOGRAPHIC WORLD ONLINE'
export const FOOTER = 'YOUR OBSERVER FOR A DEEPER REALITY'

// 中央 CTA 下方的散光粒子（参考角色发丝旁的亮点：蓝白 + 红粉流光，向两侧弥散、偏右侧扩散）
export const SPARKLES = [
  { dx: 74, dy: -12, size: 1.6, color: 'rgba(255,170,190,0.75)', glow: 8, maxOp: 0.7, dur: 3.0, delay: 0.2 },
  { dx: 34, dy: -26, size: 3, color: 'rgba(124,232,255,0.9)', glow: 8, maxOp: 0.9, dur: 3.2, delay: 0.4 },
  { dx: -30, dy: -20, size: 2, color: 'rgba(120,190,255,0.8)', glow: 8, maxOp: 0.7, dur: 3.4, delay: 0.7 },
  { dx: 62, dy: -38, size: 2, color: 'rgba(220,120,160,0.85)', glow: 10, maxOp: 0.8, dur: 3.6, delay: 0.9 },
  { dx: -58, dy: -34, size: 1.8, color: 'rgba(220,120,160,0.7)', glow: 9, maxOp: 0.65, dur: 3.8, delay: 1.2 },
  { dx: 92, dy: -52, size: 2.4, color: 'rgba(124,232,255,0.8)', glow: 9, maxOp: 0.75, dur: 4.0, delay: 1.4 },
  { dx: -24, dy: -44, size: 2.2, color: 'rgba(120,190,255,0.7)', glow: 9, maxOp: 0.6, dur: 3.5, delay: 1.6 },
  { dx: 128, dy: -66, size: 2.6, color: 'rgba(124,232,255,0.7)', glow: 12, maxOp: 0.6, dur: 4.4, delay: 1.9 },
]

// 素材（public 目录）：闭眼版底图 / 睁眼红瞳版底图
export const ASSETS = {
  base: '/rcdh_base.png',
  open: '/rcdh_open.png',
}
