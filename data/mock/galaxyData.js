/**
 * 中枢大厅 · 宏观模块数据（固定方位版）
 *
 * 三个宏观模块不再沿 360° 轨道公转，而是固定在屏幕三个方位：
 * - chat      左中（LINK）
 * - cognition 右中（SCAN）
 * - archive   正下（ARCHIVE）
 *
 * 这里只描述“有哪些模块、在哪个方位、处于什么状态、用什么色调”，
 * 不包含布局实现与交互。HubView 只负责读取 position 渲染。
 *
 * 字段说明：
 * - id            模块标识，HubView 用它匹配跳转回调
 * - code          全息编号
 * - name          模块名称
 * - desc          悬浮时展示的模块说明
 * - status        active（发光、可进入）| locked（灰暗残骸、未激活）
 * - position      CSS 绝对定位百分比：{ left, top }
 * - tone          行星配色（cyan / blue / violet），可选
 */
export const orbitNodes = [
  {
    id: 'chat',
    code: 'MODULE // 01',
    name: '心理交锋',
    desc: '建立连线，解析目标心理与意图',
    status: 'active',
    position: { left: '15%', top: '47%' },
    tone: 'cyan',
  },
  {
    id: 'cognition',
    code: 'MODULE // 02',
    name: '异变监测',
    desc: '查看宿主行为倾向与阵营判定',
    status: 'active',
    position: { left: '85%', top: '47%' },
    tone: 'blue',
  },
  {
    id: 'archive',
    code: 'MODULE // 03',
    name: '设定档案库',
    desc: '查阅世界规则、种族势力与角色档案',
    status: 'active',
    position: { left: '50%', top: '93%' },
    tone: 'violet',
  },
]
