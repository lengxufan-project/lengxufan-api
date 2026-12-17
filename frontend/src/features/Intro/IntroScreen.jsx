import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import BackgroundScene from './BackgroundScene'
import HoloUI from './HoloUI'
import { PHASES, TIMELINE, CENTER_TITLE, CENTER_SUB } from './config'

/**
 * CTA 下方的散光粒子：从中心向两侧/下方朦胧弥散（蓝白主光 + 红粉流光，呼应角色发丝亮点）。
 * 固定常量避免每次渲染重新随机。
 */
const SPARKLES = [
  { dx: -96, dy: 26, size: 2.4, glow: 12, color: 'rgba(160,220,255,0.9)', maxOp: 0.55, dur: 3.4, delay: 0.2 },
  { dx: -64, dy: 40, size: 2.0, glow: 9, color: 'rgba(255,150,180,0.85)', maxOp: 0.5, dur: 3.8, delay: 0.9 },
  { dx: -120, dy: 12, size: 1.8, glow: 8, color: 'rgba(255,255,255,0.8)', maxOp: 0.42, dur: 4.2, delay: 1.6 },
  { dx: -40, dy: 50, size: 2.2, glow: 10, color: 'rgba(124,232,255,0.9)', maxOp: 0.5, dur: 3.0, delay: 0.5 },
  { dx: 96, dy: 26, size: 2.4, glow: 12, color: 'rgba(160,220,255,0.9)', maxOp: 0.55, dur: 3.4, delay: 0.4 },
  { dx: 64, dy: 40, size: 2.0, glow: 9, color: 'rgba(255,150,180,0.85)', maxOp: 0.5, dur: 3.8, delay: 1.1 },
  { dx: 120, dy: 12, size: 1.8, glow: 8, color: 'rgba(255,255,255,0.8)', maxOp: 0.42, dur: 4.2, delay: 1.8 },
  { dx: 40, dy: 50, size: 2.2, glow: 10, color: 'rgba(124,232,255,0.9)', maxOp: 0.5, dur: 3.0, delay: 0.7 },
  { dx: 0, dy: 56, size: 2.6, glow: 14, color: 'rgba(124,232,255,0.8)', maxOp: 0.48, dur: 3.6, delay: 2.2 },
  { dx: -18, dy: 60, size: 1.9, glow: 8, color: 'rgba(255,180,200,0.7)', maxOp: 0.4, dur: 4.0, delay: 2.6 },
]

/**
 * 入场动画 · 中控台（独立文件夹，由 App.jsx 调度）
 * 「电影画面 · 觉醒 v3（极简流）」：每次进入都触发（SKIP 常驻跳过）。
 *   黑场 → 电影底图亮起 → 首次红瞳觉醒（只此一次扩散）→ 每 8s 缓慢眨眼 →
 *   文字层次少量浮现 → 底部中央「进入世界」玻璃胶囊（融入画面，不突兀）。
 */
export default function IntroScreen({ onEnter }) {
  const [, setPhase] = useState(PHASES.INTRO)

  useEffect(() => {
    const t = setTimeout(() => setPhase(PHASES.IDLE), TIMELINE.INTRO_END)
    return () => clearTimeout(t)
  }, [])

  return (
    <motion.div
      className="absolute inset-0 z-50 overflow-hidden bg-black"
      initial={{ opacity: 0, scale: 1.02 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.99, filter: 'blur(14px)' }}
      transition={{ duration: 0.7, ease: 'easeInOut' }}
    >
      {/* 电影底图场景（流畅眨眼） */}
      <BackgroundScene />

      {/* 文字数据叠层 */}
      <HoloUI />

      {/* 中部偏左：欢迎语 + 文字锚点式 CTA（角色脸左侧视觉焦点区，克制高级） */}
      <div className="absolute left-1/2 top-[58%] z-40 -translate-x-1/2 -translate-y-1/2 flex flex-col items-center pointer-events-none sm:left-[38%] sm:top-[46%]">
        <motion.div
          initial={{ opacity: 0, y: 10, filter: 'blur(5px)' }}
          animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
          transition={{ duration: 0.8, delay: TIMELINE.HINT_START / 1000, ease: 'easeOut' }}
          className="mb-2 text-center pointer-events-none"
        >
          {/* kicker：信号上线小字 */}
          <motion.p
            initial={{ opacity: 0, letterSpacing: '0.6em' }}
            animate={{ opacity: 1, letterSpacing: '0.34em' }}
            transition={{ duration: 1.1, delay: TIMELINE.HINT_START / 1000 + 0.1, ease: 'easeOut' }}
            className="mb-5 font-mono text-[9px] text-holo-cyan/75"
            style={{ textShadow: '0 0 12px rgba(124,232,255,0.5)' }}
          >
            — SIGNAL ACQUIRED —
          </motion.p>

          {/* 主标题：轻字重 + 宽字距 + 收敛发光（电影字幕质感，拒绝霓虹感） */}
          <h2
            className="font-mono text-2xl font-light tracking-[0.22em] text-white sm:text-[34px]"
            style={{ textShadow: '0 0 22px rgba(124,232,255,0.32), 0 0 46px rgba(62,166,255,0.14)' }}
          >
            {CENTER_TITLE}
          </h2>

          {/* 副标题 */}
          <p className="mt-3 font-mono text-[9px] tracking-[0.34em] text-holo-blue/75 sm:text-[10px]">
            {CENTER_SUB}
          </p>

          {/* 分隔光条 */}
          <div
            className="mx-auto mt-5 h-px w-24"
            style={{
              background: 'linear-gradient(to right, transparent, rgba(124,232,255,0.55), transparent)',
              boxShadow: '0 0 10px rgba(124,232,255,0.35)',
            }}
          />
        </motion.div>

        {/* 文字锚点式 CTA：无框、底部光线下划线、hover 扫亮扩展（高级且不突兀） */}
        <motion.button
          onClick={onEnter}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          whileHover={{ y: -1 }}
          transition={{ duration: 0.8, delay: TIMELINE.SHOW_ENTER / 1000, ease: 'easeOut' }}
          className="group pointer-events-auto mt-9 flex items-center gap-3 font-mono text-[13px] tracking-[0.42em] text-gray-300 transition-colors duration-300 hover:text-white"
        >
          {/* 常驻微光下划线（hover 时扩展扫亮） */}
          <span className="relative inline-block">
            <span
              className="absolute -bottom-2 left-1/2 h-px w-[70%] -translate-x-1/2"
              style={{
                background: 'linear-gradient(to right, transparent, rgba(124,232,255,0.5), transparent)',
                transition: 'all 0.45s ease',
              }}
            />
            <span
              className="absolute -bottom-2 left-1/2 h-px w-0 -translate-x-1/2 group-hover:w-[120%]"
              style={{
                background: 'linear-gradient(to right, transparent, rgba(124,232,255,0.95), transparent)',
                boxShadow: '0 0 12px rgba(124,232,255,0.8)',
                transition: 'all 0.45s ease',
              }}
            />
            ENTER WORLD
          </span>
          <span
            className="text-holo-cyan transition-transform duration-300 group-hover:translate-x-2"
            style={{ textShadow: '0 0 10px rgba(124,232,255,0.6)' }}
          >
            →
          </span>
        </motion.button>

        {/* 朦胧投影光球：全息呼吸，叠加在 CTA 下方（电影感散景，替代硬球遮挡） */}
        <motion.div
          className="pointer-events-none absolute -bottom-14 left-1/2 h-36 w-72 -translate-x-1/2 rounded-full"
          animate={{ opacity: [0.10, 0.22, 0.10], scale: [0.95, 1.06, 0.95] }}
          transition={{ duration: 5.5, repeat: Infinity, ease: 'easeInOut', delay: 3.2 }}
          style={{
            background:
              'radial-gradient(ellipse, rgba(124,232,255,0.34), rgba(62,166,255,0.14) 45%, transparent 70%)',
            filter: 'blur(16px)',
          }}
        />

        {/* 散光粒子：从 CTA 下方朦胧弥散向两侧（参考角色发丝旁的亮点，蓝白 + 红粉流光） */}
        <div className="pointer-events-none absolute -bottom-12 left-1/2 h-16 w-64 -translate-x-1/2">
          {SPARKLES.map((s, i) => (
            <motion.span
              key={i}
              className="absolute rounded-full"
              style={{
                left: '50%',
                top: '50%',
                width: s.size,
                height: s.size,
                background: `radial-gradient(circle, ${s.color}, transparent 72%)`,
                boxShadow: `0 0 ${s.glow}px ${s.color}`,
                filter: 'blur(0.4px)',
              }}
              initial={{ x: 0, y: 0, opacity: 0, scale: 0.4 }}
              animate={{ x: s.dx, y: s.dy, opacity: [0, s.maxOp, 0], scale: [0.4, 1, 0.6] }}
              transition={{ duration: s.dur, repeat: Infinity, delay: s.delay, ease: 'easeOut' }}
            />
          ))}
        </div>
      </div>

      {/* 跳过：开场即常驻右上角 */}
      <motion.button
        onClick={onEnter}
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 0.5, y: 0 }}
        whileHover={{ opacity: 1 }}
        transition={{ duration: 0.4, delay: 0.2 }}
        className="absolute right-6 top-5 z-40 select-none font-mono text-[10px] tracking-[0.3em] text-gray-400 transition-colors hover:text-holo-cyan"
      >
        SKIP ▸
      </motion.button>
    </motion.div>
  )
}
