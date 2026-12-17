import { useState } from 'react'
import { motion } from 'framer-motion'

/**
 * CenterEarth —— 中枢大厅的中心核心。
 *
 * 设计目标：
 * - 尺寸接近屏幕宽度的 40%（由 HubView 依据舞台宽高计算后传入）；
 * - 球体外叠加倾斜星环、不断扫描的雷达扇面与同心扫描圈；
 * - 悬停态沿用 PlanetNode 的交互契约（enter/focus → hovered，leave/blur → 复原），
 *   但标签卡由 HubView 渲染在星球层之上，避免地球为了显示标签遮挡前方星球；
 * - 所有装饰均为 pointer-events-none，中心按钮本身永远可点击。
 *
 * 注意：这里不使用 rotateX / preserve-3d，星环只是 2D 旋转 + 压扁的椭圆，
 * 避免与固定方位行星产生 3D 层级冲突。
 */
export default function CenterEarth({
  size,
  origin = { x: 50, y: 50 },
  focusMode = 'idle',
  onClick,
  onHoverChange,
}) {
  const [hovered, setHovered] = useState(false)

  if (!size) return null

  const isDimmed = focusMode === 'dimmed'
  const isFocused = focusMode === 'focus'
  const idle = focusMode === 'idle'
  const highlight = hovered && idle

  const handleEnter = () => {
    if (!idle) return
    setHovered(true)
    onHoverChange?.(true)
  }

  const handleLeave = () => {
    setHovered(false)
    onHoverChange?.(false)
  }

  return (
    <motion.div
      className="group absolute"
      style={{
        left: `${origin.x}%`,
        top: `${origin.y}%`,
        width: size,
        height: size,
        marginLeft: -size / 2,
        marginTop: -size / 2,
        zIndex: isFocused ? 60 : 20,
        pointerEvents: idle ? 'auto' : 'none',
      }}
      animate={{
        scale: isFocused ? 1.08 : isDimmed ? 0.9 : 1,
        opacity: isDimmed ? 0.55 : 1,
      }}
      transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
    >
      <style>{`
        @keyframes center-earth-radar-sweep {
          to { transform: rotate(360deg); }
        }
        @keyframes center-earth-ring-drift {
          from { transform: rotate(-18deg); }
          to { transform: rotate(342deg); }
        }
        @keyframes center-earth-ring-drift-reverse {
          from { transform: rotate(12deg); }
          to { transform: rotate(-348deg); }
        }
        @keyframes center-earth-scan {
          0% { transform: translateY(-34%); opacity: 0; }
          12% { opacity: 0.9; }
          82% { opacity: 0.9; }
          100% { transform: translateY(34%); opacity: 0; }
        }
        @keyframes center-earth-core-pulse {
          0%, 100% { opacity: 0.72; transform: scale(1); }
          50% { opacity: 1; transform: scale(1.05); }
        }
        @keyframes center-earth-shield {
          to { transform: rotate(360deg); }
        }
        @keyframes center-earth-shield-reverse {
          to { transform: rotate(-360deg); }
        }
      `}</style>

      {/* 大气光晕 */}
      <span
        aria-hidden
        className="pointer-events-none absolute rounded-full"
        style={{
          inset: '-24%',
          background:
            'radial-gradient(circle, rgba(56,189,248,0.28) 0%, rgba(14,116,144,0.16) 32%, rgba(8,47,73,0.06) 54%, transparent 70%)',
          filter: 'blur(18px)',
          animation: 'center-earth-core-pulse 6s ease-in-out infinite',
        }}
      />

      {/* 外层倾斜星环（背面部分） */}
      <span
        aria-hidden
        className="pointer-events-none absolute left-1/2 top-1/2"
        style={{
          width: '178%',
          height: '178%',
          marginLeft: '-89%',
          marginTop: '-89%',
        }}
      >
        <span
          className="absolute inset-0 block"
          style={{
            transform: 'rotate(-18deg) scaleY(0.36)',
            border: '1px solid rgba(125,232,255,0.2)',
            borderRadius: '9999px',
            boxShadow:
              '0 0 18px rgba(56,189,248,0.14), inset 0 0 18px rgba(56,189,248,0.08)',
          }}
        />
        <span
          className="absolute inset-0 block"
          style={{
            transform: 'rotate(-18deg) scaleY(0.46)',
            borderRadius: '9999px',
            animation: 'center-earth-ring-drift 32s linear infinite',
          }}
        >
          {[0, 1, 2, 3, 4, 5, 6, 7].map((index) => (
            <span
              key={index}
              className="absolute left-1/2 top-1/2 block"
              style={{
                width: 2,
                height: 2,
                marginLeft: -1,
                marginTop: -1,
                borderRadius: '9999px',
                background: index % 3 === 0 ? '#ecfeff' : '#7de9ff',
                boxShadow: '0 0 6px rgba(125,232,255,0.9)',
                transform: `rotate(${index * 45}deg) translateX(${size * 0.72}px)`,
                opacity: 0.28 + (index % 4) * 0.14,
              }}
            />
          ))}
        </span>
      </span>

      {/* 悬停青色光环：克制的径向渐变 + 一圈细线，不做大面积 box-shadow 动画 */}
      <span
        aria-hidden
        className="pointer-events-none absolute rounded-full"
        style={{
          inset: '-12%',
          background:
            'radial-gradient(circle, rgba(34,211,238,0) 52%, rgba(34,211,238,0.18) 66%, rgba(34,211,238,0.06) 78%, transparent 88%)',
          opacity: highlight ? 1 : 0,
          transform: highlight ? 'scale(1.02)' : 'scale(0.94)',
          transition: 'opacity 380ms ease, transform 520ms cubic-bezier(0.22,1,0.36,1)',
        }}
      />
      <span
        aria-hidden
        className="pointer-events-none absolute rounded-full"
        style={{
          inset: '-4%',
          border: '1px solid rgba(125,232,255,0.55)',
          boxShadow:
            '0 0 22px rgba(34,211,238,0.28), inset 0 0 22px rgba(34,211,238,0.12)',
          opacity: highlight ? 0.9 : 0,
          transform: highlight ? 'scale(1.01)' : 'scale(0.97)',
          transition: 'opacity 320ms ease, transform 480ms cubic-bezier(0.22,1,0.36,1)',
        }}
      />

      {/* 中心球体按钮 */}
      <motion.button
        type="button"
        onClick={onClick}
        onMouseEnter={handleEnter}
        onMouseLeave={handleLeave}
        onFocus={handleEnter}
        onBlur={handleLeave}
        aria-label="进入世界沙盘"
        tabIndex={idle ? 0 : -1}
        className="relative block h-full w-full cursor-pointer rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-100/60 focus-visible:ring-offset-4 focus-visible:ring-offset-[#03070f]"
        whileHover={idle ? { scale: 1.035 } : undefined}
        whileTap={idle ? { scale: 0.985 } : undefined}
        transition={{ type: 'spring', stiffness: 240, damping: 22 }}
      >
        {/* 球体 */}
        <span
          aria-hidden
          className="absolute inset-0 overflow-hidden rounded-full"
          style={{
            border: '1px solid rgba(125,232,255,0.4)',
            background:
              'radial-gradient(circle at 38% 30%, rgba(45,212,191,0.22) 0%, rgba(8,47,73,0.55) 34%, rgba(3,15,31,0.9) 66%, rgba(0,2,8,0.98) 100%)',
            boxShadow:
              '0 0 46px rgba(34,211,238,0.3), 0 0 110px rgba(14,116,144,0.18), inset -22px -26px 54px rgba(0,2,10,0.9), inset 8px 10px 30px rgba(165,243,255,0.18)',
          }}
        >
          {/* 球面纹理 */}
          <img
            src="/assets/planet_earth.png"
            alt=""
            draggable="false"
            className="absolute left-1/2 top-1/2 h-[132%] w-[132%] select-none object-cover opacity-90"
            style={{
              marginLeft: '-66%',
              marginTop: '-66%',
              animation: 'center-earth-radar-sweep 180s linear infinite',
              mixBlendMode: 'screen',
            }}
          />

          {/* 经纬网格 */}
          <span
            className="absolute inset-0 rounded-full opacity-40"
            style={{
              background:
                'repeating-linear-gradient(0deg, transparent 0 13px, rgba(125,232,255,0.08) 13px 14px), repeating-linear-gradient(90deg, transparent 0 17px, rgba(125,232,255,0.06) 17px 18px)',
            }}
          />

          {/* 雷达扫描扇面 */}
          <span
            className="absolute inset-[1%] rounded-full"
            style={{
              background:
                'conic-gradient(from 0deg, transparent 0deg, rgba(125,232,255,0.02) 8deg, rgba(125,232,255,0.3) 28deg, rgba(125,232,255,0.1) 38deg, transparent 52deg, transparent 360deg)',
              animation: 'center-earth-radar-sweep 4.8s linear infinite',
              mixBlendMode: 'screen',
              opacity: 0.8,
            }}
          />

          {/* 同心扫描圈 */}
          {[10, 24, 38].map((inset) => (
            <span
              key={inset}
              className="absolute rounded-full border"
              style={{
                inset: `${inset}%`,
                borderColor: `rgba(125,232,255,${0.16 - inset * 0.002})`,
                boxShadow: 'inset 0 0 12px rgba(56,189,248,0.05)',
              }}
            />
          ))}

          {/* 水平扫描线 */}
          <span
            className="absolute inset-x-0 top-1/2 h-[1px]"
            style={{
              background:
                'linear-gradient(90deg, transparent, rgba(125,232,255,0.15) 18%, rgba(236,254,255,0.85) 50%, rgba(125,232,255,0.15) 82%, transparent)',
              boxShadow: '0 0 12px rgba(125,232,255,0.6)',
              animation: 'center-earth-scan 4.2s ease-in-out infinite',
            }}
          />

          {/* 球面高光与晨昏线 */}
          <span
            className="absolute rounded-full"
            style={{
              left: '17%',
              top: '11%',
              width: '42%',
              height: '26%',
              background:
                'radial-gradient(ellipse at center, rgba(236,254,255,0.36) 0%, rgba(125,232,255,0.12) 45%, transparent 72%)',
              filter: 'blur(4px)',
            }}
          />
          <span
            className="absolute inset-0 rounded-full"
            style={{
              background:
                'radial-gradient(circle at 74% 80%, rgba(0,3,12,0.9) 0%, rgba(0,7,20,0.35) 40%, transparent 68%)',
            }}
          />
        </span>

        {/* 高速能量护盾：极细虚线轨道，包裹球体快速旋转（大气层/护盾） */}
        <span
          aria-hidden
          className="pointer-events-none absolute rounded-full"
          style={{
            inset: '-10%',
            borderRadius: '9999px',
            border: '1px dashed rgba(0,240,255,0.45)',
            boxShadow:
              '0 0 30px rgba(0,240,255,0.3), inset 0 0 22px rgba(0,240,255,0.12)',
            animation: 'center-earth-shield 7s linear infinite',
          }}
        />
        <span
          aria-hidden
          className="pointer-events-none absolute rounded-full"
          style={{
            inset: '-15%',
            borderRadius: '9999px',
            border: '1px dashed rgba(125,232,255,0.18)',
            animation: 'center-earth-shield-reverse 13s linear infinite',
          }}
        />

        {/* 前景星环：压在球体下半部，形成穿越感 */}
        <span
          aria-hidden
          className="pointer-events-none absolute left-1/2 top-1/2"
          style={{
            width: '182%',
            height: '182%',
            marginLeft: '-91%',
            marginTop: '-91%',
            transform: 'rotate(-18deg) scaleY(0.36)',
            borderRadius: '9999px',
            border: '1px solid rgba(165,243,255,0.3)',
            boxShadow:
              '0 0 26px rgba(56,189,248,0.2), inset 0 0 26px rgba(56,189,248,0.12)',
            clipPath: 'polygon(0 50%, 100% 50%, 100% 100%, 0 100%)',
          }}
        >
          <span
            className="absolute inset-0 rounded-full"
            style={{
              background:
                'conic-gradient(from 180deg, transparent 0deg, rgba(125,232,255,0.22) 18deg, rgba(236,254,255,0.55) 34deg, rgba(125,232,255,0.12) 52deg, transparent 72deg, transparent 360deg)',
              animation: 'center-earth-ring-drift-reverse 22s linear infinite',
            }}
          />
        </span>

        {/* 中心核心光点 */}
        <span
          aria-hidden
          className="pointer-events-none absolute left-1/2 top-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-cyan-100"
          style={{
            boxShadow:
              '0 0 12px rgba(236,254,255,0.9), 0 0 32px rgba(56,189,248,0.7), 0 0 64px rgba(34,211,238,0.35)',
            animation: 'center-earth-core-pulse 3.6s ease-in-out infinite',
          }}
        />
      </motion.button>
    </motion.div>
  )
}

/* 地球悬浮信息卡（EarthHoloCard）已于夜间值守第 1 步删除：
   所有悬停信息统一由 HubView 底部的单行等宽遥测展示，不再保留悬浮卡片。 */

