import { useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { worldNodes } from '@mock/worldData'

/**
 * Sandbox3D —— 世界沙盘（2.5D）。
 *
 * 只使用 CSS + Framer Motion，不引入 Three.js：
 * - 底盘：一块 rotateX(60deg) rotateZ(-15deg) 的 CSS 网格平面（纯装饰）；
 * - 节点：按 worldData 的归一化坐标投影到屏幕位置，光球 + 光柱 + 地面光环；
 * - 悬停：节点上浮，旁侧弹出信息卡（卡片 pointer-events: none，不挡点击）；
 * - 卡片业务字段全部是“待接入”占位，不编造数据。
 *
 * 投影公式与底盘保持同一组角度：
 *   1) 平面内坐标 px / py；
 *   2) 先绕 Z 轴 -15°；
 *   3) 再绕 X 轴 60°（Y 压缩为 cos60 = 0.5）；
 * 这样无需透视矩阵，节点与底盘网格始终对齐。
 */

const DEG = Math.PI / 180
const ROT_Z = -15 * DEG
const ROT_X = 60 * DEG
const PLANE_WIDTH_RATIO = 0.78
const PLANE_HEIGHT_RATIO = 0.72

function projectNode(node, width, height) {
  const planeWidth = width * PLANE_WIDTH_RATIO
  const planeHeight = height * PLANE_HEIGHT_RATIO
  const px = (node.coords.x - 0.5) * planeWidth
  const py = (node.coords.y - 0.5) * planeHeight

  const rotatedX = px * Math.cos(ROT_Z) - py * Math.sin(ROT_Z)
  const rotatedY = px * Math.sin(ROT_Z) + py * Math.cos(ROT_Z)

  return {
    x: width / 2 + rotatedX,
    y: height / 2 + rotatedY * Math.cos(ROT_X),
  }
}

/** 深度（y 越大越近）决定节点尺寸、亮度与叠放顺序。 */
function depthOf(node) {
  const depth = node.coords.y
  return {
    opacity: 0.7 + depth * 0.3,
    zIndex: 4 + Math.round(depth * 8),
    ballSize: Math.round(10 + depth * 6),
    pillarHeight: Math.round(32 + depth * 26),
  }
}

const INFO_FIELDS = ['控制势力', '常住人口', '危险等级', '关联实体']

export default function Sandbox3D() {
  const hostRef = useRef(null)
  const [size, setSize] = useState({ width: 0, height: 0 })
  const [hoveredId, setHoveredId] = useState(null)

  useEffect(() => {
    const host = hostRef.current
    if (!host) return undefined

    const measure = () => {
      const width = host.clientWidth
      const height = host.clientHeight
      setSize((previous) =>
        previous.width === width && previous.height === height
          ? previous
          : { width, height },
      )
    }

    measure()

    if (typeof ResizeObserver === 'undefined') {
      window.addEventListener('resize', measure)
      return () => window.removeEventListener('resize', measure)
    }

    const observer = new ResizeObserver(measure)
    observer.observe(host)
    return () => observer.disconnect()
  }, [])

  const placed = useMemo(() => {
    if (!size.width || !size.height) return []
    return worldNodes.map((node) => ({
      node,
      screen: projectNode(node, size.width, size.height),
      depth: depthOf(node),
    }))
  }, [size])

  const hovered = placed.find((item) => item.node.id === hoveredId) ?? null
  const cardFlip = hovered ? hovered.screen.x > size.width * 0.6 : false

  return (
    <div ref={hostRef} className="relative h-full w-full overflow-hidden">
      <style>{`
        @keyframes sandbox-grid-scan {
          0% { transform: translateY(-12%); opacity: 0; }
          18% { opacity: .55; }
          82% { opacity: .55; }
          100% { transform: translateY(12%); opacity: 0; }
        }
        @keyframes sandbox-node-breathe {
          0%, 100% { opacity: .55; }
          50% { opacity: 1; }
        }
      `}</style>

      {/* 底盘：CSS 网格平面（只做视觉，不承载点击） */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div
          className="absolute left-1/2 top-1/2"
          style={{
            width: `${PLANE_WIDTH_RATIO * 100}%`,
            height: `${PLANE_HEIGHT_RATIO * 100}%`,
            transform: 'translate(-50%, -50%) rotateX(60deg) rotateZ(-15deg)',
            backgroundImage:
              'linear-gradient(rgba(125,232,255,0.12) 1px, transparent 1px), linear-gradient(90deg, rgba(125,232,255,0.12) 1px, transparent 1px)',
            backgroundSize: '44px 44px',
            border: '1px solid rgba(125,232,255,0.2)',
            boxShadow:
              'inset 0 0 80px rgba(34,211,238,0.08), 0 0 60px rgba(34,211,238,0.06)',
            WebkitMaskImage:
              'radial-gradient(ellipse at center, #000 48%, rgba(0,0,0,0.55) 72%, transparent 92%)',
            maskImage:
              'radial-gradient(ellipse at center, #000 48%, rgba(0,0,0,0.55) 72%, transparent 92%)',
          }}
        />
        {/* 平面内的横向扫描光带（与底盘同一变换，速度很慢） */}
        <div
          className="absolute left-1/2 top-1/2"
          style={{
            width: `${PLANE_WIDTH_RATIO * 100}%`,
            height: `${PLANE_HEIGHT_RATIO * 100}%`,
            transform: 'translate(-50%, -50%) rotateX(60deg) rotateZ(-15deg)',
            overflow: 'hidden',
            clipPath: 'inset(0)',
            opacity: 0.55,
          }}
        >
          <div
            className="absolute inset-x-0 h-24"
            style={{
              background:
                'linear-gradient(180deg, transparent, rgba(125,232,255,0.12) 42%, rgba(236,254,255,0.22) 50%, rgba(125,232,255,0.12) 58%, transparent)',
              animation: 'sandbox-grid-scan 9s ease-in-out infinite',
            }}
          />
        </div>
        {/* 中心微弱引力场 */}
        <div
          className="absolute left-1/2 top-1/2 h-[46vmin] w-[46vmin] -translate-x-1/2 -translate-y-1/2 rounded-full"
          style={{
            background:
              'radial-gradient(circle, rgba(34,211,238,0.1) 0%, rgba(56,189,248,0.04) 42%, transparent 70%)',
            filter: 'blur(18px)',
          }}
        />
      </div>

      {/* 节点层（屏幕坐标，不参与底盘旋转，保证文字与点击区域清晰） */}
      {placed.map(({ node, screen, depth }) => {
        const isHovered = node.id === hoveredId
        return (
          <div
            key={node.id}
            className="absolute"
            style={{
              left: screen.x,
              top: screen.y,
              transform: 'translate(-50%, -50%)',
              zIndex: depth.zIndex,
              opacity: depth.opacity,
            }}
          >
            <motion.button
              type="button"
              aria-label={`${node.name} · 沙盘节点`}
              onMouseEnter={() => setHoveredId(node.id)}
              onMouseLeave={() => setHoveredId((current) => (current === node.id ? null : current))}
              onFocus={() => setHoveredId(node.id)}
              onBlur={() => setHoveredId((current) => (current === node.id ? null : current))}
              className="group relative block cursor-pointer focus-visible:outline-none"
              style={{
                width: Math.max(26, depth.ballSize * 3),
                height: Math.max(26, depth.ballSize * 3),
              }}
              animate={{
                y: isHovered ? -8 : 0,
                scale: isHovered ? 1.06 : 1,
              }}
              transition={{ type: 'spring', stiffness: 260, damping: 24, mass: 0.6 }}
            >
              {/* 光柱 */}
              <span
                aria-hidden
                className="pointer-events-none absolute bottom-1/2 left-1/2 w-px -translate-x-1/2"
                style={{
                  height: depth.pillarHeight,
                  background:
                    'linear-gradient(180deg, transparent 0%, rgba(125,232,255,0.25) 35%, rgba(236,254,255,0.85) 100%)',
                  boxShadow: '0 0 10px rgba(125,232,255,0.45)',
                  opacity: isHovered ? 0.95 : 0.6,
                  transition: 'opacity 240ms ease',
                }}
              />

              {/* 地面光环（压扁椭圆，与底盘 -15° 同向） */}
              <span
                aria-hidden
                className="pointer-events-none absolute left-1/2 top-1/2 rounded-full border"
                style={{
                  width: depth.ballSize * 3.2,
                  height: depth.ballSize * 1.05,
                  transform: 'translate(-50%, -50%) rotate(-15deg)',
                  borderColor: isHovered
                    ? 'rgba(125,232,255,0.55)'
                    : 'rgba(125,232,255,0.24)',
                  boxShadow: isHovered
                    ? '0 0 16px rgba(34,211,238,0.32)'
                    : '0 0 10px rgba(34,211,238,0.14)',
                  transition: 'border-color 240ms ease, box-shadow 240ms ease',
                }}
              />

              {/* 光球 */}
              <span
                aria-hidden
                className="pointer-events-none absolute left-1/2 top-1/2 rounded-full"
                style={{
                  width: depth.ballSize,
                  height: depth.ballSize,
                  marginLeft: -depth.ballSize / 2,
                  marginTop: -depth.ballSize / 2,
                  background:
                    'radial-gradient(circle at 38% 32%, rgba(236,254,255,0.95) 0%, rgba(125,232,255,0.55) 38%, rgba(8,47,73,0.5) 78%, rgba(3,15,31,0.9) 100%)',
                  boxShadow: isHovered
                    ? '0 0 16px rgba(125,232,255,0.7), 0 0 34px rgba(34,211,238,0.35)'
                    : '0 0 10px rgba(125,232,255,0.45), 0 0 22px rgba(34,211,238,0.18)',
                  animation: 'sandbox-node-breathe 5.5s ease-in-out infinite',
                  animationDelay: `${(node.coords.x + node.coords.y) * 2}s`,
                  transition: 'box-shadow 240ms ease',
                }}
              />

              {/* 节点名称 */}
              <span
                className="pointer-events-none absolute left-1/2 top-full mt-1.5 -translate-x-1/2 whitespace-nowrap font-mono text-[9px] tracking-[0.2em]"
                style={{
                  color: isHovered ? 'rgba(236,254,255,0.96)' : 'rgba(165,243,255,0.62)',
                  textShadow: isHovered
                    ? '0 0 10px rgba(125,232,255,0.7)'
                    : '0 0 8px rgba(56,189,248,0.3)',
                  transition: 'color 240ms ease, text-shadow 240ms ease',
                }}
              >
                {node.name}
              </span>
            </motion.button>
          </div>
        )
      })}

      {/* 悬停信息卡：绝对定位在节点旁，靠边时翻转到左侧 */}
      {hovered && (
        <div
          className="pointer-events-none absolute z-[12] w-44 border px-3 py-2 backdrop-blur-sm"
          style={{
            left: cardFlip ? hovered.screen.x - 22 : hovered.screen.x + 22,
            top: Math.max(
              8,
              Math.min(
                Math.max(8, size.height - 150),
                hovered.screen.y - 52,
              ),
            ),
            transform: cardFlip ? 'translateX(-100%)' : 'none',
            borderColor: 'rgba(125,232,255,0.34)',
            background: 'rgba(255,255,255,0.07)',
            boxShadow: 'inset 0 0 22px rgba(125,232,255,0.06)',
            clipPath:
              'polygon(10px 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%, 0 10px)',
          }}
        >
          <div className="flex items-center justify-between gap-3">
            <span className="whitespace-nowrap font-mono text-[7px] tracking-[0.22em] text-cyan-200/55">
              {hovered.node.code}
            </span>
            <span className="whitespace-nowrap font-mono text-[7px] tracking-[0.16em] text-cyan-100/40">
              {hovered.node.type}
            </span>
          </div>
          <p className="mt-1 whitespace-nowrap font-mono text-[11px] tracking-[0.18em] text-white/90">
            {hovered.node.name}
          </p>
          <div className="mt-2 space-y-1 border-t border-cyan-200/15 pt-1.5 font-mono text-[8px] tracking-[0.12em]">
            {INFO_FIELDS.map((label) => (
              <p key={label} className="flex justify-between gap-3 whitespace-nowrap text-white/35">
                {label}
                <span className="text-amber-200/55">待接入</span>
              </p>
            ))}
          </div>
        </div>
      )}

      {/* 数据来源标记：明确这是本地占位数据，不是真实档案 */}
      <div className="pointer-events-none absolute left-3 top-3 font-mono text-[8px] tracking-[0.2em] text-cyan-200/35">
        2.5D SANDBOX // LOCAL MOCK
      </div>
      <div className="pointer-events-none absolute bottom-3 left-3 font-mono text-[8px] tracking-[0.16em] text-white/25">
        数据源 data/mock/worldData.js · 业务字段待接入
      </div>
    </div>
  )
}
