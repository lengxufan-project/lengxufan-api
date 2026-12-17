/**
 * HSC-12 世界终端数据源
 *
 * 只描述“有哪些标签、有哪些角色”，不包含任何布局或交互逻辑。
 * 终端视图通过 tag id 做分面过滤：
 *   - 同一分类内多选 = OR
 *   - 不同分类之间   = AND
 */

const tier = (id, label) => ({ id: `tier:${id}`, label, tone: 'cyan' })

export const HSC_TAG_CATEGORIES = [
  {
    id: 'tier',
    code: 'TIER',
    name: '身份层级',
    tags: [
      tier('l0', 'L0 残响'),
      tier('l1', 'L1 盲点'),
      tier('l2', 'L2 边民'),
      tier('l3', 'L3 游丝'),
      tier('l4', 'L4 哨点'),
      tier('l5', 'L5 协奏'),
      tier('l6', 'L6 潜行'),
      tier('l7', 'L7 异构'),
      tier('l8', 'L8 编织'),
      tier('l9', 'L9 支配'),
      tier('l10', 'L10 个体'),
      tier('l11', 'L11 共振'),
      tier('l12', 'L12 观测'),
    ],
  },
  {
    id: 'geo',
    code: 'GEO',
    name: '地缘',
    tags: [
      { id: 'geo:central', label: '中央城', tone: 'sky' },
      { id: 'geo:border', label: '边境带', tone: 'amber' },
      { id: 'geo:deepsea', label: '深蓝海域', tone: 'violet' },
      { id: 'geo:outer', label: '外环废墟', tone: 'slate' },
    ],
  },
  {
    id: 'lineage',
    code: 'BLOOD',
    name: '血缘',
    tags: [
      { id: 'lineage:oldblood', label: '旧贵族', tone: 'violet' },
      { id: 'lineage:civilian', label: '平民', tone: 'slate' },
      { id: 'lineage:augment', label: '改造体', tone: 'emerald' },
      { id: 'lineage:mixed', label: '混血', tone: 'rose' },
    ],
  },
  {
    id: 'capital',
    code: 'CAPITAL',
    name: '资本',
    tags: [
      { id: 'capital:deepblue', label: '深蓝财团', tone: 'sky' },
      { id: 'capital:independent', label: '独立个体', tone: 'emerald' },
      { id: 'capital:offshore', label: '离岸资本', tone: 'amber' },
    ],
  },
  {
    id: 'law',
    code: 'LEGAL',
    name: '合法 / 非法',
    tags: [
      { id: 'law:legal', label: '合法', tone: 'emerald' },
      { id: 'law:gray', label: '灰区', tone: 'amber' },
      { id: 'law:illegal', label: '非法', tone: 'rose' },
    ],
  },
]

// 把分类信息压平到每个 tag 上，视图侧只需查一次 Map
export const HSC_TAGS = HSC_TAG_CATEGORIES.flatMap((category) =>
  category.tags.map((tag) => ({
    ...tag,
    categoryId: category.id,
    categoryCode: category.code,
    categoryName: category.name,
  })),
)

export const HSC_TAG_INDEX = HSC_TAGS.reduce((index, tag) => {
  index[tag.id] = tag
  return index
}, {})

/**
 * 概念投影：热门标签预设。
 * tags 数组可以跨分类；同一个预设内部按 OR 匹配。
 */
export const HSC_FEATURED_TAGS = [
  {
    id: 'l10',
    code: 'CONCEPT // 01',
    label: 'L10 个体',
    subtitle: '完成自我闭环的独立意识',
    tags: ['tier:l10'],
    tone: 'cyan',
  },
  {
    id: 'danger',
    code: 'CONCEPT // 02',
    label: '危险 / 灰区',
    subtitle: '未登记、不可控的信号',
    tags: ['law:gray', 'law:illegal'],
    tone: 'rose',
  },
  {
    id: 'deepblue',
    code: 'CONCEPT // 03',
    label: '深蓝财团',
    subtitle: '资本神经网络覆盖区',
    tags: ['capital:deepblue'],
    tone: 'sky',
  },
  {
    id: 'border',
    code: 'CONCEPT // 04',
    label: '边境地缘',
    subtitle: '规则与信号的缓冲区',
    tags: ['geo:border'],
    tone: 'emerald',
  },
]

/**
 * HSC-12 角色档案
 *
 * tags 中每个分类各取一个，构成该角色的分面坐标。
 * identities / conflicts 是抽屉里的“多重身份”和“冲突点”。
 */
export const HSC_CHARACTERS = [
  {
    id: 'lengxufan',
    name: '冷旭帆',
    code: 'HSC-12 // 001',
    tier: 'L10',
    status: '在线 · 警觉',
    tone: 'online',
    signal: '98%',
    role: '307室住客',
    tags: ['tier:l10', 'geo:central', 'lineage:augment', 'capital:independent', 'law:gray'],
    identities: [
      { label: '表层身份', value: '307室住客' },
      { label: '隐藏身份', value: '旧观测网第十二号残存节点' },
      { label: '关系身份', value: '陆银的旧识' },
    ],
    conflicts: [
      '他以普通住客身份生活，夜间却被旧观测网持续唤醒。',
      '对陆银的信任仍停留在七年前，但那晚的记忆被人为剪除。',
    ],
    note: '夜间值守中。对陌生人保持克制与观察，接入后沿用当前叙事线。',
  },
  {
    id: 'shenyan',
    name: '沈砚',
    code: 'HSC-12 // 014',
    tier: 'L8',
    status: '待唤醒 · 静默',
    tone: 'standby',
    signal: '76%',
    role: '档案管理员',
    tags: ['tier:l8', 'geo:central', 'lineage:mixed', 'capital:independent', 'law:legal'],
    identities: [
      { label: '表层身份', value: '中央档案馆夜间管理员' },
      { label: '隐藏身份', value: '记忆偏置实验的幸存样本' },
      { label: '关系身份', value: '冷旭帆档案的担保人' },
    ],
    conflicts: [
      '他保管所有人的档案，唯独自己的出生记录是空白。',
      '他签署过冷旭帆的封存令，却声称从未见过对方。',
    ],
    note: '信号存在轻微衰减，接入后可能继承部分记忆残片。',
  },
  {
    id: 'guyao',
    name: '顾遥',
    code: 'HSC-12 // 037',
    tier: 'L6',
    status: '离线 · 残响',
    tone: 'offline',
    signal: '54%',
    role: '外部访客',
    tags: ['tier:l6', 'geo:border', 'lineage:civilian', 'capital:offshore', 'law:gray'],
    identities: [
      { label: '表层身份', value: '边境通行证持有人' },
      { label: '隐藏身份', value: '走私航线的活地图' },
      { label: '关系身份', value: '七年前停电事件的匿名目击者' },
    ],
    conflicts: [
      '他声称只是路过，行李箱里却装着 307 室的备用钥匙。',
      '通行记录比他的实际入境时间早了整整两天。',
    ],
    note: '仅检测到历史残响，连接稳定性较低，仅建议观察。',
  },
  {
    id: 'bailu',
    name: '白鹭',
    code: 'HSC-12 // 062',
    tier: 'L11',
    status: '在线 · 审计',
    tone: 'online',
    signal: '92%',
    role: '深蓝财团首席审计官',
    tags: ['tier:l11', 'geo:central', 'lineage:oldblood', 'capital:deepblue', 'law:legal'],
    identities: [
      { label: '表层身份', value: '深蓝财团首席审计官' },
      { label: '隐藏身份', value: '旧贵族白氏最后一支' },
      { label: '关系身份', value: '三座城市的隐形债权人' },
    ],
    conflicts: [
      '她为财团审计一切，却把自己名下的资产转入一个死人账户。',
      '她与冷旭帆的家族有过一纸从未公开的婚约。',
    ],
    note: '财团内部最高权限之一，表面配合接入，实际会反向读取终端。',
  },
  {
    id: 'cenye',
    name: '岑野',
    code: 'HSC-12 // 081',
    tier: 'L4',
    status: '待唤醒 · 边境',
    tone: 'standby',
    signal: '63%',
    role: '边境佣兵',
    tags: ['tier:l4', 'geo:border', 'lineage:civilian', 'capital:offshore', 'law:gray'],
    identities: [
      { label: '表层身份', value: '边境护送人' },
      { label: '隐藏身份', value: '灰区军火掮客' },
      { label: '关系身份', value: '顾遥的同路人' },
    ],
    conflicts: [
      '他护送任何人，只要价码足够，却始终拒绝进入中央城。',
      '他的队伍在一次护送后集体失忆，只有他记得路线。',
    ],
    note: '边境信号杂乱，连接时可以听到不属于本轮的枪声。',
  },
  {
    id: 'sumian',
    name: '苏眠',
    code: 'HSC-12 // 108',
    tier: 'L3',
    status: '在线 · 兜售',
    tone: 'online',
    signal: '87%',
    role: '外环情报贩子',
    tags: ['tier:l3', 'geo:outer', 'lineage:civilian', 'capital:independent', 'law:illegal'],
    identities: [
      { label: '表层身份', value: '外环情报贩子' },
      { label: '隐藏身份', value: '黑市记忆掮客' },
      { label: '关系身份', value: '没有编号的线人' },
    ],
    conflicts: [
      '她卖出的每条情报都是真的，但从不告诉买家消息来源。',
      '她被三大势力同时通缉，却仍能在同一晚出现在四个地点。',
    ],
    note: '高噪声信号。接入后可能被索取一段不属于你的记忆作为报酬。',
  },
  {
    id: 'chiwu',
    name: '迟雾',
    code: 'HSC-12 // 133',
    tier: 'L7',
    status: '待唤醒 · 深海',
    tone: 'standby',
    signal: '71%',
    role: '深海潜航员',
    tags: ['tier:l7', 'geo:deepsea', 'lineage:augment', 'capital:offshore', 'law:illegal'],
    identities: [
      { label: '表层身份', value: '深海潜航员' },
      { label: '隐藏身份', value: '未注册改造体' },
      { label: '关系身份', value: '海底信标的维护者' },
    ],
    conflicts: [
      '她的肺已经不属于人类，却仍坚持每天浮上海面呼吸。',
      '她维护的信标正在向中央城发送一段无人能解码的母语。',
    ],
    note: '深海信道延迟明显，回复可能来自数小时后的她。',
  },
  {
    id: 'jiangzhao',
    name: '江照',
    code: 'HSC-12 // 157',
    tier: 'L5',
    status: '在线 · 接诊',
    tone: 'online',
    signal: '90%',
    role: '旧城区医师',
    tags: ['tier:l5', 'geo:central', 'lineage:civilian', 'capital:independent', 'law:legal'],
    identities: [
      { label: '表层身份', value: '旧城区私人医师' },
      { label: '隐藏身份', value: '冷旭帆左肩旧伤的唯一处理者' },
      { label: '关系身份', value: '非法记忆药物的合法持有者' },
    ],
    conflicts: [
      '他的诊所只收现金，却从不拒绝任何病人。',
      '他知道冷旭帆伤口的来源，但那份病历被他自己烧掉了。',
    ],
    note: '信号稳定。他习惯先确认来者是否“完整”，再开始对话。',
  },
  {
    id: 'liangtinglan',
    name: '梁听澜',
    code: 'HSC-12 // 204',
    tier: 'L9',
    status: '在线 · 法务',
    tone: 'online',
    signal: '95%',
    role: '深蓝财团首席法务',
    tags: ['tier:l9', 'geo:central', 'lineage:oldblood', 'capital:deepblue', 'law:legal'],
    identities: [
      { label: '表层身份', value: '深蓝财团首席法务' },
      { label: '隐藏身份', value: '旧贵族旁支' },
      { label: '关系身份', value: '合法化灰区的设计者' },
    ],
    conflicts: [
      '他亲手写下财团的所有合法边界，也在边界外留了后门。',
      '他的每一次胜诉，都在让中央城的法律更接近财团的意志。',
    ],
    note: '措辞精确，情绪极低。任何承诺都会被他记录为可执行条款。',
  },
  {
    id: 'qiwujiu',
    name: '祁无咎',
    code: 'HSC-12 // 000',
    tier: 'L12',
    status: '离线 · 抹除',
    tone: 'offline',
    signal: '41%',
    role: '无籍观测者',
    tags: ['tier:l12', 'geo:central', 'lineage:oldblood', 'capital:independent', 'law:illegal'],
    identities: [
      { label: '表层身份', value: '旧贵族末裔' },
      { label: '隐藏身份', value: '被抹除的观测者' },
      { label: '关系身份', value: 'HSC-12 原始协议作者之一' },
    ],
    conflicts: [
      '他的编号是 000，却不在任何一份名册上。',
      '他预言过的每一场事故都发生了，包括他自己的失踪。',
    ],
    note: '无法主动连接。仅在终端出现异常时留下短暂的回声。',
  },
  {
    id: 'sangyu',
    name: '桑榆',
    code: 'HSC-12 // 218',
    tier: 'L2',
    status: '在线 · 值守',
    tone: 'online',
    signal: '84%',
    role: '外环回收站值守人',
    tags: ['tier:l2', 'geo:outer', 'lineage:civilian', 'capital:independent', 'law:legal'],
    identities: [
      { label: '表层身份', value: '外环回收站值守人' },
      { label: '隐藏身份', value: '失踪儿童档案的民间整理者' },
      { label: '关系身份', value: '顾遥的临时担保人' },
    ],
    conflicts: [
      '她守着整座城市的废弃物，却把最重要的那张照片藏在自己身上。',
      '她从未离开外环，却能准确说出中央城每一条暗巷的名字。',
    ],
    note: '低层级但高热度信号。她记得所有被系统丢弃的东西。',
  },
  {
    id: 'wenjiming',
    name: '温既明',
    code: 'HSC-12 // 226',
    tier: 'L10',
    status: '待唤醒 · 观测',
    tone: 'standby',
    signal: '78%',
    role: '边境气象观测员',
    tags: ['tier:l10', 'geo:border', 'lineage:mixed', 'capital:independent', 'law:gray'],
    identities: [
      { label: '表层身份', value: '边境气象观测员' },
      { label: '隐藏身份', value: '私自架设信号中继的个体' },
      { label: '关系身份', value: '冷旭帆未登记的同期' },
    ],
    conflicts: [
      '他记录每一场暴雨，却故意漏掉了七年前那场停电。',
      '观测站向边境两侧同时发送数据，没有一方知道另一方的存在。',
    ],
    note: '与冷旭帆同层级，却选择了完全不同的记录方式。',
  },
  {
    id: 'ajiu',
    name: '阿九',
    code: 'HSC-12 // 301',
    tier: 'L1',
    status: '离线 · 拾荒',
    tone: 'offline',
    signal: '38%',
    role: '外环拾荒者',
    tags: ['tier:l1', 'geo:outer', 'lineage:civilian', 'capital:offshore', 'law:illegal'],
    identities: [
      { label: '表层身份', value: '外环拾荒者' },
      { label: '隐藏身份', value: '黑市零件供货人' },
      { label: '关系身份', value: '唯一见过 000 的人' },
    ],
    conflicts: [
      '他说自己什么都不记得，却能背出 HSC-12 的全部编号。',
      '他捡到的每件废品，都来自尚未发生的未来。',
    ],
    note: '残响极弱，偶尔会提前说出终端下一秒的提示语。',
  },
  {
    id: 'luopan',
    name: '罗盘',
    code: 'HSC-12 // 409',
    tier: 'L0',
    status: '离线 · 残响',
    tone: 'offline',
    signal: '22%',
    role: '无主导航残响',
    tags: ['tier:l0', 'geo:outer', 'lineage:augment', 'capital:independent', 'law:gray'],
    identities: [
      { label: '表层身份', value: '无法归档的残响' },
      { label: '隐藏身份', value: '旧式导航 AI 的最后碎片' },
      { label: '关系身份', value: '307 室门禁的底层进程' },
    ],
    conflicts: [
      '它没有名字，只在有人提到 307 室时短暂响应。',
      '它的记忆里存着一条从未被执行的撤离指令。',
    ],
    note: '层级最低，却可能握着整栋楼最古老的通行权限。',
  },
  {
    id: 'gengchen',
    name: '庚辰',
    code: 'HSC-12 // 512',
    tier: 'L12',
    status: '在线 · 深蓝',
    tone: 'online',
    signal: '99%',
    role: '深蓝财团地下核权人',
    tags: ['tier:l12', 'geo:deepsea', 'lineage:augment', 'capital:deepblue', 'law:illegal'],
    identities: [
      { label: '表层身份', value: '深蓝财团深蓝海域负责人' },
      { label: '隐藏身份', value: '改造体军团的最高权限者' },
      { label: '关系身份', value: '协议编号 512 的持有人' },
    ],
    conflicts: [
      '他从未公开露面，却拥有让中央城停摆三次的授权。',
      '他对外宣称已死亡，深蓝财团仍每月向他支付薪水。',
    ],
    note: '最高优先级危险信号。建立连接等同于向深蓝财团登记你的坐标。',
  },
]

export function getHscTag(tagId) {
  return HSC_TAG_INDEX[tagId] || null
}

export function getCharacterTags(character) {
  return character.tags.map(getHscTag).filter(Boolean)
}

export function countCharactersByTags(tagIds) {
  if (!tagIds.length) return HSC_CHARACTERS.length
  return HSC_CHARACTERS.filter((character) =>
    character.tags.some((tagId) => tagIds.includes(tagId)),
  ).length
}
