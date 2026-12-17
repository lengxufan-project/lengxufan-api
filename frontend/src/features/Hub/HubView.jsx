import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  AnimatePresence,
  motion,
  useMotionValue,
  useSpring,
  useTransform,
} from 'framer-motion'
import { Info, Lock } from 'lucide-react'
import HubBackdrop from './components/HubBackdrop'
import HoloRings from './components/HoloRings'
import CenterEarth from './components/CenterEarth'
import DeepField, { WARP_DURATION } from './components/DeepField'
import HubHUD from './components/HubHUD'
import HubBottomNav from './components/HubBottomNav'
import { EARTH_WARP_DURATION } from './components/PlanetNode'
import { EARTH_SLOT, orbitModules } from './config/orbitModules'
import { computeDepthLayout } from './utils/depthLayout'
import { useUserStore } from '@/store/useUserStore'

const TOAST_DURATION = 2600

/** 入场兜底：超过该时长后所有入场动画直接落到终态（可被点击提前打断）。 */
const ENTRY_FALLBACK_MS = 1100

/**
 * 初始舞台尺寸。真实尺寸由 ResizeObserver 在挂载后测量，
 * 这里只用于首帧避免行星尺寸出现 0。
 */
const getInitialStage = () => {
  if (typeof window === 'undefined') return { width: 1440, height: 760 }
  return {
    width: window.innerWidth,
    height: Math.max(420, window.innerHeight - 160),
  }
}

const EARTH_ORIGIN = { x: EARTH_SLOT.x * 100, y: EARTH_SLOT.y * 100 }

/**
 * 中枢大厅 · Z 轴纵深版
 *
 * - 布局：地球居中偏右下（约屏宽 1/3），其余星球按 config 的 slot + depth
 *   静态错落在左中 / 左上 / 右上，几何避让由 utils/depthLayout 统一计算；
 * - 不再有任何环绕轨道（无 rAF、无角度推进、无横向漂移），只有极轻的上下呼吸；
 * - 三层视差：底层星空 / 中层星环 / 顶层星球与 HUD，单一指针监听 + 共享 motion value；
 * - 入场：地球从极小光点放大 + 光晕爆发，星球与 HUD 分别从上下 / 左右 stagger 滑入；
 * - 子页面返回：旧页面 exit 下沉模糊，Hub 以两圈水波纹扩散亮起（AnimatePresence mode="sync"）。
 */
export default function HubView({
  onEnterWorldMap,
  onEnterChat,
  onEnterSetup,
  onEnterConsole,
  onEnterCodex,
}) {
  const stageRef = useRef(null)
  const noticeTimerRef = useRef(null)
  const warpPendingRef = useRef(null)
  const role = useUserStore((state) => state.role)

  const [stageSize, setStageSize] = useState(getInitialStage)
  const [warpTarget, setWarpTarget] = useState(null)
  const [hoverNode, setHoverNode] = useState(null)
  const [earthHovered, setEarthHovered] = useState(false)
  const [notice, setNotice] = useState(null)
  const [settled, setSettled] = useState(false)
  const [earthEntered, setEarthEntered] = useState(false)
  const [parallaxEnabled, setParallaxEnabled] = useState(false)
  // 新手引导：没有 has_played_tutorial 时在底部浮现全息提示，点击后写入并消失。
  const [tutorialVisible, setTutorialVisible] = useState(() => {
    try {
      return !window.localStorage.getItem('has_played_tutorial')
    } catch {
      return false
    }
  })

  // 单一指针监听写入共享 motion value；三层通过 useTransform 派生位移，禁止每帧 setState
  const pointerX = useMotionValue(0)
  const pointerY = useMotionValue(0)
  const smoothX = useSpring(pointerX, { stiffness: 64, damping: 20, mass: 0.5 })
  const smoothY = useSpring(pointerY, { stiffness: 64, damping: 20, mass: 0.5 })
  // 视差幅度统一压到 ±3px 以内（上一版 ±5 / ±11 / ±19 已废弃，只保留这一套），
  // 悬停星球时界面不会因指针移动产生可感知漂移。
  const starX = useTransform(smoothX, (value) => value * -3)
  const starY = useTransform(smoothY, (value) => value * -3)
  const ringX = useTransform(smoothX, (value) => value * -2)
  const ringY = useTransform(smoothY, (value) => value * -2)
  const topX = useTransform(smoothX, (value) => value * -1)
  const topY = useTransform(smoothY, (value) => value * -1)

  // 舞台尺寸：地球、星球与避让几何都从这里推导
  useEffect(() => {
    const element = stageRef.current
    if (!element) return undefined

    const measure = () => {
      const width = Math.round(element.clientWidth)
      const height = Math.round(element.clientHeight)
      setStageSize((previous) =>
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
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // 转场兜底：无论入场动画是否被打断，1.1s 后所有节点直接落到终态
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSettled(true)
      setEarthEntered(true)
    }, ENTRY_FALLBACK_MS)
    return () => window.clearTimeout(timer)
  }, [])

  // 地球放大入场：下一帧切终态，保证首帧仍能看到“极小光点”。
  // 不直接在 effect 体内 setState；settled 提前到来时由渲染层派生为终态。
  useEffect(() => {
    const raf = window.requestAnimationFrame(() => setEarthEntered(true))
    return () => window.cancelAnimationFrame(raf)
  }, [])

  // 视差开关：窄屏（< 768）与 prefers-reduced-motion 直接归零
  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)')
    const update = () => {
      const enabled = !query.matches && window.innerWidth >= 768
      setParallaxEnabled(enabled)
      if (!enabled) {
        pointerX.set(0)
        pointerY.set(0)
      }
    }

    update()
    query.addEventListener?.('change', update)
    window.addEventListener('resize', update)
    return () => {
      query.removeEventListener?.('change', update)
      window.removeEventListener('resize', update)
    }
  }, [pointerX, pointerY])

  // 全场唯一一层 pointermove：只写两个 motion value，不做 setState
  useEffect(() => {
    if (!parallaxEnabled) return undefined

    const handleMove = (event) => {
      pointerX.set((event.clientX / window.innerWidth) * 2 - 1)
      pointerY.set((event.clientY / window.innerHeight) * 2 - 1)
    }

    window.addEventListener('pointermove', handleMove, { passive: true })
    return () => window.removeEventListener('pointermove', handleMove)
  }, [parallaxEnabled, pointerX, pointerY])

  useEffect(
    () => () => {
      if (noticeTimerRef.current) window.clearTimeout(noticeTimerRef.current)
    },
    [],
  )

  const notify = useCallback((message, tone = 'info') => {
    if (noticeTimerRef.current) window.clearTimeout(noticeTimerRef.current)
    setNotice({ message, tone, key: Date.now() })
    noticeTimerRef.current = window.setTimeout(() => {
      setNotice(null)
      noticeTimerRef.current = null
    }, TOAST_DURATION)
  }, [])

  // 地球约屏幕 1/3 宽，同时受舞台高度约束
  const earthSize = useMemo(
    () =>
      Math.round(
        Math.max(140, Math.min(stageSize.width * 0.33, stageSize.height * 0.62)),
      ),
    [stageSize.width, stageSize.height],
  )

  const planetSize = useMemo(
    () =>
      Math.round(
        Math.max(
          42,
          Math.min(104, Math.min(stageSize.width * 0.068, stageSize.height * 0.15)),
        ),
      ),
    [stageSize.width, stageSize.height],
  )

  // 管理员模块只在该视角下进入纵深布局，不灰掉、不占位
  const visibleModules = useMemo(
    () => orbitModules.filter((module) => !module.adminOnly || role === 'admin'),
    [role],
  )

  const layout = useMemo(
    () =>
      computeDepthLayout({
        width: stageSize.width,
        height: stageSize.height,
        earthSize,
        planetSize,
        modules: visibleModules,
      }),
    [stageSize.width, stageSize.height, earthSize, planetSize, visibleModules],
  )

  const moduleHandlers = useMemo(
    () => ({
      chat: onEnterChat,
      console: onEnterConsole,
      archive: onEnterCodex,
    }),
    [onEnterChat, onEnterConsole, onEnterCodex],
  )

  const beginWarp = useCallback((target, callback, missingMessage) => {
    if (warpPendingRef.current) return
    warpPendingRef.current = { callback, missingMessage }
    setHoverNode(null)
    setEarthHovered(false)
    setWarpTarget(target)
  }, [])

  const completeWarp = useCallback(() => {
    const pending = warpPendingRef.current
    if (!pending) return
    warpPendingRef.current = null

    if (typeof pending.callback === 'function') {
      pending.callback()
      return
    }

    setWarpTarget(null)
    notify(pending.missingMessage, 'info')
  }, [notify])

  const handleHoverChange = useCallback((node, active) => {
    if (active) {
      setHoverNode(node)
      return
    }
    setHoverNode((previous) => (previous?.id === node.id ? null : previous))
  }, [])

  const handleEarthHover = useCallback((active) => setEarthHovered(active), [])

  const handleSelect = useCallback(
    (node) => {
      if (node.status !== 'active') return
      beginWarp(
        `planet:${node.id}`,
        moduleHandlers[node.id],
        `「${node.name}」入口尚未接入`,
      )
    },
    [beginWarp, moduleHandlers],
  )

  const handleLockedSelect = useCallback(
    () => {
      if (warpPendingRef.current) return
      // 所有未解锁星域统一提示，绝不进入空白页。
      notify('[ 警告：该星域尚未建立通讯协议 ]', 'locked')
    },
    [notify],
  )

  const dismissTutorial = useCallback(() => {
    try {
      window.localStorage.setItem('has_played_tutorial', '1')
    } catch {
      // localStorage 不可用时仅关闭本次提示
    }
    setTutorialVisible(false)
  }, [])

  const handleEnterWorldMap = useCallback(
    () => beginWarp('earth', onEnterWorldMap, '世界地图回调已预留，等待接入'),
    [beginWarp, onEnterWorldMap],
  )

  const handleOpenProfile = useCallback(() => {
    if (typeof onEnterSetup === 'function') {
      onEnterSetup()
      return
    }
    notify('个人中心入口已预留', 'info')
  }, [notify, onEnterSetup])

  const handleOpenSettings = useCallback(
    () => notify('系统设置入口已预留', 'info'),
    [notify],
  )

  const warpActive = warpTarget !== null
  const warpDuration = warpTarget === 'earth' ? EARTH_WARP_DURATION : WARP_DURATION

  // 全部悬停信息只走屏幕正下方这一行遥测（旧悬浮卡已删除，不并存）。
  const telemetryNode =
    hoverNode ??
    (earthHovered
      ? { id: 'earth', name: '世界沙盘', status: 'active' }
      : null)

  return (
    <motion.div
      className="absolute inset-0 z-40 overflow-hidden bg-tech-bg"
      initial={{ opacity: 0, scale: 1.02, filter: 'blur(8px)' }}
      animate={{ opacity: 1, scale: 1, filter: 'blur(0px)' }}
      exit={{
        opacity: 0,
        // Hub 退场压到 0.12s：星球已被点击放大淡出，子页面立刻从底部上浮
        transition: { duration: 0.12, ease: 'easeOut' },
      }}
      transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
      onPointerDown={() => setSettled(true)}
    >
      {/* 本视图动效所需 keyframes（纯 CSS） */}
      <style>{`
        @keyframes hub-warp-streaks {
          0% { opacity: 0; transform: scale(.82); }
          34% { opacity: .55; }
          100% { opacity: 0; transform: scale(1.5); }
        }
        @keyframes hub-stage-breathe {
          0%, 100% { opacity: .2; transform: translate(-50%, -50%) scale(1); }
          50% { opacity: .34; transform: translate(-50%, -50%) scale(1.05); }
        }
      `}</style>

      {/* ---- 第 0 层：底层星空（视差幅度最小） ---- */}
      <motion.div
        className="absolute inset-0 z-0"
        style={{ x: starX, y: starY }}
        initial={false}
      >
        <motion.div
          className="absolute inset-0"
          initial={false}
          animate={warpActive ? { opacity: 0.38 } : { opacity: 1 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
        >
          <HubBackdrop />
        </motion.div>
      </motion.div>

      {/* ---- 第 1 层：巨型全息星环（中层视差） ---- */}
      <motion.div
        className="absolute inset-0 z-[1]"
        style={{ x: ringX, y: ringY }}
        initial={false}
      >
        <HoloRings reduced={!parallaxEnabled} warpActive={warpActive} />
      </motion.div>

      {/* ---- 第 2 层：星球与 HUD（视差幅度最大） ---- */}
      <motion.div
        className="absolute inset-0 z-10"
        style={{ x: topX, y: topY }}
        initial={false}
      >
        <div
          ref={stageRef}
          className="absolute inset-x-0 bottom-[66px] top-[72px] sm:bottom-[72px] sm:top-[80px]"
          style={{ zIndex: 10 }}
        >
          {/* 地球身后的环境引力场 */}
          <div
            aria-hidden
            className="pointer-events-none absolute h-[72vmin] w-[72vmin] -translate-x-1/2 -translate-y-1/2 rounded-full"
            style={{
              left: `${EARTH_ORIGIN.x}%`,
              top: `${EARTH_ORIGIN.y}%`,
              background:
                'radial-gradient(circle, rgba(37,99,235,0.2) 0%, rgba(56,189,248,0.07) 40%, transparent 70%)',
              filter: 'blur(22px)',
              opacity: warpActive ? 0.2 : 1,
              transition: 'opacity 600ms ease',
              animation: warpActive ? 'none' : 'hub-stage-breathe 7s ease-in-out infinite',
            }}
          />

          {/* 极淡的纵深参考线 */}
          <div
            aria-hidden
            className="pointer-events-none absolute left-1/2 top-[4%] bottom-[4%] w-px -translate-x-1/2 bg-gradient-to-b from-transparent via-cyan-200/5 to-transparent"
            style={{ opacity: warpActive ? 0.15 : 1, transition: 'opacity 600ms ease' }}
          />
          <div
            aria-hidden
            className="pointer-events-none absolute left-[4%] right-[4%] top-1/2 h-px -translate-y-1/2 bg-gradient-to-r from-transparent via-cyan-200/5 to-transparent"
            style={{ opacity: warpActive ? 0.15 : 1, transition: 'opacity 600ms ease' }}
          />

          {/* 入场水波纹：1 层两道圆环，从地球中心扩散后熄灭 */}
          {!warpActive &&
            [0, 1].map((index) => (
              <motion.span
                key={`entry-ripple-${index}`}
                aria-hidden
                className="pointer-events-none absolute rounded-full"
                initial={{ opacity: 0.5, scale: 0.16 }}
                animate={{ opacity: 0, scale: index === 0 ? 3.2 : 4.4 }}
                transition={{
                  duration: 1.0,
                  delay: 0.14 + index * 0.16,
                  ease: 'easeOut',
                }}
                style={{
                  left: `${EARTH_ORIGIN.x}%`,
                  top: `${EARTH_ORIGIN.y}%`,
                  width: earthSize,
                  height: earthSize,
                  marginLeft: -earthSize / 2,
                  marginTop: -earthSize / 2,
                  border: `1px solid rgba(125,232,255,${index === 0 ? 0.34 : 0.2})`,
                  boxShadow: '0 0 32px rgba(34,211,238,0.16)',
                  zIndex: 4,
                }}
              />
            ))}

          {/* 地球入场光晕爆发：scale + opacity + blur，避免大面积 box-shadow 动画 */}
          <motion.span
            aria-hidden
            className="pointer-events-none absolute rounded-full"
            initial={{ opacity: 0, scale: 0.35 }}
            animate={{ opacity: [0, 0.7, 0.32, 0], scale: [0.35, 1.15, 1.9, 2.6] }}
            transition={{ duration: 1.15, times: [0, 0.32, 0.62, 1], ease: 'easeOut' }}
            style={{
              left: `${EARTH_ORIGIN.x}%`,
              top: `${EARTH_ORIGIN.y}%`,
              width: earthSize * 1.15,
              height: earthSize * 1.15,
              marginLeft: -earthSize * 0.575,
              marginTop: -earthSize * 0.575,
              background:
                'radial-gradient(circle, rgba(236,254,255,0.5) 0%, rgba(125,232,255,0.26) 34%, rgba(34,211,238,0.1) 56%, transparent 72%)',
              filter: 'blur(10px)',
              zIndex: 5,
            }}
          />

          <div
            aria-hidden
            className="pointer-events-none absolute inset-0 z-[5]"
            style={{
              background:
                'radial-gradient(circle at 50% 50%, transparent 12%, rgba(2,6,12,0.28) 48%, rgba(1,3,8,0.66) 76%, rgba(0,0,0,0.92) 100%)',
              opacity: warpActive ? 1 : 0,
              transition: 'opacity 600ms ease',
            }}
          />

          {/* 中心地球：从极小光点放大入场；点击后 0.46s 穿透进入世界沙盘。
              入场用 CSS 过渡（settled 时直接落终态），镜头推进用 Framer Motion，
              两者作用在不同节点上，互不覆盖 transform。 */}
          <div
            className="pointer-events-none absolute inset-0 z-30"
            style={{
              transformOrigin: `${EARTH_ORIGIN.x}% ${EARTH_ORIGIN.y}%`,
              opacity: settled || earthEntered ? 1 : 0,
              transform: `scale(${settled || earthEntered ? 1 : 0.05})`,
              filter: settled || earthEntered ? 'none' : 'blur(14px)',
              transition: settled
                ? 'none'
                : 'opacity 0.95s cubic-bezier(0.4,0,0.9,0.35), transform 0.95s cubic-bezier(0.4,0,0.9,0.35), filter 0.95s ease',
            }}
          >
            <motion.div
              className="absolute inset-0"
              initial={false}
              animate={
                warpTarget === 'earth'
                  ? { scale: 3, opacity: 0 }
                  : warpActive
                    ? { scale: 0.58, opacity: 0.12 }
                    : { scale: 1, opacity: 1 }
              }
              transition={
                warpTarget === 'earth'
                  ? { duration: EARTH_WARP_DURATION, ease: 'easeIn' }
                  : { duration: 0.2, ease: 'easeOut' }
              }
              onAnimationComplete={() => {
                if (warpTarget === 'earth') completeWarp()
              }}
            >
              <CenterEarth
                size={earthSize}
                origin={{ x: EARTH_ORIGIN.x, y: EARTH_ORIGIN.y }}
                focusMode={
                  warpActive ? (warpTarget === 'earth' ? 'focus' : 'dimmed') : 'idle'
                }
                onClick={handleEnterWorldMap}
                onHoverChange={handleEarthHover}
              />
            </motion.div>
          </div>

          {/* Z 轴纵深星球层：静态坐标 + 呼吸浮动 + 悬停暂停 */}
          <DeepField
            layout={layout}
            settled={settled}
            warpTarget={warpTarget}
            warpActive={warpActive}
            onSelect={handleSelect}
            onLockedClick={handleLockedSelect}
            onWarpComplete={completeWarp}
            onHoverChange={handleHoverChange}
          />

        </div>

        <HubHUD
          nodes={visibleModules}
          warping={warpActive}
          onOpenProfile={handleOpenProfile}
          onOpenSettings={handleOpenSettings}
        />

        {/* 悬停：屏幕正下方单行等宽发光文字（旧悬浮卡片已删除，不并存） */}
        <AnimatePresence>
          {telemetryNode && !warpActive && (
            <motion.div
              key="hover-telemetry"
              className="pointer-events-none absolute bottom-11 left-1/2 z-[60] -translate-x-1/2 whitespace-nowrap font-mono text-[10px] tracking-[0.24em] sm:text-[11px]"
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 4 }}
              transition={{ duration: 0.18, ease: 'easeOut' }}
              style={{
                color: 'rgba(186,247,255,0.86)',
                textShadow:
                  '0 0 10px rgba(125,232,255,0.55), 0 0 26px rgba(56,189,248,0.28)',
              }}
            >
              <span style={{ color: 'rgba(125,232,255,0.55)' }}>&gt; </span>
              {telemetryNode.name}
              <span style={{ color: 'rgba(255,255,255,0.28)' }}> // </span>
              {telemetryNode.status === 'active' ? 'READY' : 'LOCKED'}
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      {/* ---- 新手引导：底部全息提示，点击写入 has_played_tutorial 后消失 ---- */}
      <AnimatePresence>
        {tutorialVisible && !warpActive && !notice && (
          <motion.button
            key="hub-tutorial"
            type="button"
            onClick={dismissTutorial}
            className="absolute bottom-20 left-1/2 z-[65] -translate-x-1/2 whitespace-nowrap rounded-sm border px-4 py-2 font-mono text-[10px] tracking-[0.16em] backdrop-blur-sm sm:text-[11px]"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: [0.7, 1, 0.7] }}
            exit={{ opacity: 0, y: 6 }}
            transition={{
              opacity: { duration: 2.6, repeat: Infinity, ease: 'easeInOut' },
              y: { duration: 0.24, ease: 'easeOut' },
            }}
            style={{
              borderColor: 'rgba(125,232,255,0.3)',
              color: 'rgba(214,244,255,0.92)',
              background: 'rgba(8,24,40,0.42)',
              boxShadow:
                '0 0 22px rgba(56,189,248,0.14), inset 0 0 18px rgba(125,232,255,0.06)',
              textShadow: '0 0 10px rgba(125,232,255,0.45)',
            }}
          >
            <span style={{ color: 'rgba(125,232,255,0.62)' }}>&gt; </span>
            系统提示：请点击【接入世界】接入首个目标，开始你的评测。
          </motion.button>
        )}
      </AnimatePresence>

      {/* ---- 右下角：极简兑换入口（与星球不重叠） ---- */}
      <HubBottomNav
        disabled={warpActive}
        onExchange={() => notify('兑换系统入口已预留，等待接入', 'info')}
      />

      {/* 镜头推进：只保留“背景变暗”（0.2s），不再有全屏爆蓝光/光幕扫射 */}
      {warpActive && (
        <motion.div
          key={`warp-dim-${warpTarget}`}
          aria-hidden
          className="pointer-events-none absolute inset-0 z-[80] bg-black"
          initial={{ opacity: 0 }}
          animate={{ opacity: 0.62 }}
          transition={{ duration: warpDuration, ease: 'easeIn' }}
        />
      )}

      {/* 穿透期间拦截所有点击，避免重复触发跳转 */}
      {warpActive && <div aria-hidden className="absolute inset-0 z-[95]" />}

      {/* ---- 行星 / 系统反馈 ---- */}
      <div
        className="pointer-events-none absolute inset-x-0 bottom-24 z-[70] flex justify-center px-4"
        aria-live="polite"
      >
        <AnimatePresence mode="wait">
          {notice && (
            <motion.div
              key={notice.key}
              role="status"
              className="pointer-events-auto flex items-center gap-2.5 rounded-md border bg-cyan-950/20 px-4 py-2.5 backdrop-blur-md"
              style={{
                borderColor:
                  notice.tone === 'locked'
                    ? 'rgba(251,191,36,0.28)'
                    : 'rgba(125,232,255,0.24)',
                boxShadow:
                  notice.tone === 'locked'
                    ? '0 0 30px rgba(251,191,36,0.1)'
                    : '0 0 30px rgba(56,189,248,0.12)',
              }}
              initial={{ opacity: 0, y: 10, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 6, scale: 0.98 }}
              transition={{ duration: 0.2, ease: 'easeOut' }}
            >
              {notice.tone === 'locked' ? (
                <Lock size={13} strokeWidth={1.8} className="text-amber-300/75" />
              ) : (
                <Info size={13} strokeWidth={1.8} className="text-cyan-200/75" />
              )}
              <span className="text-[11px] tracking-[0.1em] text-white/85">
                {notice.message}
              </span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  )
}
