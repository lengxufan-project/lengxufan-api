/**
 * 玩家状态 · 本地兜底数据
 *
 * 前端尚未接入真实玩家接口，HubHUD 从中读取观测者资料、隐藏标签、
 * 阵营倾向与世界状态。真实接口挂载位置：
 *   - GET /api/player 返回同结构数据，覆盖此对象；
 *   - 或由后端 /api/state 注入 world 字段。
 *
 * 字段说明：
 * - uid             本地会话 UID（AuthView 登录成功后亦可覆盖）
 * - faction         当前归属阵营（展示用，未接入后端判定）
 * - credits         资金余额（兑换系统接入前的本地值）
 * - online          在线状态
 * - identity        当前对外身份（初始为“普通人”）
 * - tags            隐藏行为标签：混沌 / 秩序 / 欺骗
 * - systems         系统辅助开关，已迁移到聊天顶栏
 * - world           世界状态面板兜底：天气 / 时间 / 星域 / 异能浓度
 */
export const playerData = {
  uid: 'HSC-7F2A-0913',
  name: '冷旭帆',
  faction: '观测者序列',
  level: 3,
  credits: 1280,
  online: true,
  identity: '普通人',
  tags: { chaos: 10, law: 0, deception: 5 },
  systems: { auxiliaryEnabled: false },
  world: {
    weather: '暴雨',
    weatherCode: 'RAINSTORM',
    time: '23:52',
    day: 1,
    period: '深夜',
    realm: '内环 · 第七区',
    link: '稳定',
    aether: 62,
    aetherLabel: '高浓度',
  },
}
