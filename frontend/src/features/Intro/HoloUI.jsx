import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { BRAND, TAGLINE, KEYWORDS, LOG_LINES, LOG_POOL, FOOTER, TIMELINE } from './config'

/** 逐行打字机 */
function useTypewriterLines(lines, startDelay) {
  const [state, setState] = useState({ lines: [], done: false })

  useEffect(() => {
    const timers = []
    let cancel = false

    const start = () => {
      let charCount = 0
      const full = lines.join('\n')
      const interval = setInterval(() => {
        if (cancel) return
        charCount += 1
        const shown = full.slice(0, charCount)
        const shownLines = shown.split('\n')
        const partial = shownLines[shownLines.length - 1]
        const finished = shownLines.length - 1
        setState({ lines: lines.slice(0, finished).concat([partial]), done: charCount >= full.length })
        if (charCount >= full.length) clearInterval(interval)
      }, 26)
      timers.push(interval)
    }

    timers.push(setTimeout(start, startDelay * 1000))
    return () => {
      cancel = true
      timers.forEach(clearTimeout)
    }
  }, [lines, startDelay])

  return state
}

/**
 * 全息 UI（周边信息浮层 · 极简版）：
 * 左上品牌 / 左侧静态能力列表 / 左下终端（打字机→缓慢日志） / 右下标语。
 * 无状态流、无进度条、无冗余数据 —— 保持电影画面干净。
 * 中央「进入世界」由 IntroScreen 承担（已融入底部渐变区）。
 */
export default function HoloUI() {
  const typing = useTypewriterLines(LOG_LINES, 1.8)
  // 滚动日志：打字机完成后每 3.6s 追加一行（最多 2 行，节奏从容）
  const [extraLogs, setExtraLogs] = useState([])

  useEffect(() => {
    if (!typing.done) return
    let i = 0
    const t = setInterval(() => {
      setExtraLogs((prev) => [...prev, LOG_POOL[i % LOG_POOL.length]].slice(-2))
      i += 1
    }, 2800)
    return () => clearInterval(t)
  }, [typing.done])

  const uiDelay = TIMELINE.UI_START / 1000

  // 左侧能力模块的动态数据（hex + 数值，HUD 遥测感）
  const [metrics, setMetrics] = useState([
    { hex: '0x3F', val: '042' },
    { hex: '0xA1', val: '128' },
    { hex: '0x0E', val: '07' },
    { hex: '0xFF', val: '∞' },
    { hex: '0x99', val: '96' },
  ])
  const SUFFIX = ['ms', 'ms', 'x', '', '%']
  useEffect(() => {
    const t = setInterval(() => {
      setMetrics([
        { hex: '0x' + (0x30 + Math.floor(Math.random() * 0x60)).toString(16).toUpperCase(), val: String(40 + Math.floor(Math.random() * 50)) },
        { hex: '0x' + (0x90 + Math.floor(Math.random() * 0x70)).toString(16).toUpperCase(), val: String(90 + Math.floor(Math.random() * 110)) },
        { hex: '0x0' + Math.floor(Math.random() * 16).toString(16).toUpperCase(), val: String(Math.floor(Math.random() * 16)).padStart(2, '0') },
        { hex: '0xFF', val: '∞' },
        { hex: '0x' + (0x88 + Math.floor(Math.random() * 0x18)).toString(16).toUpperCase(), val: String(88 + Math.floor(Math.random() * 12)) },
      ])
    }, 650)
    return () => clearInterval(t)
  }, [])

  // 右侧玻璃面板的动态遥测行（数值实时跳动，让面板“活”起来）
  const [tele, setTele] = useState([
    { a: '0x7F4A', b: '042ms' },
    { a: 'MEM', b: '66% SYNC' },
    { a: 'LINK', b: '07 STABLE' },
    { a: 'BEAM', b: '0x11 CAL' },
    { a: 'NODE', b: '404 RESOLVED' },
    { a: '0xE7D9', b: '99.2%' },
    { a: 'CHNL', b: '5 LINKED' },
    { a: '9.2TB', b: 'ENCRYPTED' },
  ])
  useEffect(() => {
    const t = setInterval(() => {
      setTele([
        { a: '0x' + (0x40 + Math.floor(Math.random() * 0x60)).toString(16).toUpperCase(), b: String(40 + Math.floor(Math.random() * 60)).padStart(3, '0') + 'ms' },
        { a: 'MEM', b: String(55 + Math.floor(Math.random() * 40)) + '% SYNC' },
        { a: 'LINK', b: String(Math.floor(Math.random() * 9)).padStart(2, '0') + ' STABLE' },
        { a: 'BEAM', b: '0x' + Math.floor(Math.random() * 0x20).toString(16).toUpperCase().padStart(2, '0') + ' CAL' },
        { a: 'NODE', b: '4' + Math.floor(Math.random() * 10) + ' RESOLVED' },
        { a: '0x' + Math.floor(Math.random() * 0xFFFF).toString(16).toUpperCase(), b: (98 + Math.random() * 1.9).toFixed(1) + '%' },
        { a: 'CHNL', b: String(3 + Math.floor(Math.random() * 4)) + ' LINKED' },
        { a: (7 + Math.random() * 4).toFixed(1) + 'TB', b: 'ENCRYPTED' },
      ])
    }, 1100)
    return () => clearInterval(t)
  }, [])

  return (
    <div className="absolute inset-0 z-30 pointer-events-none select-none">
      {/* 左上：品牌行 */}
      <motion.div
        initial={{ opacity: 0, y: -12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: uiDelay + 0.1, ease: 'easeOut' }}
        className="absolute left-6 top-5 flex items-center gap-3 sm:left-10 sm:top-8"
      >
        <div
          className="flex h-9 w-9 items-center justify-center border border-holo-blue/60 font-mono text-sm font-bold text-holo-cyan"
          style={{ boxShadow: '0 0 20px rgba(62,166,255,0.3), inset 0 0 14px rgba(62,166,255,0.12)' }}
        >
          R
        </div>
        <div>
          <p
            className="font-mono text-base font-bold tracking-[0.3em] text-white"
            style={{ textShadow: '0 0 16px rgba(62,166,255,0.6)' }}
          >
            {BRAND}
          </p>
          <p className="font-mono text-[9px] leading-[1.35] tracking-[0.25em] text-holo-cyan/70 sm:text-[10px]">{TAGLINE}</p>
        </div>
      </motion.div>

      {/* 左侧中部：能力玻璃窗（点 + 词 + hex·值 + 迷你负载条；玻璃容器承载，无整列漂移，根治与顶部重叠） */}
      <motion.div
        initial={{ opacity: 0, x: -18 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.8, delay: uiDelay + 0.3, ease: 'easeOut' }}
        className="absolute left-6 top-[21%] hidden sm:left-10 sm:top-[17%] sm:block"
      >
        <div
          className="overflow-hidden rounded-md"
          style={{
            width: 238,
            background: 'rgba(8,12,22,0.34)',
            backdropFilter: 'blur(10px)',
            WebkitBackdropFilter: 'blur(10px)',
            border: '1px solid rgba(124,232,255,0.14)',
            boxShadow: '0 0 22px rgba(62,166,255,0.08), inset 0 0 18px rgba(62,166,255,0.04)',
          }}
        >
          {/* 面板头 */}
          <div className="flex items-center justify-between border-b border-holo-blue/15 px-3 py-1.5">
            <span className="text-[8px] tracking-[0.26em] text-holo-cyan/60">[ CORE ABILITIES ]</span>
            <span
              className="h-1 w-1 rounded-full"
              style={{
                background: 'rgba(124,232,255,0.85)',
                boxShadow: '0 0 6px rgba(124,232,255,0.9)',
                animation: 'pulse 2.4s ease-in-out infinite',
              }}
            />
          </div>
          {/* 数据行 */}
          <div className="relative px-3 py-2.5 font-mono">
            <div className="space-y-[7px]">
              {KEYWORDS.map((word, i) => {
                const m = metrics[i]
                const barW = m.val === '∞' ? 100 : Math.max(6, Math.min(100, parseInt(m.val, 10)))
                return (
                  <motion.div
                    key={i}
                    className="flex items-center gap-2.5"
                    animate={{ opacity: [0.55, 1, 0.55] }}
                    transition={{ duration: 4.5, repeat: Infinity, ease: 'easeInOut', delay: 1.2 + i * 0.55 }}
                  >
                    <span
                      className={`h-1.5 w-1.5 shrink-0 ${i === 0 ? 'bg-holo-cyan' : 'bg-holo-blue/50'}`}
                      style={{
                        boxShadow: i === 0 ? '0 0 8px rgba(124,232,255,0.9)' : 'none',
                        animation: 'pulse 2.4s ease-in-out infinite',
                        animationDelay: `${i * 0.4}s`,
                      }}
                    />
                    <span
                      className={`w-[68px] shrink-0 text-[12px] tracking-[0.18em] ${i === 0 ? 'text-gray-100' : 'text-gray-400'}`}
                      style={i === 0 ? { textShadow: '0 0 12px rgba(62,166,255,0.4)' } : undefined}
                    >
                      {word}
                    </span>
                    <span className="shrink-0 text-[8px] tabular-nums tracking-wider text-holo-cyan/65">
                      {m.hex} · {m.val}
                      {SUFFIX[i]}
                    </span>
                    <div
                      className="relative h-[2px] w-9 overflow-hidden rounded-full"
                      style={{ background: 'rgba(62,166,255,0.12)' }}
                    >
                      <div
                        className="absolute inset-y-0 left-0 rounded-full"
                        style={{
                          width: `${barW}%`,
                          background:
                            'linear-gradient(to right, rgba(62,166,255,0.7), rgba(124,232,255,0.5), rgba(220,60,80,0.55))',
                          boxShadow: '0 0 6px rgba(124,232,255,0.5)',
                        }}
                      />
                      <motion.div
                        className="absolute top-0 h-full w-2 rounded-full bg-holo-cyan/80"
                        animate={{ left: ['0%', '100%'] }}
                        transition={{ duration: 2.2, repeat: Infinity, ease: 'linear', delay: i * 0.3 }}
                      />
                    </div>
                  </motion.div>
                )
              })}
            </div>
            {/* 扫描线：细光带在玻璃窗内缓慢下扫 */}
            <motion.div
              className="absolute left-0 top-0 h-6 w-full pointer-events-none"
              animate={{ top: ['-8%', '112%'] }}
              transition={{ duration: 8, repeat: Infinity, ease: 'easeInOut', delay: 2 }}
              style={{
                background:
                  'linear-gradient(to bottom, transparent, rgba(124,232,255,0.10) 50%, transparent)',
                mixBlendMode: 'screen',
              }}
            />
          </div>
        </div>
      </motion.div>

      {/* 左下：终端（打字机 + 缓慢日志，微玻璃底承载；光标常亮不闪、日志静态不闪） */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.6, delay: uiDelay + 0.8 }}
        className="absolute bottom-[8%] left-6 font-mono text-[10px] leading-[1.7] text-gray-400 sm:left-10 sm:bottom-[11%] sm:text-[11px]"
      >
        <div
          className="rounded-md px-3 py-2"
          style={{
            background: 'rgba(8,12,22,0.26)',
            backdropFilter: 'blur(6px)',
            WebkitBackdropFilter: 'blur(6px)',
            border: '1px solid rgba(124,232,255,0.10)',
          }}
        >
          {typing.lines.map((line, i) => (
            <p key={i}>
              <span className="text-holo-cyan/85">{line}</span>
              {i === typing.lines.length - 1 && !typing.done && (
                <span className="text-holo-cyan/70">▍</span>
              )}
            </p>
          ))}
          {typing.done && (
            <p className="text-[10px] tracking-widest text-holo-cyan/70 sm:text-[11px]">
              {'> system ready. welcome back.'}
            </p>
          )}
          {extraLogs.map((line, i) => (
            <p key={`${line}-${i}`} className="text-[10px] text-gray-500 sm:text-[11px]">
              {line}
            </p>
          ))}
        </div>
      </motion.div>

      {/* 右下：底部标语 */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 0.35 }}
        transition={{ duration: 0.8, delay: uiDelay + 1.1 }}
        className="absolute bottom-6 right-6 text-right font-mono text-[10px] text-gray-400 sm:bottom-7 sm:right-8"
      >
        <p>{FOOTER}</p>
        <p className="mt-1">PROJECT: {BRAND} // GATE v1.0</p>
      </motion.div>

      {/* 右上：玻璃遥测面板（角色头顶上方星空区，远离脸与身体；静态排布 + 数值实时跳动，HUD 遥测感） */}
      {/* 右中：全息投影遥测屏（极度透明、放大、置于角色视线前方——像眼睛注视着眼前的虚拟屏幕） */}
      <motion.div
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.9, delay: uiDelay + 0.5, ease: 'easeOut' }}
        className="absolute right-[12%] top-[46%] hidden overflow-hidden rounded-lg sm:block"
        style={{
          width: 212,
          background: 'rgba(8,12,22,0.14)',
          backdropFilter: 'blur(5px)',
          WebkitBackdropFilter: 'blur(5px)',
          border: '1px solid rgba(124,232,255,0.10)',
          boxShadow: '0 0 34px rgba(62,166,255,0.05), inset 0 0 30px rgba(62,166,255,0.02)',
        }}
      >
        {/* 面板头 */}
        <div className="flex items-center justify-between border-b border-holo-blue/10 px-3 py-1.5">
          <span className="text-[7px] tracking-[0.26em] text-holo-cyan/40">[ TELEMETRY ]</span>
          <span
            className="h-1 w-1 rounded-full"
            style={{
              background: 'rgba(248,113,113,0.6)',
              boxShadow: '0 0 6px rgba(248,113,113,0.7)',
              animation: 'pulse 2s ease-in-out infinite',
            }}
          />
        </div>
        {/* 遥测行：静态排布，数值实时跳动（极淡，像投影像） */}
        <div className="px-3 py-2 font-mono text-[8px] leading-[2.15] tracking-widest">
          {tele.map((t, i) => (
            <motion.p
              key={`${t.a}-${i}`}
              animate={{ opacity: [0.3, 0.65, 0.3] }}
              transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut', delay: i * 0.35 }}
              className="flex items-baseline justify-between whitespace-nowrap"
            >
              <span className="text-holo-cyan/45">{t.a}</span>
              <span className="text-holo-blue/35">{t.b}</span>
            </motion.p>
          ))}
        </div>
      </motion.div>
    </div>
  )
}
