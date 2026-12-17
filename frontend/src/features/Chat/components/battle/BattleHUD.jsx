import { Activity, Eye, Lock, Unplug } from 'lucide-react'

/**
 * BattleHUD —— 博弈界面的极简全息侦测面板。
 *
 * 本次改版：
 * - 废弃三条细进度线，改为情绪 / 杀意 / 警觉三个环形仪表 + 中文大字数值；
 * - 数值只取真实来源（target prop 的 emotionValue / hostility / vigilance）；
 *   字段缺失时显示占位「—」，绝不用 0 或 Mock 数值冒充真实读数；
 * - 顶部固定 TARGET ANALYSIS: 冷旭帆（名称可被 target 覆盖）；
 * - 底部固定 [ 未锁定目标深层认知 ] 与红色发光【紧急脱离】按钮。
 */

const clampPercent = (value) => {
  const next = Number(value)
  if (!Number.isFinite(next)) return null
  return Math.max(0, Math.min(100, Math.round(next)))
}

const TONES = {
  emotion: { color: '251,191,36', text: 'rgba(253,230,138,0.92)' },
  hostile: { color: '248,113,113', text: 'rgba(254,202,202,0.92)' },
  alert: { color: '125,232,255', text: 'rgba(214,252,255,0.92)' },
}

/** 环形仪表：有值画弧，无值只画轨道并显示「—」。 */
function Gauge({ label, code, value, tone }) {
  const colors = TONES[tone] ?? TONES.alert
  const safe = clampPercent(value)
  const hasValue = safe !== null
  const radius = 24
  const circumference = 2 * Math.PI * radius
  const offset = circumference - ((safe ?? 0) / 100) * circumference

  return (
    <div
      className="flex min-w-0 flex-col items-center gap-1 rounded-sm border px-1 py-2"
      style={{
        borderColor: `rgba(${colors.color},0.14)`,
        background: `rgba(${colors.color},0.02)`,
      }}
    >
      <div className="relative h-[58px] w-[58px]">
        <svg viewBox="0 0 64 64" className="h-full w-full" aria-hidden focusable="false">
          <circle
            cx="32"
            cy="32"
            r={radius}
            fill="none"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth="4"
          />
          {hasValue && (
            <circle
              cx="32"
              cy="32"
              r={radius}
              fill="none"
              stroke={`rgba(${colors.color},0.9)`}
              strokeWidth="4"
              strokeDasharray={circumference}
              strokeDashoffset={offset}
              transform="rotate(-90 32 32)"
              style={{ filter: `drop-shadow(0 0 5px rgba(${colors.color},0.7))` }}
            />
          )}
        </svg>
        <span
          className="absolute inset-0 flex items-center justify-center font-mono text-[22px] leading-none tabular-nums"
          style={{
            color: hasValue ? colors.text : 'rgba(148,163,184,0.45)',
            textShadow: hasValue
              ? `0 0 10px rgba(${colors.color},0.5)`
              : 'none',
          }}
        >
          {hasValue ? safe : '—'}
        </span>
      </div>
      <span className="whitespace-nowrap font-mono text-[8px] tracking-[0.12em] text-white/55">
        {label}
        <span className="ml-0.5 text-white/25">({code})</span>
      </span>
    </div>
  )
}

export default function BattleHUD({
  auxiliaryEnabled = false,
  target,
  className = '',
  onEmergencyDisconnect,
}) {
  const data = target || {}
  const name = data.name || '冷旭帆'
  const codename = data.codename || 'UNKNOWN'
  const emotionValue = data.emotionValue
  const hostility = data.hostility
  const vigilance = data.vigilance
  const hasAnyMetric =
    clampPercent(emotionValue) !== null ||
    clampPercent(hostility) !== null ||
    clampPercent(vigilance) !== null

  // 杀意值超过 50：面板边框进入红色呼吸闪烁（仅辅助侦测开启且数值可见时触发）
  const threatActive =
    auxiliaryEnabled && (clampPercent(hostility) ?? 0) > 50

  return (
    <aside
      aria-label="系统侦测面板"
      aria-live="polite"
      className={`relative flex shrink-0 flex-col overflow-hidden border-cyan-300/10 bg-cyan-400/[0.015] backdrop-blur-md lg:w-[318px] lg:border-l max-lg:max-h-[48vh] max-lg:overflow-y-auto ${className}`}
      style={
        threatActive
          ? { animation: 'battle-hud-threat 2.2s ease-in-out infinite' }
          : undefined
      }
    >
      <style>{`
        @keyframes battle-hud-scan {
          0% { transform: translateY(-30%); opacity: 0; }
          16% { opacity: .55; }
          84% { opacity: .55; }
          100% { transform: translateY(720%); opacity: 0; }
        }
        @keyframes battle-hud-live {
          0%, 100% { opacity: .35; transform: scale(.8); }
          50% { opacity: 1; transform: scale(1.2); }
        }
        @keyframes battle-hud-danger {
          0%, 100% { box-shadow: 0 0 16px rgba(239,68,68,.18), inset 0 0 12px rgba(239,68,68,.05); }
          50% { box-shadow: 0 0 30px rgba(239,68,68,.35), inset 0 0 18px rgba(239,68,68,.1); }
        }
        @keyframes battle-hud-threat {
          0%, 100% {
            border-color: rgba(248,113,113,0.2);
            box-shadow: 0 0 14px rgba(239,68,68,.13), inset 0 0 10px rgba(239,68,68,.04);
          }
          50% {
            border-color: rgba(248,113,113,0.62);
            box-shadow: 0 0 34px rgba(239,68,68,.36), inset 0 0 20px rgba(239,68,68,.11);
          }
        }
      `}</style>

      {/* 极淡的垂直扫描线，保持“在线侦测”的临场感 */}
      <span
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 z-0 h-20"
        style={{
          background:
            'linear-gradient(180deg, transparent, rgba(125,232,255,0.055) 55%, transparent)',
          animation: 'battle-hud-scan 6s linear infinite',
        }}
      />

      {/* 全面板 CRT 扫描线背景：细密水平纹理，叠加在面板底层 */}
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 z-0 opacity-[0.05]"
        style={{
          background:
            'repeating-linear-gradient(0deg, rgba(125,232,255,0.55) 0px, rgba(125,232,255,0.55) 1px, transparent 1px, transparent 3px)',
        }}
      />
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 z-0 opacity-[0.12]"
        style={{
          background:
            'linear-gradient(180deg, transparent 0%, rgba(3,15,28,0.5) 50%, transparent 100%)',
          backgroundSize: '100% 42px',
        }}
      />

      <div className="relative z-10 flex min-h-0 flex-1 flex-col gap-3 p-3.5 lg:p-4">
        {/* ---- 顶部：目标锁定 ---- */}
        <header className="shrink-0 border-b border-cyan-300/10 pb-2.5">
          <div className="flex items-center justify-between">
            <span
              className="flex items-center gap-1.5 font-mono text-[7px] tracking-[0.24em] text-cyan-200/35"
              style={{ textShadow: '0 0 8px rgba(56,189,248,0.28)' }}
            >
              <Eye size={9} strokeWidth={1.7} className="text-cyan-300/55" />
              SYSTEM // DETECTION
            </span>
            <span className="flex items-center gap-1.5">
              <span
                aria-hidden
                className="h-1.5 w-1.5 rounded-full"
                style={{
                  background: auxiliaryEnabled
                    ? 'rgba(52,211,153,0.9)'
                    : 'rgba(148,163,184,0.45)',
                  animation: auxiliaryEnabled
                    ? 'battle-hud-live 1.8s ease-in-out infinite'
                    : 'none',
                  boxShadow: auxiliaryEnabled
                    ? '0 0 7px rgba(52,211,153,0.8)'
                    : 'none',
                }}
              />
              <span
                className="font-mono text-[7px] tracking-[0.16em]"
                style={{
                  color: auxiliaryEnabled
                    ? 'rgba(110,231,183,0.7)'
                    : 'rgba(148,163,184,0.35)',
                }}
              >
                {auxiliaryEnabled ? 'LIVE' : 'OFFLINE'}
              </span>
            </span>
          </div>

          <p
            className="mt-1.5 font-mono text-[9px] tracking-[0.14em] text-cyan-200/55"
            style={{ textShadow: '0 0 12px rgba(125,232,255,0.2)' }}
          >
            TARGET ANALYSIS:{' '}
            <span className="text-[14px] font-medium tracking-[0.16em] text-white/92">
              {name}
            </span>
          </p>

          <div
            className="mt-1 flex items-center justify-between font-mono text-[6px] tracking-[0.18em] text-white/20"
            style={{ textShadow: '0 0 8px rgba(56,189,248,0.2)' }}
          >
            <span>ID // {codename}</span>
            <span className="text-cyan-300/30">SIGNAL LOCKED</span>
          </div>
        </header>

        {/* ---- 中部：三仪表 / 辅助关闭 ---- */}
        {auxiliaryEnabled ? (
          <div className="flex-1 space-y-2.5">
            <div className="grid grid-cols-3 gap-1.5">
              <Gauge
                label="情绪"
                code="EMOTION"
                value={emotionValue}
                tone="emotion"
              />
              <Gauge
                label="杀意"
                code="HOSTILITY"
                value={hostility}
                tone="hostile"
              />
              <Gauge
                label="警觉"
                code="VIGILANCE"
                value={vigilance}
                tone="alert"
              />
            </div>

            <p className="font-mono text-[7px] leading-relaxed text-white/25">
              {hasAnyMetric
                ? '数值来自后端 target 字段，可直接追溯。'
                : '后端未提供情绪 / 杀意 / 警觉数值，显示占位「—」，不以 0 或 Mock 冒充。'}
            </p>

            <div
              className="flex items-center justify-between border-t border-cyan-300/10 pt-2 font-mono text-[6px] tracking-[0.16em] text-white/18"
              style={{ textShadow: '0 0 8px rgba(56,189,248,0.18)' }}
            >
              <span>RESOLUTION // 0.02s</span>
              <span className="flex items-center gap-1">
                <Activity size={8} strokeWidth={1.7} className="text-cyan-200/25" />
                BIOMETRIC SYNC
              </span>
            </div>
          </div>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center gap-2.5 py-5 text-center">
            <span className="flex h-9 w-9 items-center justify-center rounded-full border border-cyan-300/12 text-cyan-200/25">
              <Lock size={14} strokeWidth={1.6} />
            </span>
            <p className="font-mono text-[8px] leading-relaxed tracking-[0.16em] text-cyan-100/35">
              [SYSTEM ASSIST OFFLINE]
              <br />
              <span className="text-cyan-100/22">辅助模式已关闭 · 保持直觉</span>
            </p>
            <p className="max-w-[210px] font-mono text-[6px] leading-relaxed tracking-[0.12em] text-white/14">
              在顶栏开启 [SYSTEM ASSIST] 后，将恢复情绪、杀意与警觉度侦测。
            </p>
          </div>
        )}

        {/* ---- 底部：深层认知锁定状态 + 紧急脱离 ---- */}
        <footer className="mt-auto shrink-0 space-y-2 pt-2">
          <p
            className="text-center font-mono text-[8px] tracking-[0.18em] text-cyan-200/25"
            style={{ textShadow: '0 0 8px rgba(56,189,248,0.2)' }}
          >
            [ 未锁定目标深层认知 ]
          </p>

          <button
            type="button"
            onClick={onEmergencyDisconnect}
            className="group relative flex w-full items-center justify-center gap-2 rounded-sm border border-red-400/40 bg-red-500/[0.045] px-3 py-2.5 font-mono text-[8px] tracking-[0.14em] text-red-200/80 transition-all duration-300 hover:border-red-300/70 hover:bg-red-500/12 hover:text-red-100 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-red-400/60 sm:text-[9px]"
            style={{ animation: 'battle-hud-danger 2.8s ease-in-out infinite' }}
          >
            <span
              aria-hidden
              className="h-1.5 w-1.5 rounded-full bg-red-400/90"
              style={{ boxShadow: '0 0 7px rgba(248,113,113,0.9)' }}
            />
            <Unplug
              size={12}
              strokeWidth={1.8}
              className="text-red-300/80 transition-transform duration-300 group-hover:-translate-x-0.5"
            />
            <span className="whitespace-nowrap">[ 紧急脱离 ]</span>
          </button>

          <p className="text-center font-mono text-[6px] tracking-[0.18em] text-white/16">
            SOURCE // /api/v2/state · target prop
          </p>
        </footer>
      </div>
    </aside>
  )
}
