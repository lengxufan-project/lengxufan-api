/**
 * 24 容器清单的静态定义（与派生逻辑分离，避免单文件超 200 行）。
 * 命名沿用 data/mock/chatData.js 的容器分组。
 */

export const SOURCE_META = {
  real: { label: '真实', tone: 'text-emerald-300/75', dot: 'bg-emerald-400/60' },
  derived: { label: '推导', tone: 'text-amber-300/75', dot: 'bg-amber-400/60' },
  none: { label: '未接入', tone: 'text-white/30', dot: 'bg-white/20' },
}

export const CONTAINER_GROUPS = [
  {
    id: 'A',
    name: '实体层',
    keys: ['char', 'user', 'item', 'relation', 'identity', 'ability'],
  },
  {
    id: 'B',
    name: '场景层',
    keys: ['scene', 'event', 'weather', 'time', 'place', 'gate'],
  },
  {
    id: 'C',
    name: '认知层',
    keys: ['secret', 'cognition', 'hidden', 'memory', 'intent', 'emotion'],
  },
  {
    id: 'D',
    name: '引擎层',
    keys: [
      'timeAdvancer',
      'emotionEngine',
      'reasoningEngine',
      'voiceEngine',
      'langGenerator',
      'syncEngine',
    ],
  },
]

export const CONTAINER_NAMES = {
  char: 'char · 角色',
  user: 'user · 用户',
  item: 'item · 物品',
  relation: 'relation · 关系',
  identity: 'identity · 身份',
  ability: 'ability · 能力',
  scene: 'scene · 场景',
  event: 'event · 事件',
  weather: 'weather · 天气',
  time: 'time · 时间',
  place: 'place · 地点',
  gate: 'gate · 门槛',
  secret: 'secret · 秘密',
  cognition: 'cognition · 认知',
  hidden: 'hidden · 隐层',
  memory: 'memory · 记忆',
  intent: 'intent · 意图',
  emotion: 'emotion · 情绪',
  timeAdvancer: 'timeAdvancer · 时间推进',
  emotionEngine: 'emotionEngine · 情绪引擎',
  reasoningEngine: 'reasoningEngine · 推理引擎',
  voiceEngine: 'voiceEngine · 语音引擎',
  langGenerator: 'langGenerator · 语言生成',
  syncEngine: 'syncEngine · 同步引擎',
}
