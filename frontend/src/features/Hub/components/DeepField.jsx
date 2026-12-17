import { useState } from 'react'
import { motion } from 'framer-motion'
import PlanetNode, { WARP_DURATION } from './PlanetNode'
import { deepLockedStars } from '../config/orbitModules'

/**
 * DeepField —— 固定方位星球层。
 *
 * 星球只按 depthLayout 换算出的固定像素坐标渲染（不存在横向漂移与动态避让）；
 * 背景另有两颗固定暗星（异能者秘境 / 修仙系统）：悬停提示「未解锁」，
 * 点击统一走 onLockedClick（弹「星域尚未建立通讯协议」Toast），绝不跳空白页。
 */

/** 背景暗星：点击只发 Toast，不触发任何跳转。 */
function DeepLockedStar({ star, index, warpActive, onLockedClick }) {
  const [hovered, setHovered] = useState(false)
  const diameter = Math.round(56 * star.size + 8)

  return (
    <button
      type="button"
      aria-label={`${star.name} · 未解锁`}
      className="absolute rounded-full border-0 bg-transparent p-0 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-amber-300/50"
      style={{
        left: `${star.slot.x * 100}%`,
        top: `${star.slot.y * 100}%`,
        width: diameter,
        height: diameter,
        marginLeft: -diameter / 2,
        marginTop: -diameter / 2,
        zIndex: 1,
        cursor: 'pointer',
      }}
      onClick={() => onLockedClick?.(star)}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <motion.span
        aria-hidden
        className="pointer-events-none absolute inset-0 rounded-full"
        initial={{ opacity: 0 }}
        animate={{ opacity: warpActive ? 0.2 : hovered ? 0.62 : [0.16, 0.38, 0.16] }}
        transition={
          warpActive
            ? { duration: 0.6 }
            : hovered
              ? { duration: 0.25 }
              : {
                  duration: 7 + index * 1.4,
                  repeat: Infinity,
                  ease: 'easeInOut',
                  delay: index * 0.8,
                }
        }
        style={{
          background:
            'radial-gradient(circle, rgba(186,247,255,0.35) 0%, rgba(96,165,250,0.12) 42%, transparent 70%)',
          filter: 'blur(2.5px)',
        }}
      />

      <motion.span
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-full mt-1 whitespace-nowrap text-center font-mono text-[7px] tracking-[0.22em]"
        initial={false}
        animate={{ opacity: hovered ? 0.72 : 0 }}
        transition={{ duration: 0.2 }}
        style={{
          color: 'rgba(251,191,36,0.8)',
          textShadow: '0 0 10px rgba(251,191,36,0.4)',
        }}
      >
        {star.name} · 未解锁
      </motion.span>
    </button>
  )
}

export default function DeepField({
  layout,
  settled = false,
  warpTarget,
  warpActive,
  onSelect,
  onLockedClick,
  onWarpComplete,
  onHoverChange,
  registerNode,
}) {
  return (
    <>
      {/* 背景固定暗星：悬停提示未解锁，点击只弹「未建立通讯协议」Toast */}
      {deepLockedStars.map((star, index) => (
        <DeepLockedStar
          key={star.id}
          star={star}
          index={index}
          warpActive={warpActive}
          onLockedClick={onLockedClick}
        />
      ))}

      {/* 可点击星球 */}
      {layout.planets.map((planet, index) => {
        const targetId = `planet:${planet.module.id}`
        return (
          <PlanetNode
            key={planet.module.id}
            node={planet.module}
            position={{ x: planet.x, y: planet.y }}
            size={planet.size}
            depth={planet.module.depth}
            entry={{ from: planet.module.enterFrom, delay: 0.22 + index * 0.1 }}
            settled={settled}
            warping={warpTarget === targetId}
            receding={warpActive && warpTarget !== targetId}
            disabled={warpActive}
            onSelect={onSelect}
            onLockedClick={onLockedClick}
            onWarpComplete={warpTarget === targetId ? onWarpComplete : undefined}
            onHoverChange={(node, active) =>
              onHoverChange(node, active, {
                x: planet.x,
                y: planet.y,
                size: planet.size,
              })
            }
            registerNode={registerNode}
          />
        )
      })}
    </>
  )
}

/** 导出给 HubView 复用同一时长，避免两处写死镜头节奏。 */
export { WARP_DURATION }
