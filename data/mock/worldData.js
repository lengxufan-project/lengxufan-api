/**
 * 世界沙盘 · 本地节点数据
 *
 * 用于 WorldView 的 2.5D 沙盘占位渲染：只提供节点的名称 / 编号 / 类型 / 平面坐标，
 * 不含人口、控制方等业务字段——这些字段在 UI 上统一显示“待接入”，
 * 等后端世界实体接口接通后再替换，避免用假数据冒充真实档案。
 *
 * coords.x / coords.y 为沙盘平面内的归一化坐标（0–1）：
 *   x 0 左 → 1 右；y 0 远（上） → 1 近（下）。
 * 具体投影（rotateX(60deg) rotateZ(-15deg)）由 Sandbox3D 负责。
 */
export const worldNodes = [
  {
    id: 'xinhu',
    name: '新沪',
    code: 'SECTOR // 01',
    type: '城市',
    coords: { x: 0.52, y: 0.62 },
  },
  {
    id: 'room-307',
    name: '307室',
    code: 'SECTOR // 02',
    type: '房间',
    coords: { x: 0.3, y: 0.36 },
  },
  {
    id: 'abandoned-factory',
    name: '废弃工厂',
    code: 'SECTOR // 03',
    type: '区域',
    coords: { x: 0.74, y: 0.3 },
  },
]
