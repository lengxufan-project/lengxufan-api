import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Lock } from 'lucide-react'

/** 行星配色与贴图。tone 只负责选色 / 选图，不参与布局。 */
const PALETTES = {
  cyan: { light: '#a5f3ff', atmo: '125,232,255' },
  blue: { light: '#b6d6ff', atmo: '96,165,250' },
  violet: { light: '#d8c9ff', atmo: '167,139,250' },
}

const PLANET_ASSETS = {
  cyan: '/assets/planet_ice.png',
  blue: '/assets/planet_mars.png',
  violet: '/assets/planet_ruin.png',
}

/** 地球镜头推进时长：点击地球后 0.2s 起跳（整段转场 ≤0.5s）。 */
export const EARTH_WARP_DURATION = 0.2
/** 星球镜头推进时长：该星球 scale 3 淡出的时长。 */
export const WARP_DURATION = 0.2

/**
 * PlanetNode —— Z 轴纵深布局中的统一模块入口。
 *
 * 定位由 DeepField 计算后以像素坐标传入（position.x / position.y），
 * 本组件只负责：
 *   - 入场：CSS 过渡（位移 + 透明度），`settled` 为真时直接落终态，
 *     这是“转场可被打断 / 必须落终态”的兜底路径，不依赖动画是否跑完；
 *   - 极轻微的上下呼吸浮动（CSS keyframes，悬浮时 animationPlayState: paused，
 *     离开后从原相位继续，不跳变）；
 *   - 悬停放大（Framer Motion scale）与点击 / 锁定语义。
 *
 * 旧版 OrbitField 的“角度推进 + 每帧写 transform/z-index”已全部移除，
 * 星球不再绕任何圆心运动。
 */
export default function PlanetNode({
  node,
  position,
  size,
  depth,
  entry,
  settled = false,
  warping = false,
  receding = false,
  disabled = false,
  onSelect,
  onLockedClick,
  onWarpComplete,
  onHoverChange,
  registerNode,
}) {
  const [hovered, setHovered] = useState(false)
  const [entered, setEntered] = useState(false)
  const isActive = node.status === 'active'
  const interactive = !warping && !disabled
  const highlight = hovered && interactive && isActive
  const palette = PALETTES[node.tone] ?? PALETTES.cyan
  const asset = PLANET_ASSETS[node.tone] ?? PLANET_ASSETS.cyan
  const { atmo } = palette
  const Icon = node.icon

  const enterY = entry?.from === 'up' ? -38 : 38
  const enterDelay = entry?.delay ?? 0
  const breathDuration = 6 + ((node.depth.z ?? 0) % 3) * 1.1
  const breathPhase = ((node.depth.z ?? 1) * 1.7) % breathDuration
  // Phase 1 基线：三颗环绕星球统一 0.3 透明度 + blur 4px，视觉焦点收归中心地球；
  // 悬停时临时提亮只是交互态，不构成第二套景深参数。
  const depthOpacity = depth?.opacity ?? 1
  const targetOpacity = receding ? 0.22 : highlight ? 0.78 : depthOpacity
  const focusBlur = highlight ? 1 : (depth?.blur ?? 0)

  // 入场：下一帧切到终态；settled 提前到来时由渲染层派生为终态（不做同步 setState）
  useEffect(() => {
    const raf = window.requestAnimationFrame(() => setEntered(true))
    return () => window.cancelAnimationFrame(raf)
  }, [])

  const handleEnter = () => {
    if (!interactive) return
    setHovered(true)
    onHoverChange?.(node, true)
  }

  const handleLeave = () => {
    setHovered(false)
    onHoverChange?.(node, false)
  }

  const handleClick = () => {
    if (!interactive) return
    setHovered(false)
    onHoverChange?.(node, false)
    if (isActive) onSelect?.(node)
    else onLockedClick?.(node)
  }

  return (
    <div
      ref={(element) => {
        registerNode?.(node.id, element)
      }}
      className="absolute will-change-transform"
      style={{
        left: position.x,
        top: position.y,
        width: size,
        height: size,
        marginLeft: -size / 2,
        marginTop: -size / 2,
        zIndex: depth?.z ?? 10,
        filter: `blur(${focusBlur}px)`,
        opacity: warping ? 0 : settled || entered ? targetOpacity : 0,
        transform: `translate3d(0, ${settled || entered ? 0 : enterY}px, 0)`,
        transition: warping || receding
          ? 'opacity 0.2s ease-in, filter 0.2s ease-in'
          : settled
            ? 'none'
            : `opacity 0.8s cubic-bezier(0.22,1,0.36,1) ${enterDelay}s, transform 0.9s cubic-bezier(0.22,1,0.36,1) ${enterDelay}s, filter 0.25s ease`,
      }}
    >
      <style>{`
        @keyframes planet-node-spin {
          to { transform: rotate(360deg); }
        }
        @keyframes hub-planet-breath {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(0, -5px, 0); }
        }
      `}</style>

      {/* 呼吸层：CSS 动画；悬停时 paused 保留当前相位，离开后无缝续播 */}
      <div
        className="h-full w-full"
        style={{
          animation: `hub-planet-breath ${breathDuration}s ease-in-out infinite`,
          animationDelay: `-${breathPhase}s`,
          animationPlayState: highlight ? 'paused' : 'running',
        }}
      >
        <motion.button
          type="button"
          aria-disabled={!isActive || !interactive}
          aria-label={`${node.name} · ${isActive ? '进入模块' : '模块未激活'}`}
          onClick={handleClick}
          onMouseEnter={handleEnter}
          onMouseLeave={handleLeave}
          onFocus={handleEnter}
          onBlur={handleLeave}
          animate={{
            scale: warping ? 3 : highlight ? 1.07 : 1,
            opacity: warping ? 0 : 1,
            filter: warping
              ? 'brightness(2.4) saturate(1.2)'
              : highlight
                ? 'brightness(1.35)'
                : 'brightness(1)',
          }}
          transition={
            warping
              ? { duration: WARP_DURATION, ease: 'easeIn' }
              : { type: 'spring', stiffness: 260, damping: 22, mass: 0.7 }
          }
          onAnimationComplete={() => {
            if (warping) onWarpComplete?.()
          }}
          className={[
            'group relative block h-full w-full rounded-full',
            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-200/60 focus-visible:ring-offset-4 focus-visible:ring-offset-[#030812]',
            isActive ? 'cursor-pointer' : 'cursor-not-allowed',
          ].join(' ')}
        >
          {/* 大气光晕 */}
          <span
            aria-hidden
            className="pointer-events-none absolute rounded-full"
            style={{
              inset: '-48%',
              background: isActive
                ? `radial-gradient(circle, rgba(${atmo},0.32) 0%, rgba(${atmo},0.1) 38%, transparent 70%)`
                : 'radial-gradient(circle, rgba(100,116,139,0.1) 0%, transparent 66%)',
              filter: 'blur(8px)',
              opacity: highlight ? 1 : 0.45,
              transition: 'opacity 300ms ease',
            }}
          />

          {/* 球体 */}
          <span
            className="absolute inset-0 overflow-hidden rounded-full"
            style={{
              border: isActive
                ? `1px solid rgba(${atmo},${highlight ? 0.55 : 0.32})`
                : '1px solid rgba(148,163,184,0.2)',
              background: isActive
                ? 'radial-gradient(circle at 50% 50%, rgba(3,12,24,0.35) 0%, rgba(1,5,12,0.75) 62%, rgba(0,0,0,0.95) 100%)'
                : 'radial-gradient(circle at 50% 50%, rgba(8,10,14,0.6) 0%, rgba(2,3,6,0.86) 100%)',
              boxShadow: isActive
                ? `0 0 18px rgba(${atmo},0.5), 0 0 46px rgba(${atmo},0.22), 0 0 30px rgba(0,240,255,0.5), inset -10px -13px 24px rgba(0,2,10,0.88)`
                : '0 0 14px rgba(71,85,105,0.18), inset -10px -12px 22px rgba(0,0,0,0.92)',
            }}
          >
            <span
              className="absolute rounded-full"
              style={{
                left: '50%',
                top: '50%',
                width: '134%',
                height: '134%',
                marginLeft: '-67%',
                marginTop: '-67%',
                animation: `planet-node-spin ${warping ? 4 : highlight ? 24 : 52}s linear infinite`,
              }}
            >
              <img
                src={asset}
                alt=""
                draggable="false"
                loading="lazy"
                className="h-full w-full select-none object-cover"
                style={isActive ? undefined : { filter: 'grayscale(1) opacity(0.3)' }}
              />
            </span>

            <span
              className="absolute rounded-full"
              style={{
                left: '12%',
                top: '7%',
                width: '46%',
                height: '32%',
                background:
                  'radial-gradient(ellipse at center, rgba(255,255,255,0.42) 0%, rgba(214,252,255,0.12) 45%, transparent 74%)',
                filter: 'blur(2px)',
              }}
            />

            <span
              className="absolute inset-0 rounded-full"
              style={{
                background:
                  'radial-gradient(circle at 76% 80%, rgba(0,2,9,0.88) 0%, rgba(0,4,16,0.4) 36%, transparent 64%)',
              }}
            />

            <span
              className="absolute inset-0 rounded-full"
              style={{
                boxShadow: isActive
                  ? `inset 0 0 13px rgba(${atmo},0.14), inset -8px -10px 18px rgba(0,4,14,0.76)`
                  : 'inset 0 0 12px rgba(148,163,184,0.06), inset -8px -10px 18px rgba(0,0,0,0.8)',
              }}
            />
          </span>

          {/* 未激活锁标 */}
          {!isActive && (
            <span
              className="pointer-events-none absolute right-[-4%] top-[-4%] flex items-center justify-center rounded-full border border-amber-300/25 bg-[#080b10]/70 text-amber-300/70"
              style={{ width: Math.max(16, size * 0.2), height: Math.max(16, size * 0.2) }}
            >
              <Lock size={Math.max(8, size * 0.1)} strokeWidth={1.8} />
            </span>
          )}

          {/* 全息标签（不占点击区） */}
          <span
            className="pointer-events-none absolute inset-x-0 top-[-32px] flex flex-col items-center text-center"
            style={{ opacity: receding ? 0 : 1, transition: 'opacity 300ms ease' }}
          >
            <span
              className="flex items-center gap-1 font-mono text-[7px] tracking-[0.22em]"
              style={{
                color: isActive ? `rgba(${atmo},0.62)` : 'rgba(251,191,36,0.5)',
                textShadow: `0 0 8px rgba(${atmo},0.3)`,
              }}
            >
              {Icon ? <Icon size={8} strokeWidth={1.6} /> : null}
              {node.code}
            </span>
            <span
              className="mt-1 whitespace-nowrap text-[10px] font-medium tracking-[0.2em]"
              style={{
                color: isActive ? 'rgba(236,254,255,0.94)' : 'rgba(203,213,225,0.65)',
                textShadow: highlight
                  ? `0 0 12px rgba(${atmo},0.7), 0 0 20px rgba(56,189,248,0.3)`
                  : '0 0 10px rgba(56,189,248,0.32), 0 0 20px rgba(2,8,20,0.9)',
              }}
            >
              {node.name}
            </span>
            <span
              className="mt-1 font-mono text-[7px] tracking-[0.2em]"
              style={{ color: isActive ? `rgba(${atmo},0.5)` : 'rgba(251,191,36,0.42)' }}
            >
              {highlight ? 'ACCESS' : isActive ? 'LINK READY' : 'LOCKED'}
            </span>
          </span>
        </motion.button>
      </div>
    </div>
  )
}
