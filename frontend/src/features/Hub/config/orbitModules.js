import { Archive, Brain, Radar, Terminal } from 'lucide-react'

/**
 * 中枢大厅 · 模块配置（固定方位版）。
 *
 * 入口定义只在这里维护，HubView / DeepField / PlanetNode 都不写死模块。
 *
 * - id        业务标识，HubView 用它匹配既有跳转回调（不改 stage 契约）
 * - name      展示名称
 * - icon      lucide 图标组件
 * - status    active（可进入）| locked（灰暗、只提示）
 * - tier      inner（前景/中景可点击）| deep（最远深空、不可点击，见 DeepField 的装饰星）
 * - slot      舞台归一化坐标（0–1），固定方位：左 / 右 / 下
 * - depth     景深参数：size 为 planetSize 的倍数，blur 为景深模糊，opacity 为亮度，z 为层级
 *             （Phase 1 起三颗星球统一 blur 4px / opacity 0.3，焦点收归中心地球）
 * - enterFrom 入场方向（up / down），用于 stagger 滑入
 * - code / desc / tone   全息编号、悬停说明、行星配色
 * - adminOnly  true 时仅管理员视角渲染
 * - lockedHint 锁定态点击提示
 *
 * 夜间值守第 3 步：方向由 slot 固定为「左 = 接入世界 / 右 = 神经测写 / 下 = 创世终端与档案库」，
 * depthLayout 不再做地球避让或星球间推挤，方位在任意尺寸下保持稳定。
 */
export const orbitModules = [
  {
    id: 'chat',
    code: 'MODULE // 01',
    name: '接入世界',
    desc: '选择目标角色，建立意识链接',
    icon: Brain,
    status: 'active',
    tier: 'inner',
    slot: { x: 0.2, y: 0.5 },
    depth: { size: 0.9, blur: 4, opacity: 0.3, z: 34 },
    enterFrom: 'down',
    tone: 'cyan',
  },
  {
    id: 'cognition',
    code: 'MODULE // 03',
    name: '神经测写',
    desc: '查看宿主行为倾向与阵营判定',
    icon: Radar,
    status: 'active',
    tier: 'inner',
    slot: { x: 0.8, y: 0.5 },
    depth: { size: 0.66, blur: 4, opacity: 0.3, z: 14 },
    enterFrom: 'up',
    tone: 'blue',
  },
  {
    id: 'console',
    code: 'MODULE // 02',
    name: '创世终端',
    desc: '仅限管理员 · 世界树 / 矩阵 / 规则',
    icon: Terminal,
    status: 'active',
    adminOnly: true,
    tier: 'inner',
    slot: { x: 0.5, y: 0.88 },
    depth: { size: 0.8, blur: 4, opacity: 0.3, z: 22 },
    enterFrom: 'up',
    tone: 'violet',
  },
  {
    id: 'archive',
    code: 'MODULE // 04',
    name: '档案库',
    desc: '仅限管理员 · 实体档案与数据接入',
    icon: Archive,
    status: 'active',
    adminOnly: true,
    tier: 'inner',
    slot: { x: 0.25, y: 0.87 },
    depth: { size: 0.6, blur: 4, opacity: 0.3, z: 18 },
    enterFrom: 'up',
    tone: 'amber',
  },
]

/** 中心地球：居中偏上，为下方「创世纪」留出纵深空间。 */
export const EARTH_SLOT = { x: 0.5, y: 0.44 }

/**
 * 背景固定位置的两颗暗星（夜间值守第 3 步）。
 *
 * - 悬停提示「未解锁」，点击无反应（不是按钮，也不触发任何跳转）；
 * - 纯背景观感，不参与模块计数与 ACTIVE 统计。
 */
export const deepLockedStars = [
  {
    id: 'deep-secret',
    name: '异能者秘境',
    code: 'SECTOR // X-01',
    slot: { x: 0.34, y: 0.12 },
    size: 0.16,
  },
  {
    id: 'deep-cultivation',
    name: '修仙系统',
    code: 'SECTOR // X-02',
    slot: { x: 0.68, y: 0.1 },
    size: 0.14,
  },
]
