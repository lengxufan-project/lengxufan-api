import { EARTH_SLOT } from '../config/orbitModules'

/**
 * 固定方位布局（纯函数，无副作用）。
 *
 * 夜间值守第 3 步起，星球不再做动态避让 / 互相推挤，只把 config 里的
 * 归一化 slot 直接换算成像素，并做一次视口边界收拢：
 *
 *   左 = 接入世界（MODULE 01）、右 = 神经测写（MODULE 03）、下 = 创世终端 / 档案库（仅 Admin）。
 *
 * 方位在所有窗口尺寸下保持一致，只有坐标随舞台缩放；这消除了历次
 * “布局计算把星球推到别处”的不确定性。
 */

const EDGE = 12 // 星球外缘与舞台边缘的最小留白
const LABEL_SPACE = 46 // 星球上方全息标签占用的高度

const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

export function computeDepthLayout({
  width,
  height,
  earthSize,
  planetSize,
  modules = [],
}) {
  const earth = {
    x: width * EARTH_SLOT.x,
    y: height * EARTH_SLOT.y,
    size: earthSize,
    radius: earthSize / 2,
  }

  const planets = modules.map((module) => {
    const size = Math.max(30, Math.round(planetSize * module.depth.size))
    const radius = size / 2
    const minX = radius + EDGE
    const maxX = width - radius - EDGE
    const minY = radius + LABEL_SPACE
    const maxY = height - radius - EDGE

    return {
      module,
      x: clamp(width * module.slot.x, minX, maxX),
      y: clamp(height * module.slot.y, minY, maxY),
      size,
    }
  })

  return { earth, planets }
}
