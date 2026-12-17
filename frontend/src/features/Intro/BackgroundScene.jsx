import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { ASSETS, TIMELINE, BLINK } from './config'

/**
 * 电影底图场景层（极简流）：
 *  - 流畅眨眼：快速合拢（280ms）→ 缓慢睁开（600ms），scale 微调掩盖双图差异，
 *    交叉时轻微模糊柔化，无位移漂移感。
 *  - 首次觉醒：1.6s 睁眼瞬间触发一次红瞳扩散（之后周期眨眼不再闪光，保持安静）。
 *  - 氛围：Ken Burns 慢推镜 + 亮度呼吸 + 轻粒子（蓝+暗红），其余装饰全部移除。
 */
export default function BackgroundScene() {
  const canvasRef = useRef(null)
  const [open, setOpen] = useState(false)
  // 每次睁眼递增：驱动红瞳波纹扩散重放
  const [flashKey, setFlashKey] = useState(0)

  useEffect(() => {
    let closeTimer
    // 睁眼时同步递增 flashKey，驱动红瞳波纹重放；不放在单独的 effect 里同步 setState
    const first = setTimeout(() => {
      setOpen(true)
      setFlashKey((k) => k + 1)
    }, TIMELINE.FIRST_OPEN)
    const loop = setInterval(() => {
      setOpen(false)
      closeTimer = setTimeout(() => {
        setOpen(true)
        setFlashKey((k) => k + 1)
      }, BLINK.CLOSE_HOLD)
    }, BLINK.INTERVAL)
    return () => {
      clearTimeout(first)
      clearInterval(loop)
      clearTimeout(closeTimer)
    }
  }, [])

  // 轻粒子：蓝 + 少量暗红
  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    let width = 0
    let height = 0
    let raf = 0

    const resize = () => {
      width = canvas.clientWidth
      height = canvas.clientHeight
      canvas.width = Math.floor(width * dpr)
      canvas.height = Math.floor(height * dpr)
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    }
    resize()
    window.addEventListener('resize', resize)

    const particles = Array.from({ length: 56 }, () => ({
      nx: Math.random(),
      ny: Math.random(),
      r: 0.5 + Math.random() * 1.5,
      alpha: 0.08 + Math.random() * 0.3,
      red: Math.random() < 0.2,
      speed: 0.003 + Math.random() * 0.01,
      drift: (Math.random() - 0.5) * 0.01,
      phase: Math.random() * Math.PI * 2,
      twinkle: 0.4 + Math.random() * 1.2,
    }))

    const draw = (now) => {
      const t = now / 1000
      ctx.clearRect(0, 0, width, height)
      for (const p of particles) {
        const x = (((p.nx + p.drift * t * 3) % 1) + 1) % 1
        const y = ((p.ny - p.speed * t) % 1 + 1) % 1
        const px = x * width
        const py = y * height
        const pulse = 0.5 + 0.5 * Math.sin(t * p.twinkle + p.phase)
        const a = p.alpha * (0.35 + 0.65 * pulse)
        const color = p.red ? '220,60,80' : '110,175,255'
        ctx.beginPath()
        ctx.arc(px, py, p.r, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(${color},${a.toFixed(3)})`
        ctx.fill()
      }
      raf = requestAnimationFrame(draw)
    }
    raf = requestAnimationFrame(draw)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
    }
  }, [])

  return (
    <div className="absolute inset-0 z-0 overflow-hidden">
      {/* Ken Burns 呼吸容器（电影推镜感 + 微横移） */}
      <motion.div
        className="absolute inset-0"
        initial={{ scale: 1.0, x: 0 }}
        animate={{ scale: [1.0, 1.045, 1.0], x: [0, -12, 0] }}
        transition={{ duration: 18, repeat: Infinity, ease: 'easeInOut', delay: 3.5 }}
      >
        {/* 亮度呼吸（整屏光感，极弱） */}
        <motion.div
          className="absolute inset-0"
          animate={{ filter: ['brightness(1.015)', 'brightness(0.975)', 'brightness(1.015)'] }}
          transition={{ duration: 11, repeat: Infinity, ease: 'easeInOut', delay: 2.5 }}
        >
          {/* 闭眼底图（开场 / 眨眼合拢） */}
          <motion.div
            className="absolute inset-0"
            style={{
              backgroundImage: `url(${ASSETS.base})`,
              backgroundSize: 'cover',
              backgroundPosition: 'center',
              backgroundRepeat: 'no-repeat',
            }}
            initial={{ opacity: 0, filter: 'brightness(0.3) blur(10px)' }}
            animate={{
              opacity: open ? 0 : 1,
              scale: open ? 1.012 : 1,
              filter: open ? 'brightness(0.94) blur(0.4px)' : 'brightness(1) blur(0px)',
            }}
            transition={{ duration: BLINK.CLOSE_DURATION / 1000, ease: [0.33, 0, 0.2, 1] }}
          />
          {/* 睁眼红瞳底图（觉醒 / 缓慢睁开） */}
          <motion.div
            className="absolute inset-0"
            style={{
              backgroundImage: `url(${ASSETS.open})`,
              backgroundSize: 'cover',
              backgroundPosition: 'center',
              backgroundRepeat: 'no-repeat',
            }}
            initial={{ opacity: 0, filter: 'brightness(0.3) blur(10px)', scale: 0.988 }}
            animate={{
              opacity: open ? 1 : 0,
              scale: open ? 1 : 0.988,
              filter: open ? 'brightness(1) blur(0px)' : 'brightness(0.94) blur(0.4px)',
            }}
            transition={{ duration: BLINK.OPEN_DURATION / 1000, ease: [0.16, 0.7, 0.3, 1] }}
          />
        </motion.div>

        {/* 红瞳波纹扩散：每次睁眼从眼部向外慢速荡开（红色，扩散到近全屏） */}
        {open && (
          <div key={`flash-${flashKey}`} className="absolute inset-0 pointer-events-none z-[2]">
            {/* 瞳孔红光脉冲 */}
            <motion.div
              className="absolute rounded-full"
              style={{
                left: '66%',
                top: '34%',
                width: 46,
                height: 46,
                marginLeft: -23,
                marginTop: -23,
                background:
                  'radial-gradient(circle, rgba(230,70,90,0.85), rgba(220,50,70,0.28) 55%, transparent 72%)',
                mixBlendMode: 'screen',
              }}
              initial={{ opacity: 0.9, scale: 0.5 }}
              animate={{ opacity: 0, scale: 2.6 }}
              transition={{ duration: 0.9, ease: 'easeOut' }}
            />
            {/* 三层波纹环：慢速向外扩散 */}
            {[0, 1, 2].map((i) => (
              <motion.div
                key={i}
                className="absolute rounded-full"
                style={{
                  left: '66%',
                  top: '34%',
                  width: 70 + i * 44,
                  height: 70 + i * 44,
                  marginLeft: -(35 + i * 22),
                  marginTop: -(35 + i * 22),
                  border: `1px solid rgba(${222 - i * 36},72,86,0.66)`,
                  boxShadow: `0 0 30px rgba(${212 - i * 40},52,74,0.38)`,
                  mixBlendMode: 'screen',
                }}
                initial={{ scale: 0.45, opacity: 0.78 }}
                animate={{ scale: [0.45, 9.2], opacity: [0.78, 0.32, 0] }}
                transition={{ duration: 1.45, delay: i * 0.18, ease: 'easeOut' }}
              />
            ))}
            {/* 全屏红晕：波纹扩散到尾段的全屏微光 */}
            <motion.div
              className="absolute inset-0"
              initial={{ opacity: 0 }}
              animate={{ opacity: [0, 0.16, 0] }}
              transition={{ duration: 1.7, delay: 0.25, ease: 'easeOut' }}
              style={{
                background:
                  'radial-gradient(circle at 66% 34%, rgba(220,60,80,0.34), transparent 62%)',
                mixBlendMode: 'screen',
              }}
            />
          </div>
        )}
      </motion.div>

      {/* 轻粒子层 */}
      <canvas ref={canvasRef} className="absolute inset-0 z-[1] h-full w-full pointer-events-none" />

      {/* 极淡全息网格：缓慢向下漂移，赋予整幅画面“活”的科技骨架（径向遮罩，中央显边角隐） */}
      <motion.div
        className="absolute inset-0 z-[1] pointer-events-none"
        style={{
          opacity: 0.045,
          backgroundImage:
            'linear-gradient(rgba(124,232,255,0.8) 1px, transparent 1px), linear-gradient(90deg, rgba(124,232,255,0.8) 1px, transparent 1px)',
          backgroundSize: '54px 54px',
          maskImage: 'radial-gradient(ellipse at 50% 45%, #000 18%, transparent 68%)',
          WebkitMaskImage: 'radial-gradient(ellipse at 50% 45%, #000 18%, transparent 68%)',
        }}
        animate={{ backgroundPosition: ['0px 0px', '0px 54px'] }}
        transition={{ duration: 16, repeat: Infinity, ease: 'linear', delay: 3 }}
      />

      {/* 全屏斜向光扫（极淡电影光带，缓慢扫过） */}
      <motion.div
        className="absolute inset-0 z-[1] pointer-events-none"
        initial={{ x: '-120%' }}
        animate={{ x: '120%' }}
        transition={{ duration: 9, repeat: Infinity, ease: 'easeInOut', repeatDelay: 3.5, delay: 4 }}
        style={{ mixBlendMode: 'screen' }}
      >
        <div
          className="absolute inset-0"
          style={{
            background:
              'linear-gradient(100deg, transparent 0%, rgba(124,232,255,0.05) 42%, rgba(124,232,255,0.12) 50%, rgba(220,60,80,0.05) 58%, transparent 100%)',
            transform: 'rotate(8deg) scale(1.4)',
          }}
        />
      </motion.div>

      {/* 左侧渐变：保证文字可读 */}
      <div
        className="absolute inset-y-0 left-0 w-[30%] z-[2] pointer-events-none"
        style={{ background: 'linear-gradient(to right, rgba(1,2,5,0.82), rgba(1,2,5,0.26) 52%, transparent)' }}
      />
      {/* 底部渐变：按钮融入区 */}
      <div
        className="absolute inset-x-0 bottom-0 h-[26%] z-[2] pointer-events-none"
        style={{ background: 'linear-gradient(to top, rgba(1,2,5,0.92), rgba(1,2,5,0.32) 55%, transparent)' }}
      />
      {/* 暗角 */}
      <div
        className="absolute inset-0 z-[2] pointer-events-none"
        style={{ background: 'radial-gradient(ellipse at center, transparent 48%, rgba(0,0,0,0.45) 100%)' }}
      />
    </div>
  )
}
