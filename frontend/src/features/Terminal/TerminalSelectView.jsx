import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  ArrowLeft,
  Radar,
  Search,
  Signal,
  Sparkles,
  Unplug,
  X,
} from 'lucide-react'
import { useChatStore } from '@/features/Chat/stores/useChatStore'
import {
  HSC_CHARACTERS,
  getCharacterTags,
} from '@mock/hscData'

/**
 * 众生探测仪 · 全屏雷达星图（Phase 3 重构）。
 *
 * 布局：
 *   顶部 单一搜索框（左上返回中枢）
 *   中央 全息雷达波纹 + 角色星点
 *   底部 最近连接
 *
 * 交互：点击星点 → 星点飞向屏幕中央放大，周围浮现 HSC 标签，
 * 不立刻打开右侧栏；由「打开全息档案 / 建立连接」决定下一步。
 *
 * 纯 CSS + Framer Motion，不引入任何 3D 库。数据只读 @mock/hscData 与 useChatStore。
 */

const MAX_RECENT = 3
const ROTATE = [0.22, 1, 0.36, 1]

const TONE_DOT = {
  online: 'bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.9)]',
  standby: 'bg-amber-400 shadow-[0_0_10px_rgba(251,191,36,0.85)]',
  offline: 'bg-slate-500 shadow-[0_0_8px_rgba(100,116,139,0.6)]',
}

const LAYER_TONE = {
  表层身份: { text: 'text-cyan-100', border: 'border-cyan-300/25', bg: 'bg-cyan-400/[0.05]' },
  隐藏身份: { text: 'text-sky-200', border: 'border-sky-400/25', bg: 'bg-sky-400/[0.05]' },
  关系身份: { text: 'text-cyan-200/70', border: 'border-cyan-300/15', bg: 'bg-cyan-400/[0.03]' },
}

/** 星点布局：≤6 个单圈，更多则内外两圈；返回百分比坐标。 */
function buildLayout(count) {
  if (!count) return []
  if (count <= 6) {
    return Array.from({ length: count }, (_, index) => {
      const angle = -Math.PI / 2 + (index * Math.PI * 2) / count
      return { x: 50 + Math.cos(angle) * 24, y: 50 + Math.sin(angle) * 26 }
    })
  }

  const innerCount = Math.min(5, Math.max(3, Math.ceil(count * 0.34)))
  const inner = Array.from({ length: innerCount }, (_, index) => {
    const angle = -Math.PI / 2 + (index * Math.PI * 2) / innerCount
    return { x: 50 + Math.cos(angle) * 17, y: 50 + Math.sin(angle) * 19 }
  })
  const outerCount = count - innerCount
  const outer = Array.from({ length: outerCount }, (_, index) => {
    const angle = -Math.PI / 2 + Math.PI / outerCount + (index * Math.PI * 2) / outerCount
    return { x: 50 + Math.cos(angle) * 34, y: 50 + Math.sin(angle) * 34 }
  })
  return [...inner, ...outer]
}

function matchesQuery(character, query) {
  const keyword = query.trim().toLowerCase()
  if (!keyword) return true
  const tagLabels = getCharacterTags(character).map((tag) => tag.label)
  const identities = character.identities.flatMap((item) => [item.label, item.value])
  return [
    character.name,
    character.code,
    character.tier,
    character.role,
    character.status,
    ...tagLabels,
    ...identities,
  ]
    .join(' ')
    .toLowerCase()
    .includes(keyword)
}

function useRecentAnchors() {
  const messages = useChatStore((state) => state.messages)

  return useMemo(() => {
    const anchors = []
    const seen = new Set()
    for (let index = messages.length - 1; index >= 0; index -= 1) {
      if (anchors.length >= MAX_RECENT) break
      const message = messages[index]
      if (message.role !== 'ai') continue
      const character = HSC_CHARACTERS.find(
        (item) => item.id === message.characterId || item.name === message.name,
      )
      if (!character || seen.has(character.id)) continue
      seen.add(character.id)
      anchors.push({ character, time: message.time, excerpt: message.text })
    }
    return anchors
  }, [messages])
}

const pickLabelOffsets = [
  { x: -118, y: -84, delay: 0.08 },
  { x: 96, y: -96, delay: 0.16 },
  { x: -126, y: 44, delay: 0.24 },
  { x: 108, y: 52, delay: 0.32 },
  { x: 0, y: -120, delay: 0.2 },
  { x: 0, y: 112, delay: 0.28 },
]

function FocusStage({ character, onOpenDossier, onConnect, onClear }) {
  const tags = getCharacterTags(character)
  const labels = [
    ...character.identities.slice(0, 2).map((item) => item.value),
    ...tags.slice(0, 4).map((tag) => tag.label),
  ].slice(0, 6)

  return (
    <div className="absolute inset-0 z-30 flex items-center justify-center">
      {/* 背景压暗，但不使用纯黑底板 */}
      <motion.div
        aria-hidden
        className="absolute inset-0 bg-[#020814]/70 backdrop-blur-[2px]"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: 0.25 }}
        onClick={onClear}
      />

      <div className="relative flex h-full w-full items-center justify-center">
        {/* 中央放大的星点 */}
        <motion.div
          key={`focus-${character.id}`}
          layoutId={`star-${character.id}`}
          transition={{ duration: 0.42, ease: ROTATE }}
          className="relative z-10 flex h-28 w-28 items-center justify-center rounded-full border border-cyan-200/70 bg-[radial-gradient(circle,rgba(34,211,238,0.22),rgba(6,16,25,0.7)_74%)] shadow-[0_0_60px_rgba(34,211,238,0.45)]"
        >
          <span className="font-mono text-lg tracking-[0.08em] text-cyan-50">
            {character.name.slice(0, 1)}
          </span>
          <motion.span
            aria-hidden
            className="absolute inset-0 rounded-full border border-cyan-300/60"
            initial={{ scale: 0.9, opacity: 0.85 }}
            animate={{ scale: 2.4, opacity: 0 }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeOut' }}
          />
        </motion.div>

        {/* 周围浮现 HSC 标签 */}
        {labels.map((label, index) => {
          const offset = pickLabelOffsets[index] ?? pickLabelOffsets[0]
          return (
            <motion.span
              key={`${character.id}-label-${index}`}
              initial={{ opacity: 0, scale: 0.8, x: 0, y: 0 }}
              animate={{ opacity: 1, scale: 1, x: offset.x, y: offset.y }}
              exit={{ opacity: 0, scale: 0.8 }}
              transition={{ duration: 0.34, delay: offset.delay, ease: ROTATE }}
              className="pointer-events-none absolute z-20 whitespace-nowrap rounded-sm border border-cyan-300/25 bg-cyan-400/[0.06] px-2.5 py-1 font-mono text-[9px] tracking-[0.12em] text-cyan-100/80"
              style={{ boxShadow: '0 0 18px rgba(34,211,238,0.12)' }}
            >
              {label}
            </motion.span>
          )
        })}

        {/* 角色名与操作 */}
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 12 }}
          transition={{ duration: 0.3, delay: 0.1 }}
          className="absolute bottom-[12%] left-1/2 z-20 w-[min(420px,86vw)] -translate-x-1/2 text-center"
        >
          <p className="font-mono text-[9px] tracking-[0.28em] text-cyan-300/55">
            {character.code} · {character.tier}
          </p>
          <h2 className="mt-1 text-2xl font-medium tracking-[0.16em] text-white">
            {character.name}
          </h2>
          <p className="mt-1 flex items-center justify-center gap-2 font-mono text-[9px] tracking-[0.12em] text-gray-400">
            <span className={`h-1.5 w-1.5 rounded-full ${TONE_DOT[character.tone] || TONE_DOT.offline}`} />
            {character.status} · SIGNAL {character.signal}
          </p>
          <div className="mt-4 flex items-center justify-center gap-2">
            <button
              type="button"
              onClick={onClear}
              className="rounded-sm border border-white/12 px-3 py-1.5 text-xs text-white/55 transition-colors hover:border-white/25 hover:text-white"
            >
              收起
            </button>
            <button
              type="button"
              onClick={onOpenDossier}
              className="rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-4 py-1.5 text-xs text-cyan-100 transition-colors hover:border-cyan-300/60 hover:bg-cyan-400/20"
            >
              打开全息档案
            </button>
            <button
              type="button"
              onClick={onConnect}
              className="rounded-sm border border-cyan-300/45 px-4 py-1.5 text-xs text-cyan-50 transition-colors hover:bg-cyan-400/15"
            >
              建立连接
            </button>
          </div>
        </motion.div>
      </div>
    </div>
  )
}

function HoloDossier({ character, onClose, onConnect }) {
  const tags = getCharacterTags(character)
  const layers = character.identities.filter((item) => item.label !== '关系身份')

  return (
    <motion.div
      className="fixed inset-0 z-[60] flex items-center justify-center px-4 py-8"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.22 }}
      onClick={onClose}
    >
      <div aria-hidden className="absolute inset-0 bg-[#020814]/78 backdrop-blur-[3px]" />

      <motion.div
        role="dialog"
        aria-modal="true"
        aria-labelledby="dossier-title"
        initial={{ opacity: 0, y: 26, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 18, scale: 0.98 }}
        transition={{ duration: 0.34, ease: ROTATE }}
        onClick={(event) => event.stopPropagation()}
        className="relative flex max-h-full w-full max-w-[520px] flex-col overflow-hidden rounded-sm border border-cyan-300/25 bg-white/[0.03] backdrop-blur-xl"
        style={{ boxShadow: '0 0 60px rgba(34,211,238,0.12)' }}
      >
        {/* 极细发光边框（无深色底板） */}
        <span aria-hidden className="pointer-events-none absolute inset-0 border border-cyan-200/20" />
        <span
          aria-hidden
          className="pointer-events-none absolute left-0 top-0 h-10 w-px bg-gradient-to-b from-cyan-200/80 to-transparent"
        />
        <span
          aria-hidden
          className="pointer-events-none absolute bottom-0 right-0 h-10 w-px bg-gradient-to-t from-cyan-200/50 to-transparent"
        />

        <header className="relative flex items-start justify-between gap-4 border-b border-cyan-300/12 px-5 pb-4 pt-5">
          <div className="min-w-0">
            <p className="font-mono text-[8px] tracking-[0.26em] text-cyan-300/50">
              HOLO DOSSIER · {character.code}
            </p>
            <h2
              id="dossier-title"
              className="mt-1.5 truncate text-3xl font-semibold tracking-[0.12em] text-white"
            >
              {character.name}
            </h2>
            <p className="mt-1 flex items-center gap-2 font-mono text-[10px] tracking-[0.12em] text-gray-400">
              <span className={`h-1.5 w-1.5 rounded-full ${TONE_DOT[character.tone] || TONE_DOT.offline}`} />
              {character.status}
              <span className="text-white/20">/</span>
              {character.role}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭全息档案"
            className="rounded-sm border border-white/12 p-1.5 text-white/50 transition-colors hover:border-white/25 hover:text-white"
          >
            <X size={15} />
          </button>
        </header>

        <div className="relative min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-5">
          {layers.map((layer, index) => {
            const tone = LAYER_TONE[layer.label] || LAYER_TONE['关系身份']
            return (
              <section
                key={layer.label}
                className={`border-l-2 ${tone.border} ${tone.bg} py-2.5 pl-3 pr-3`}
              >
                <p className="font-mono text-[8px] tracking-[0.22em] text-white/40">
                  0{index + 1} · {layer.label}
                </p>
                <p className={`mt-1.5 text-sm leading-relaxed ${tone.text}`}>
                  {layer.value}
                </p>
              </section>
            )
          })}

          {/* 致命冲突：暗红克制配色 */}
          {character.conflicts?.length > 0 && (
            <section className="border-l-2 border-rose-900/70 bg-rose-950/25 py-2.5 pl-3 pr-3">
              <p className="flex items-center gap-2 font-mono text-[8px] tracking-[0.22em] text-rose-200/60">
                <span className="rounded-sm bg-rose-900/40 px-1 text-rose-100/80">!</span>
                致命冲突
              </p>
              <div className="mt-1.5 space-y-1.5">
                {character.conflicts.map((conflict) => (
                  <p key={conflict} className="text-[12px] leading-relaxed text-rose-100/60">
                    {conflict}
                  </p>
                ))}
              </div>
            </section>
          )}

          {tags.length > 0 && (
            <section className="border-t border-cyan-300/10 pt-3">
              <p className="font-mono text-[8px] tracking-[0.22em] text-white/35">HSC TAGS</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {tags.map((tag) => (
                  <span
                    key={tag.id}
                    title={tag.categoryName}
                    className="rounded-sm border border-cyan-300/15 px-2 py-0.5 font-mono text-[9px] tracking-[0.1em] text-cyan-200/60"
                  >
                    {tag.label}
                  </span>
                ))}
              </div>
            </section>
          )}
        </div>

        <footer className="relative border-t border-cyan-300/12 px-5 py-4">
          <button
            type="button"
            onClick={onConnect}
            className="dossier-connect flex w-full items-center justify-center gap-2 rounded-sm border border-cyan-300/45 py-3 font-mono text-[11px] tracking-[0.22em] text-cyan-50 transition-colors hover:bg-cyan-400/15"
          >
            <Signal size={14} strokeWidth={1.8} />
            建立连接
          </button>
          <p className="mt-2 text-center font-mono text-[8px] tracking-[0.12em] text-white/30">
            连接后进入意识链路 · 可随时返回中枢
          </p>
        </footer>
      </motion.div>
    </motion.div>
  )
}

export default function TerminalSelectView({ onBack, onEnterChat }) {
  const [query, setQuery] = useState('')
  const [focusedId, setFocusedId] = useState(null)
  const [dossierOpen, setDossierOpen] = useState(false)
  const recent = useRecentAnchors()

  const visible = useMemo(
    () => HSC_CHARACTERS.filter((character) => matchesQuery(character, query)),
    [query],
  )
  const layout = useMemo(() => buildLayout(visible.length), [visible.length])
  const focused = useMemo(
    () => HSC_CHARACTERS.find((character) => character.id === focusedId) || null,
    [focusedId],
  )

  const clearFocus = () => {
    setDossierOpen(false)
    setFocusedId(null)
  }

  const connect = (character) => {
    if (!character) return
    setDossierOpen(false)
    setFocusedId(null)
    onEnterChat?.(character)
  }

  // Esc：先关档案，再退焦点；两者都没有时交给上层（App）处理返回
  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key !== 'Escape') return
      if (dossierOpen) {
        setDossierOpen(false)
        event.stopPropagation()
      } else if (focusedId) {
        setFocusedId(null)
        event.stopPropagation()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [dossierOpen, focusedId])

  return (
    <section className="relative h-full w-full overflow-hidden bg-tech-bg text-gray-200">
      <style>{`
        @keyframes radar-rotate { to { transform: rotate(360deg); } }
        @keyframes radar-ping {
          0% { transform: scale(0.55); opacity: 0.55; }
          100% { transform: scale(1.65); opacity: 0; }
        }
        @keyframes radar-star-pulse {
          0%, 100% { opacity: 0.45; }
          50% { opacity: 1; }
        }
        @keyframes dossier-connect-breathe {
          0%, 100% { box-shadow: 0 0 12px rgba(34,211,238,0.15); }
          50% { box-shadow: 0 0 26px rgba(34,211,238,0.38); }
        }
        .radar-sweep {
          background: conic-gradient(from 0deg, rgba(124,232,255,0.16), rgba(124,232,255,0.04) 42deg, transparent 90deg);
          animation: radar-rotate 9s linear infinite;
        }
        .dossier-connect {
          animation: dossier-connect-breathe 2.8s ease-in-out infinite;
        }
        @media (prefers-reduced-motion: reduce) {
          .radar-sweep, .dossier-connect { animation: none !important; }
        }
      `}</style>

      {/* 深空背景 + 星尘 */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'radial-gradient(ellipse 70% 66% at 50% 46%, rgba(11,38,58,0.55) 0%, rgba(4,12,24,0.78) 52%, #02060d 100%), radial-gradient(50% 40% at 12% 12%, rgba(76,29,149,0.18), transparent 70%)',
        }}
      />

      {/* 顶部：返回 + 单一搜索框 */}
      <header className="relative z-40 flex items-center gap-3 px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={onBack}
          className="flex shrink-0 items-center gap-2 rounded-sm border border-cyan-300/20 px-3 py-1.5 font-mono text-[10px] tracking-[0.14em] text-cyan-100/70 transition-colors hover:border-cyan-300/50 hover:text-white"
        >
          <ArrowLeft size={13} strokeWidth={1.8} />
          <span className="hidden sm:inline">返回中枢</span>
        </button>

        <div className="relative mx-auto flex w-full max-w-lg items-center gap-2 rounded-sm border border-cyan-300/25 bg-white/[0.03] px-3 py-2 focus-within:border-cyan-300/55">
          <Search size={14} strokeWidth={1.7} className="shrink-0 text-cyan-200/55" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索角色 / 代号 / 标签…"
            aria-label="搜索角色"
            className="min-w-0 flex-1 bg-transparent text-sm text-white outline-none placeholder:text-white/25 [&::-webkit-search-cancel-button]:hidden"
          />
          <span className="hidden shrink-0 font-mono text-[8px] tracking-[0.14em] text-white/30 sm:block">
            {visible.length} / {HSC_CHARACTERS.length}
          </span>
        </div>

        <span className="hidden shrink-0 font-mono text-[9px] tracking-[0.16em] text-cyan-300/40 lg:block">
          HSC-12 · RADAR
        </span>
      </header>

      {/* 雷达区 */}
      <div className="relative z-10 h-[calc(100%-132px)] min-h-[420px] w-full">
        {/* 雷达底盘：同心圆 + 十字 + 扫描扇面 */}
        <div className="pointer-events-none absolute left-1/2 top-1/2 h-[min(78vh,720px)] w-[min(78vh,720px)] -translate-x-1/2 -translate-y-1/2">
          {[0.32, 0.52, 0.7, 0.88].map((scale) => (
            <span
              key={scale}
              aria-hidden
              className="absolute rounded-full border border-cyan-300/[0.14]"
              style={{ inset: `${(1 - scale) * 50}%`, boxShadow: 'inset 0 0 24px rgba(34,211,238,0.04)' }}
            />
          ))}
          <span aria-hidden className="absolute inset-0 rounded-full border border-cyan-300/20" />
          <span aria-hidden className="absolute left-1/2 top-0 h-full w-px bg-cyan-300/[0.1]" />
          <span aria-hidden className="absolute left-0 top-1/2 h-px w-full bg-cyan-300/[0.1]" />
          <div className="radar-sweep absolute inset-0 rounded-full" />
          {[0, 1, 2].map((ring) => (
            <span
              key={ring}
              aria-hidden
              className="absolute inset-0 rounded-full border border-cyan-300/30"
              style={{ animation: `radar-ping 4.4s ease-out ${ring * 1.35}s infinite` }}
            />
          ))}
          <span
            aria-hidden
            className="absolute left-1/2 top-1/2 h-16 w-16 -translate-x-1/2 -translate-y-1/2 rounded-full"
            style={{ background: 'radial-gradient(circle, rgba(34,211,238,0.28), transparent 70%)' }}
          />
        </div>

        {/* 角色星点 */}
        {visible.map((character, index) => {
          const position = layout[index]
          if (!position) return null
          const isFocused = character.id === focusedId
          return (
            <motion.button
              key={character.id}
              type="button"
              layoutId={isFocused ? undefined : `star-${character.id}`}
              onClick={() => {
                setFocusedId(character.id)
                setDossierOpen(false)
              }}
              aria-label={`聚焦 ${character.name}`}
              initial={{ opacity: 0, scale: 0.6 }}
              animate={{ opacity: isFocused ? 0 : 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.6 }}
              transition={{ duration: 0.35, delay: Math.min(index, 18) * 0.02 }}
              className="group absolute z-20 flex -translate-x-1/2 -translate-y-1/2 flex-col items-center focus-visible:outline-none"
              style={{ left: `${position.x}%`, top: `${position.y}%` }}
            >
              <span
                className="relative flex h-9 w-9 items-center justify-center rounded-full border border-cyan-300/35 bg-[radial-gradient(circle,rgba(34,211,238,0.16),rgba(4,10,20,0.9)_72%)] text-cyan-100/85 transition-all duration-300 group-hover:scale-110 group-hover:border-cyan-200/80 group-hover:shadow-[0_0_24px_rgba(34,211,238,0.45)]"
                style={{ animation: 'radar-star-pulse 4s ease-in-out infinite' }}
              >
                <span className="font-mono text-[11px]">{character.name.slice(0, 1)}</span>
                <span
                  aria-hidden
                  className={`absolute -right-1 -top-1 h-1.5 w-1.5 rounded-full ${TONE_DOT[character.tone] || TONE_DOT.offline}`}
                />
              </span>
              <span className="mt-1 max-w-[92px] truncate text-[10px] tracking-[0.1em] text-white/60 transition-colors group-hover:text-white">
                {character.name}
              </span>
            </motion.button>
          )
        })}

        {visible.length === 0 && (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
            <Radar size={26} strokeWidth={1.5} className="text-cyan-300/30" />
            <p className="mt-3 text-sm tracking-[0.14em] text-white/50">当前频段没有回应</p>
            <button
              type="button"
              onClick={() => setQuery('')}
              className="mt-4 rounded-sm border border-cyan-300/25 px-3 py-1.5 text-xs text-cyan-100/70 hover:border-cyan-300/50 hover:text-white"
            >
              清空搜索
            </button>
          </div>
        )}

        {/* 聚焦态：星点飞中央 + HSC 标签 */}
        <AnimatePresence>
          {focused && (
            <FocusStage
              key={`focus-${focused.id}`}
              character={focused}
              onOpenDossier={() => setDossierOpen(true)}
              onConnect={() => connect(focused)}
              onClear={clearFocus}
            />
          )}
        </AnimatePresence>
      </div>

      {/* 底部：最近连接 */}
      <footer className="relative z-30 flex items-center gap-3 overflow-x-auto px-4 py-3 sm:px-6">
        <span className="flex shrink-0 items-center gap-1.5 font-mono text-[9px] tracking-[0.16em] text-cyan-300/40">
          <Sparkles size={11} strokeWidth={1.7} />
          最近连接
        </span>
        {recent.length === 0 ? (
          <span className="font-mono text-[9px] tracking-[0.12em] text-white/25">
            暂无本地连接记录
          </span>
        ) : (
          recent.map((anchor) => (
            <button
              key={anchor.character.id}
              type="button"
              onClick={() => {
                setFocusedId(anchor.character.id)
                setDossierOpen(false)
              }}
              className="flex shrink-0 items-center gap-2 rounded-full border border-cyan-300/15 px-3 py-1 text-[10px] text-white/55 transition-colors hover:border-cyan-300/40 hover:text-white"
            >
              <span className={`h-1 w-1 rounded-full ${TONE_DOT[anchor.character.tone] || TONE_DOT.offline}`} />
              {anchor.character.name}
              <span className="font-mono text-[8px] text-white/30">{anchor.time || '--:--'}</span>
            </button>
          ))
        )}
      </footer>

      <AnimatePresence>
        {dossierOpen && focused && (
          <HoloDossier
            key={focused.id}
            character={focused}
            onClose={() => setDossierOpen(false)}
            onConnect={() => connect(focused)}
          />
        )}
      </AnimatePresence>

      {/* 隐藏的图例锚点，保持与旧版一致的视觉提示 */}
      <div className="pointer-events-none absolute bottom-2 right-3 z-20 flex items-center gap-2 font-mono text-[8px] tracking-[0.14em] text-cyan-300/20">
        <Unplug size={10} strokeWidth={1.5} />
        点击星点聚焦
      </div>
    </section>
  )
}
