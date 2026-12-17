import { motion } from 'framer-motion'
import { Activity, Coins, Lock, Settings, User } from 'lucide-react'
import { playerData } from '@mock/playerData'

/**
 * HubHUD —— 中枢大厅的系统级悬浮层。
 *
 * 布局约定：
 * - 左上：观测者面板（UID / 阵营 / 等级 / 资金 / 在线状态 / 隐藏标签）
 * - 顶部中央：极淡的大厅标识
 * - 右上：世界状态面板（天气 / 时间 / 星域 / 异能浓度 / 链路）
 * - 底部：低透明度状态文字与模块计数
 *
 * 视觉约定（夜间值守第 2 步）：
 * - 面板不再使用深色底板，统一改为 1px 极细发光边框 + 透明填充，
 *   防止 HUD 在深空背景上变成两块“黑色补丁”；
 * - 世界状态容器固定 z-50，永远高于星球层与转场遮罩之外的内容。
 *
 * 【系统辅助】开关已彻底移出大厅，迁移到 ChatView 顶部栏；
 * 本组件不再依赖 useSystemStore。
 *
 * 数据来源：data/mock/playerData.js（与 frontend 同级的独立 data 目录），
 * 真实接口接入后可通过 user / worldStatus props 覆盖。
 */

const DEFAULT_PROFILE = {
  uid: playerData.uid ?? 'HSC-0000-0000',
  name: playerData.name,
  level: playerData.level,
  identity: playerData.identity,
  faction: playerData.faction ?? '未归属',
  credits: playerData.credits ?? 0,
  online: playerData.online !== false,
  tags: playerData.tags ?? {},
}

const DEFAULT_WORLD = {
  weather: '暴雨',
  weatherCode: 'RAINSTORM',
  time: '23:52',
  day: 1,
  period: '深夜',
  realm: '内环 · 第七区',
  link: '稳定',
  aether: 62,
  aetherLabel: '高浓度',
  ...(playerData.world ?? {}),
}

const formatCount = (value) => String(value).padStart(2, '0')
const clamp = (value) => Math.max(0, Math.min(100, value))
const formatCredits = (value) => Number(value || 0).toLocaleString('zh-CN')

/** 极细发光边框（去深色底板）：不填充背景，只留 1px 线与外发光。 */
const PANEL_FRAME = {
  border: '1px solid rgba(125,232,255,0.24)',
  background: 'transparent',
  boxShadow:
    '0 0 14px rgba(125,232,255,0.10), 0 0 34px rgba(56,189,248,0.05), inset 0 0 18px rgba(125,232,255,0.035)',
}

/** 解析隐藏标签，输出阵营倾向条的落点（0 = 秩序，100 = 混沌）。 */
function resolveFaction(tags = {}) {
  const chaos = Number(tags.chaos) || 0
  const law = Number(tags.law) || 0
  const deception = Number(tags.deception) || 0

  const weightedChaos = chaos + deception * 0.45
  const total = weightedChaos + law
  const score = total > 0 ? clamp((weightedChaos / total) * 100) : 50

  if (score >= 66) {
    return { score, label: '混沌倾向', color: '251,113,133' }
  }
  if (score <= 34) {
    return { score, label: '秩序倾向', color: '56,189,248' }
  }
  return { score, label: '中立摇摆', color: '167,139,250' }
}

/**
 * 观测者面板：玩家资料 + 隐藏标签 + 阵营倾向条。
 */
function ObserverPanel({ profile, levelText, onOpenProfile }) {
  const faction = resolveFaction(profile.tags)
  const tagEntries = [
    { key: 'chaos', label: '混沌', value: Number(profile.tags?.chaos) || 0, color: '251,113,133' },
    { key: 'law', label: '秩序', value: Number(profile.tags?.law) || 0, color: '56,189,248' },
    {
      key: 'deception',
      label: '欺骗',
      value: Number(profile.tags?.deception) || 0,
      color: '192,132,252',
    },
  ].filter((tag) => tag.value > 0)

  return (
    <motion.div
      className="pointer-events-auto absolute left-1 top-1 w-[176px] sm:left-6 sm:top-6 sm:w-[268px]"
      initial={{ opacity: 0, x: -32 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.7, delay: 0.28, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="relative px-2.5 py-2 sm:px-3" style={PANEL_FRAME}>
        {/* 面板标头 */}
        <div className="mb-2 flex items-center justify-between">
          <span
            className="flex items-center gap-1.5 font-mono text-[7px] tracking-[0.26em] text-cyan-200/60"
            style={{ textShadow: '0 0 8px rgba(0,240,255,0.5), 0 0 18px rgba(0,240,255,0.18)' }}
          >
            <Activity size={8} strokeWidth={1.8} className="text-cyan-300/60" />
            OBSERVER<span className="hidden sm:inline"> / 观测者</span>
          </span>
          <span
            className="flex items-center gap-1 font-mono text-[7px] tracking-[0.18em]"
            style={{
              color: profile.online ? 'rgba(110,231,183,0.62)' : 'rgba(148,163,184,0.55)',
              textShadow: profile.online ? '0 0 8px rgba(52,211,153,0.35)' : 'none',
            }}
          >
            <span
              className="h-1 w-1 rounded-full"
              style={{
                background: profile.online ? 'rgba(52,211,153,0.85)' : 'rgba(100,116,139,0.7)',
                boxShadow: profile.online ? '0 0 6px rgba(52,211,153,0.7)' : 'none',
              }}
            />
            {profile.online ? 'ONLINE' : 'OFFLINE'}
          </span>
        </div>

        <button
          type="button"
          onClick={onOpenProfile}
          className="group flex w-full items-center gap-2.5 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-cyan-300/50"
        >
          {/* 发光头像 */}
          <span
            className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full"
            style={{
              border: '1px solid rgba(125,232,255,0.32)',
              background:
                'radial-gradient(circle at 32% 28%, rgba(125,232,255,0.26), rgba(7,21,34,0.72) 62%, rgba(3,10,20,0.55) 100%)',
              boxShadow:
                '0 0 12px rgba(125,232,255,0.42), 0 0 28px rgba(56,189,248,0.16), inset 0 0 10px rgba(125,232,255,0.1)',
            }}
          >
            <User size={14} strokeWidth={1.7} className="relative text-cyan-100/90" />
            <span
              className="absolute -bottom-0.5 -right-0.5 h-1.5 w-1.5 rounded-full"
              style={{
                background: profile.online
                  ? 'rgba(52,211,153,0.95)'
                  : 'rgba(100,116,139,0.9)',
                boxShadow: profile.online ? '0 0 7px rgba(52,211,153,0.9)' : 'none',
              }}
            />
          </span>

          <span className="min-w-0 flex-1">
            <span className="flex items-baseline gap-2">
              <span className="truncate text-[12px] font-medium tracking-[0.14em] text-white/88">
                {profile.name}
              </span>
              <span
                className="font-mono text-[8px] tracking-[0.16em] text-cyan-200/80"
                style={{ textShadow: '0 0 8px rgba(125,232,255,0.6)' }}
              >
                {levelText}
              </span>
            </span>
            <span className="mt-0.5 block font-mono text-[7px] tracking-[0.14em] text-cyan-200/32">
              UID {profile.uid}
            </span>
          </span>
        </button>

        {/* 身份 / 阵营 / 资金 */}
        <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1">
          <span
            className="font-mono text-[7px] tracking-[0.22em] text-cyan-200/30"
            style={{ textShadow: '0 0 8px rgba(56,189,248,0.24)' }}
          >
            IDENTITY
          </span>
          <span
            className="rounded-sm border border-cyan-300/20 px-1.5 py-[1px] text-[9px] tracking-[0.12em] text-cyan-100/75"
            style={{ textShadow: '0 0 8px rgba(125,232,255,0.35)' }}
          >
            {profile.identity || '未判定'}
          </span>
          <span
            className="rounded-sm border border-violet-300/20 px-1.5 py-[1px] text-[9px] tracking-[0.12em] text-violet-100/70"
            style={{ textShadow: '0 0 8px rgba(167,139,250,0.35)' }}
          >
            {profile.faction}
          </span>
        </div>

        <div className="mt-1.5 flex items-center justify-between">
          <span className="flex items-center gap-1 font-mono text-[7px] tracking-[0.2em] text-cyan-200/30">
            <Coins size={8} strokeWidth={1.6} className="text-amber-300/45" />
            CREDITS<span className="hidden sm:inline"> / 资金</span>
          </span>
          <span
            className="font-mono text-[9px] tracking-[0.12em] text-amber-200/70"
            style={{ textShadow: '0 0 8px rgba(251,191,36,0.35)' }}
          >
            {formatCredits(profile.credits)}
          </span>
        </div>

        {/* 阵营倾向条 */}
        <div className="mt-2 border-t border-cyan-300/10 pt-2">
          <div className="flex items-center justify-between">
            <span
              className="font-mono text-[7px] tracking-[0.2em] text-cyan-200/35"
              style={{ textShadow: '0 0 8px rgba(56,189,248,0.24)' }}
            >
              FACTION LEAN<span className="hidden sm:inline"> / 阵营倾向</span>
            </span>
            <span
              className="font-mono text-[8px] tracking-[0.16em]"
              style={{
                color: `rgba(${faction.color},0.85)`,
                textShadow: `0 0 8px rgba(${faction.color},0.45)`,
              }}
            >
              {faction.label}
            </span>
          </div>

          <div className="relative mt-1.5 h-[3px] w-full rounded-full">
            <span
              aria-hidden
              className="absolute inset-0 rounded-full"
              style={{
                background:
                  'linear-gradient(90deg, rgba(56,189,248,0.55) 0%, rgba(56,189,248,0.16) 28%, rgba(167,139,250,0.35) 50%, rgba(251,113,133,0.2) 72%, rgba(251,113,133,0.6) 100%)',
                boxShadow: 'inset 0 0 5px rgba(0,0,0,0.5)',
              }}
            />
            {[0, 25, 50, 75, 100].map((tick) => (
              <span
                key={tick}
                aria-hidden
                className="absolute top-[-2px] h-[7px] w-px bg-white/12"
                style={{ left: `${tick}%` }}
              />
            ))}
            <span
              aria-hidden
              className="absolute top-1/2 h-[11px] w-[2px] -translate-x-1/2 -translate-y-1/2 rounded-full"
              style={{
                left: `${faction.score}%`,
                background: `rgba(${faction.color},0.95)`,
                boxShadow: `0 0 7px rgba(${faction.color},0.9), 0 0 16px rgba(${faction.color},0.45)`,
              }}
            />
          </div>
          <div className="mt-1 flex items-center justify-between font-mono text-[7px] tracking-[0.14em]">
            <span className="text-sky-300/40">秩序</span>
            <span className="text-white/20">|</span>
            <span className="text-rose-300/40">混沌</span>
          </div>

          {/* 隐藏标签 */}
          <div className="mt-1.5 flex flex-wrap items-center gap-1">
            <span
              className="font-mono text-[6px] tracking-[0.18em] text-white/20"
              style={{ textShadow: '0 0 8px rgba(56,189,248,0.2)' }}
            >
              [HIDDEN]
            </span>
            {tagEntries.length > 0 ? (
              tagEntries.map((tag) => (
                <span
                  key={tag.key}
                  className="rounded-sm border px-1.5 py-[1px] font-mono text-[7px] tracking-[0.1em]"
                  style={{
                    borderColor: `rgba(${tag.color},0.22)`,
                    color: `rgba(${tag.color},0.82)`,
                    textShadow: `0 0 7px rgba(${tag.color},0.36)`,
                  }}
                >
                  {tag.label} +{tag.value}
                </span>
              ))
            ) : (
              <span className="font-mono text-[7px] tracking-[0.12em] text-white/25">
                未观测到倾向
              </span>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  )
}

/**
 * 世界状态面板：天气 / 时间 / 星域 / 异能浓度 / 链路。
 * 全部为极细发光边框，无深色底板。
 */
function WorldStatusPanel({ world, onOpenSettings }) {
  const aether = clamp(Number(world.aether) || 0)
  const segments = 12
  const filled = Math.round((aether / 100) * segments)

  return (
    <motion.div
      className="pointer-events-auto absolute right-1 top-1 z-50 w-[136px] sm:right-6 sm:top-6 sm:w-[214px]"
      initial={{ opacity: 0, x: 32 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.7, delay: 0.34, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="relative px-2.5 py-2 sm:px-3" style={PANEL_FRAME}>
        <div className="mb-2 flex items-center justify-between">
          <span
            className="flex items-center gap-1.5 font-mono text-[7px] tracking-[0.24em] text-cyan-200/60"
            style={{ textShadow: '0 0 8px rgba(0,240,255,0.5), 0 0 18px rgba(0,240,255,0.18)' }}
          >
            <span className="h-1 w-1 rounded-full bg-cyan-300/70 shadow-[0_0_6px_rgba(125,232,255,0.65)]" />
            WORLD STATUS
          </span>
          <motion.button
            type="button"
            onClick={onOpenSettings}
            aria-label="系统设置"
            title="系统设置"
            whileHover={{ scale: 1.08 }}
            whileTap={{ scale: 0.92 }}
            className="group flex h-5 w-5 items-center justify-center rounded-full text-cyan-100/30 opacity-60 transition-all duration-300 hover:text-cyan-100/90 hover:opacity-100 focus-visible:text-cyan-100 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-cyan-300/50"
          >
            <Settings
              size={11}
              strokeWidth={1.5}
              className="transition-transform duration-500 group-hover:rotate-90"
            />
          </motion.button>
        </div>

        <div className="space-y-1.5">
          <WorldRow
            label="WEATHER / 天气"
            value={world.weather}
            code={world.weatherCode}
            tone="96,165,250"
          />
          <WorldRow
            label="TIME / 时间"
            value={world.time}
            code={`DAY ${String(world.day ?? 1).padStart(2, '0')} · ${world.period ?? ''}`}
            tone="125,232,255"
          />
          <WorldRow
            label="REALM / 星域"
            value={world.realm}
            code={world.link ? `LINK ${world.link}` : ''}
            tone="167,139,250"
          />

          {/* 异能浓度：数值 + 细刻度 */}
          <div
            className="rounded-sm border px-2 py-1.5"
            style={{ borderColor: 'rgba(125,232,255,0.14)' }}
          >
            <div className="flex items-center justify-between">
              <span
                className="font-mono text-[7px] tracking-[0.18em] text-cyan-200/35"
                style={{ textShadow: '0 0 8px rgba(56,189,248,0.24)' }}
              >
                AETHER / 异能浓度
              </span>
              <span
                className="font-mono text-[10px] leading-none tracking-[0.12em]"
                style={{
                  color: 'rgba(214,252,255,0.9)',
                  textShadow: '0 0 9px rgba(125,232,255,0.65)',
                }}
              >
                {String(aether).padStart(2, '0')}%
              </span>
            </div>
            <div className="mt-1.5 flex items-center gap-[3px]">
              {Array.from({ length: segments }).map((_, index) => {
                const active = index < filled
                return (
                  <span
                    key={index}
                    className="h-[3px] flex-1"
                    style={{
                      background: active
                        ? 'linear-gradient(90deg, rgba(34,211,238,0.45), rgba(214,252,255,0.95))'
                        : 'rgba(255,255,255,0.06)',
                      boxShadow: active ? '0 0 5px rgba(125,232,255,0.55)' : 'none',
                    }}
                  />
                )
              })}
            </div>
            <div className="mt-1 flex justify-between font-mono text-[7px] tracking-[0.12em] text-cyan-200/25">
              <span>{world.aetherLabel || '稳定'}</span>
              <span>STABLE</span>
            </div>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

function WorldRow({ label, value, code, tone }) {
  return (
    <div
      className="flex items-center justify-between rounded-sm border px-2 py-1.5"
      style={{ borderColor: 'rgba(125,232,255,0.14)' }}
    >
      <span
        className="font-mono text-[7px] tracking-[0.18em] text-cyan-200/35"
        style={{ textShadow: '0 0 8px rgba(56,189,248,0.24)' }}
      >
        {label}
      </span>
      <span className="flex items-baseline gap-1.5 text-right">
        <span
          className="text-[10px] leading-none tracking-[0.1em] text-white/82"
          style={{ textShadow: `0 0 8px rgba(${tone},0.35)` }}
        >
          {value}
        </span>
        <span
          className="hidden font-mono text-[6px] tracking-[0.12em] sm:inline"
          style={{ color: `rgba(${tone},0.42)` }}
        >
          {code}
        </span>
      </span>
    </div>
  )
}

export default function HubHUD({
  nodes = [],
  user,
  worldStatus,
  warping = false,
  onOpenProfile,
  onOpenSettings,
}) {
  const profile = { ...DEFAULT_PROFILE, ...user }
  const world = { ...DEFAULT_WORLD, ...worldStatus }
  const levelText =
    typeof profile.level === 'number'
      ? `LV.${String(profile.level).padStart(2, '0')}`
      : profile.level || 'LV.01'

  const totalCount = nodes.length
  const activeCount = nodes.filter((node) => node.status === 'active').length
  const lockedCount = totalCount - activeCount

  return (
    <div
      className="pointer-events-none absolute inset-0 z-50 select-none"
      style={{
        opacity: warping ? 0 : 1,
        transition: 'opacity 420ms ease',
      }}
    >
      <style>{`
        @keyframes hub-hud-pulse {
          0%, 100% { opacity: .3; transform: scale(.7); }
          50% { opacity: 1; transform: scale(1.2); }
        }
      `}</style>

      <ObserverPanel
        profile={profile}
        levelText={levelText}
        onOpenProfile={onOpenProfile}
      />

      {/* ---- 顶部中央：极淡的大厅标识 ---- */}
      <motion.div
        className="pointer-events-none absolute left-1/2 top-5 hidden -translate-x-1/2 text-center lg:block"
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.4, ease: [0.22, 1, 0.36, 1] }}
      >
        <p className="font-mono text-[7px] tracking-[0.4em] text-cyan-200/25">
          GENESIS · CENTRAL HUB
        </p>
      </motion.div>

      <WorldStatusPanel world={world} onOpenSettings={onOpenSettings} />

      {/* ---- 底部：低透明度状态文字与模块计数 ---- */}
      <motion.footer
        className="pointer-events-none absolute inset-x-5 bottom-4 hidden sm:inset-x-7 sm:bottom-5 sm:block"
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.55, ease: [0.22, 1, 0.36, 1] }}
      >
        <span
          aria-hidden
          className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-cyan-300/15 to-transparent"
        />

        <div className="flex items-center justify-between gap-3 pt-2.5 font-mono text-[7px] tracking-[0.18em] sm:text-[8px]">
          <div className="flex min-w-0 items-center gap-2 text-cyan-200/25">
            <span className="relative flex h-1.5 w-1.5 shrink-0">
              <span
                className="absolute inset-0 rounded-full bg-emerald-400/50"
                style={{ animation: 'hub-hud-pulse 2.4s ease-in-out infinite' }}
              />
              <span className="relative h-1.5 w-1.5 rounded-full bg-emerald-400/70 shadow-[0_0_6px_rgba(52,211,153,0.55)]" />
            </span>
            <span
              className="whitespace-nowrap"
              style={{ textShadow: '0 0 8px rgba(56,189,248,0.22)' }}
            >
              SYSTEM ONLINE
            </span>
            <span className="hidden text-white/10 sm:inline">/</span>
            <span className="hidden whitespace-nowrap text-white/25 sm:inline">
              MODULE GRID · DEPTH FIELD
            </span>
          </div>

          <div className="flex shrink-0 items-center gap-3 text-white/20">
            <span className="hidden items-center gap-1.5 md:flex">
              {nodes.map((node) => {
                const isActive = node.status === 'active'
                return (
                  <span
                    key={node.id}
                    title={`${node.name} · ${isActive ? 'ACTIVE' : 'LOCKED'}`}
                    className="h-1 w-1 rounded-full"
                    style={{
                      background: isActive ? '#7ce8ff' : '#fbbf24',
                      boxShadow: isActive
                        ? '0 0 5px rgba(125,232,255,0.6)'
                        : '0 0 5px rgba(251,191,36,0.35)',
                      opacity: isActive ? 0.75 : 0.35,
                    }}
                  />
                )
              })}
            </span>

            <span className="whitespace-nowrap">
              <span className="text-cyan-200/40">{formatCount(activeCount)}</span>
              <span className="mx-1 text-white/10">/</span>
              {formatCount(totalCount)}
              <span className="ml-1.5 hidden text-white/20 sm:inline">ACTIVE</span>
            </span>

            <span className="hidden items-center gap-1.5 md:flex">
              <Lock size={8} strokeWidth={1.8} className="text-amber-300/25" />
              <span>{formatCount(lockedCount)}</span>
              <span className="hidden text-white/20 lg:inline">LOCKED</span>
            </span>

            <span className="hidden whitespace-nowrap text-cyan-200/20 lg:inline">
              点击地球 · 世界沙盘
            </span>
          </div>
        </div>
      </motion.footer>
    </div>
  )
}
