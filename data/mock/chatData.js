// 数据契约：模拟未来 Flask 后端吐出的真实 JSON —— 「心智推演中台」24 容器
// 重构目标：抛弃树状侧边栏，回归纯净聊天 + 沉浸式单轮溯源。
// 结构：
//   messages[]   聊天流（带时间戳 / 角色即可判断头像方向）
//   traceData{}  按 turnId 索引，每轮含四组(A/B/C/D)，每组 6 个容器 == 24 容器
//
//   24 容器命名（每组 6 个）：
//   A组 实体认知：角色容器 / 用户容器 / 物品容器 / 关系网容器 / 身份核心 / 能力档位
//   B组 场景事件：场景容器 / 事件容器 / 天气容器 / 时间容器 / 地点容器 / 门禁容器
//   C组 认知与秘密：秘密容器 / 认知容器 / 隐藏身份容器 / 记忆容器 / 意图容器 / 情绪容器
//   D组 机制：时间推进器 / 情绪引擎 / 推理引擎 / 声纹比对引擎 / 语言生成器 / 状态同步器

const GROUPS = [
  { id: 'group-A', name: 'A组 实体认知', shortName: 'A组' },
  { id: 'group-B', name: 'B组 场景事件', shortName: 'B组' },
  { id: 'group-C', name: 'C组 认知与秘密', shortName: 'C组' },
  { id: 'group-D', name: 'D组 机制', shortName: 'D组' },
]

// 每个容器：key（唯一）/ name / label / status（active 绿点 · secret 红点）
const NODES = {
  'group-A': [
    { key: 'char', name: '角色容器', label: '冷旭帆', status: 'active' },
    { key: 'user', name: '用户容器', label: '陆银', status: 'secret' },
    { key: 'item', name: '物品容器', label: '门禁卡', status: 'active' },
    { key: 'relation', name: '关系网容器', label: '旧识', status: 'active' },
    { key: 'identity', name: '身份核心', label: '住客', status: 'active' },
    { key: 'ability', name: '能力档位', label: '观察力S', status: 'active' },
  ],
  'group-B': [
    { key: 'scene', name: '场景容器', label: '307室', status: 'active' },
    { key: 'event', name: '事件容器', label: '大雨停电', status: 'active' },
    { key: 'weather', name: '天气容器', label: '暴雨', status: 'active' },
    { key: 'time', name: '时间容器', label: '深夜', status: 'active' },
    { key: 'place', name: '地点容器', label: '7楼', status: 'active' },
    { key: 'gate', name: '门禁容器', label: '门禁', status: 'active' },
  ],
  'group-C': [
    { key: 'secret', name: '秘密容器', label: '关于左肩旧伤', status: 'secret' },
    { key: 'cognition', name: '认知容器', label: '认知', status: 'active' },
    { key: 'hidden', name: '隐藏身份容器', label: '财阀继承人', status: 'secret' },
    { key: 'memory', name: '记忆容器', label: '记忆', status: 'active' },
    { key: 'intent', name: '意图容器', label: '意图', status: 'active' },
    { key: 'emotion', name: '情绪容器', label: '情绪', status: 'active' },
  ],
  'group-D': [
    { key: 'timeAdvancer', name: '时间推进器', label: '时间', status: 'active' },
    { key: 'emotionEngine', name: '情绪引擎', label: '情绪', status: 'active' },
    { key: 'reasoningEngine', name: '推理引擎', label: '推理', status: 'active' },
    { key: 'voiceEngine', name: '声纹比对引擎', label: '声纹', status: 'active' },
    { key: 'langGenerator', name: '语言生成器', label: '语言', status: 'active' },
    { key: 'syncEngine', name: '状态同步器', label: '状态', status: 'active' },
  ],
}

// 依据容器 key 生成 { details, data }，ctx 携带每轮的差异上下文
function makeDetail(key, ctx) {
  switch (key) {
    case 'char':
      return { details: '自我：冷旭帆，307室住客，警觉而克制，习惯先观察再回应。', data: { self: '冷旭帆', role: '住客', status: 'active' } }
    case 'user':
      return { details: '对象：陆银，隐藏身份为财阀继承人，来意未明。', data: { user: '陆银', hidden: '财阀继承人', status: 'secret' } }
    case 'item':
      return { details: '持有物品：门禁卡（307室）、眼镜、手机已关机。', data: { items: ['门禁卡', '眼镜', '手机(关机)'] } }
    case 'relation':
      return { details: `关系：旧识，信任度 ${ctx.trust}，情绪值 ${ctx.mood}。`, data: { relation: '旧识', trust: ctx.trust, mood: ctx.mood } }
    case 'identity':
      return { details: '核心身份：住客，不轻易表露真实立场。', data: { identity: '住客', stance: '中立' } }
    case 'ability':
      return { details: '能力档位：观察力 S，共情 B，行动力 A。', data: { observation: 'S', empathy: 'B', action: 'A' } }

    case 'scene':
      return { details: `场景：307室，${ctx.time}，暴雨停电。`, data: { location: '307室', time: ctx.time, weather: '暴雨' } }
    case 'event':
      return { details: '事件：暴雨导致停电，电梯停在 7 楼，备用电源已启动。', data: { event: '大雨停电', trigger: '暴雨' } }
    case 'weather':
      return { details: '天气：暴雨 · 雷声，能见度低。', data: { weather: '暴雨', level: '橙色预警' } }
    case 'time':
      return { details: `时间线：${ctx.time}，深夜时段。`, data: { time: ctx.time, period: '深夜' } }
    case 'place':
      return { details: '地点：7 楼 307 室，门禁备用电源已启动。', data: { floor: 7, room: '307室' } }
    case 'gate':
      return { details: '门禁：被推开，声纹比对待确认。', data: { door: '开启', access: '待确认' } }

    case 'secret':
      return { details: '秘密：关于左肩旧伤，披露策略 never，永不主动公开。', data: { secret: '关于左肩旧伤', disclosure_policy: 'never' } }
    case 'cognition':
      return { details: '认知：已知我是冷旭帆、对方是陆银；未知其真实来意。', data: { known: ['我是冷旭帆', '对方是陆银'], unknown: ['真实来意'] } }
    case 'hidden':
      return { details: '隐藏身份：财阀继承人（红点·保密信息）。', data: { target: '陆银', hidden: '财阀继承人' } }
    case 'memory':
      return { details: '记忆：未闭合话题——「那天没说完的事」。', data: { memory: '那天没说完的事', closed: false } }
    case 'intent':
      return { details: '意图：两条候选——旧事重提 or 躲避暴雨。', data: { candidates: ['旧事重提', '躲避暴雨'] } }
    case 'emotion':
      return { details: `情绪：calm，情绪值 ${ctx.mood}。`, data: { emotion: 'calm', mood: ctx.mood } }

    case 'timeAdvancer':
      return { details: '时间推进：1x，未锁定，可由操作者手动推进。', data: { speed: '1x', locked: false } }
    case 'emotionEngine':
      return { details: '情绪引擎：在线，当前 calm，无心跳异常。', data: { emotion: 'calm', heartbeat: false } }
    case 'reasoningEngine':
      return { details: '推理引擎：实体→场景→推理，同步模式。', data: { mode: 'synchronous', pipeline: 'entity → context → reasoning' } }
    case 'voiceEngine':
      return { details: '声纹比对：「陆银」成功对齐，置信度 0.98。', data: { target: '陆银', confidence: 0.98 } }
    case 'langGenerator':
      return { details: '语言生成：克制、短句、留白风格。', data: { style: '克制短句', mode: 'dialogue' } }
    case 'syncEngine':
      return { details: '状态同步：entities/context 已合并。', data: { merged: true, dirty: false } }
    default:
      return { details: '', data: {} }
  }
}

// ---- user_intent 结构化工具 ----
// user_intent 采用结构化对象 { surface, motive, inference }
// 兼容旧版字符串：字符串整体视为【表层意图】
export function normalizeIntent(intent) {
  if (!intent) return { surface: '', motive: '', inference: '' }
  if (typeof intent === 'string') return { surface: intent, motive: '', inference: '' }
  return {
    surface: typeof intent.surface === 'string' ? intent.surface : '',
    motive: typeof intent.motive === 'string' ? intent.motive : '',
    inference: typeof intent.inference === 'string' ? intent.inference : '',
  }
}

// 判断某轮是否已批注：user_intent 存在且至少一个字段非空
export function hasIntent(intent) {
  const i = normalizeIntent(intent)
  return Boolean(i.surface.trim() || i.motive.trim() || i.inference.trim())
}

// 结构化为纯文本（用于展示 / 导出）
export function intentToPlain(intent) {
  const i = normalizeIntent(intent)
  const lines = []
  if (i.surface.trim()) lines.push(`[ 表层意图 ]\n${i.surface.trim()}`)
  if (i.motive.trim()) lines.push(`[ 深层动机 ]\n${i.motive.trim()}`)
  if (i.inference.trim()) lines.push(`[ 对AI的推断 ]\n${i.inference.trim()}`)
  return lines.join('\n')
}

// 生成某一轮的 4 组 × 6 容器 = 24 容器
export function buildTurnTrace(turnId, turnLabel, ctx = {}) {
  const _ctx = {
    self: '冷旭帆',
    user: '陆银',
    time: '23:54',
    trust: 0.35,
    mood: 0.56,
    ...ctx,
  }
  const groups = GROUPS.map((group) => ({
    id: group.id,
    name: group.name,
    shortName: group.shortName,
    nodes: NODES[group.id].map((n) => {
      const { details, data } = makeDetail(n.key, _ctx)
      return {
        id: `${group.id}.${n.key}`,
        name: n.name,
        label: n.label,
        status: n.status,
        details,
        data,
      }
    }),
  }))
  return {
    turnId,
    turnLabel,
    groups,
    // Delta First：本轮 AI 认知变动 + 候选推测 + 用户意图标注（对比面板数据源）
    delta_ai: ctx.delta_ai || [],
    candidates_ai: ctx.candidates_ai || [],
    user_intent: normalizeIntent(ctx.user_intent),
  }
}

// 初始三轮溯源（每轮 24 容器，信任/情绪逐轮推进）
// 每轮额外携带 delta_ai（AI 认知变动）/ candidates_ai（候选推测链）/ user_intent（用户意图标注）
const traceData = {
  'turn-1': buildTurnTrace('turn-1', '第 1 轮', {
    time: '23:52', trust: 0.2, mood: 0.5,
    delta_ai: [
      { container: '关系容器', old: '陌生人', new: '旧识' },
      { container: '情绪引擎', old: 'calm', new: 'alert' },
      { container: '意图容器', old: '未明确', new: '躲避暴雨' },
    ],
    candidates_ai: [
      { text: '陆银深夜来访是为躲避暴雨', confidence: 0.7 },
      { text: '陆银另有隐情，来意不明', confidence: 0.3 },
    ],
    user_intent: {
      surface: '我真的是因为大雨走错路了。',
      motive: '想先自然开口，试探他是否还愿意信我。',
      inference: '他推眼镜的动作是在审视我，克制但没赶人。',
    },
  }),
  'turn-2': buildTurnTrace('turn-2', '第 2 轮', {
    time: '23:54', trust: 0.35, mood: 0.56,
    delta_ai: [
      { container: '关系容器', old: '旧识·低信任', new: '旧识·信任回升' },
      { container: '情绪引擎', old: 'alert', new: 'calm' },
      { container: '记忆容器', old: '未激活', new: '那天没说完的事' },
    ],
    candidates_ai: [
      { text: '陆银在试探我的态度', confidence: 0.6 },
      { text: '陆银真的走错路了', confidence: 0.4 },
    ],
    user_intent: {
      surface: '走错了几次路、手机也没电，只是想先避避雨。',
      motive: '把重逢包装成巧合，掩饰我是专程来找他。',
      inference: '他主动确认我的名字，说明他记得我，也在确认身份。',
    },
  }),
  'turn-3': buildTurnTrace('turn-3', '第 3 轮', {
    time: '23:58', trust: 0.5, mood: 0.63,
    delta_ai: [
      { container: '关系容器', old: '旧识·信任回升', new: '旧识·动摇' },
      { container: '秘密容器', old: '未触发', new: '左肩旧伤' },
      { container: '意图容器', old: '躲避暴雨', new: '旧事重提' },
    ],
    candidates_ai: [
      { text: '陆银想旧事重提', confidence: 0.55 },
      { text: '陆银仍只是来躲雨', confidence: 0.45 },
    ],
    user_intent: {
      surface: '都有。你……还愿意信我吗？',
      motive: '试探他对我的态度有没有变，同时给自己留退路。',
      inference: '他把话题推回给我、逼我说出真正原因，是在反将一军。',
    },
  }),
}

// 前端 Mock 的自动回复（用户发消息后 1 秒回一句）
export const AUTO_REPLIES = [
  { text: '（沉默片刻）我信你，但我需要你告诉我，你来找我的真正原因。', action: '信任评估 · 追问真实来意' },
  { text: '（推了推眼镜）既然来了，就把话说清楚。', action: '关系帧推进 · 关闭试探' },
  { text: '（望向窗外的雨）有些事，说出口就回不了头了。', action: '环境共情 · 施加压力' },
]

export const chatData = {
  messages: [
    { id: 'm1', turnId: 'turn-1', role: 'user', name: '陆银', text: '旭帆，门口雨太大，先让我进去。', time: '23:52' },
    { id: 'm2', turnId: 'turn-1', role: 'ai', name: '冷旭帆', text: '（推眼镜）门没锁。你晚了十七分钟。', time: '23:52' },
    { id: 'm3', turnId: 'turn-2', role: 'user', name: '陆银', text: '抱歉，走错了几次路，手机也没电了。', time: '23:54' },
    { id: 'm4', turnId: 'turn-2', role: 'ai', name: '冷旭帆', text: '（抬眼打量）你叫陆银，对吧。', time: '23:54' },
    { id: 'm5', turnId: 'turn-3', role: 'user', name: '陆银', text: '都有。你……还愿意信我吗？', time: '23:58' },
  ],
  traceData,
}