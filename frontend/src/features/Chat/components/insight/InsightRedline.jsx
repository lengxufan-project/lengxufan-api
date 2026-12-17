import { Lock, Shield, ShieldAlert, ShieldCheck, TriangleAlert } from 'lucide-react'
import { toneOf } from './insightTones'

const STATE_ICONS = {
  blocked: ShieldAlert,
  clear: ShieldCheck,
  drift: TriangleAlert,
}

const STATE_META = {
  blocked: 'BLOCKED · 已拦截',
  clear: 'CLEAR · 未拦截',
  drift: 'DRIFT · 无法确认',
}

/**
 * 秘密红线三态：
 * blocked（真实拦截，显示命中次数）/ clear（字段齐全且未拦截）/ drift（字段缺失，禁止显示安全）。
 * 只展示后端计数与字段状态，不渲染任何秘密原文。
 */
export default function InsightRedline({ redline }) {
  const palette = toneOf(redline.tone)
  const Icon = STATE_ICONS[redline.state] || Shield

  return (
    <section aria-label="秘密红线提示">
      <header className="flex items-center justify-between gap-2 border-b border-cyan-300/10 pb-1">
        <h3 className="flex items-center gap-1 font-mono text-[7px] tracking-[0.2em] text-cyan-200/45">
          <Shield size={9} strokeWidth={1.7} />
          SECRETS / 红线
        </h3>
        <span className="flex items-center gap-1 font-mono text-[6px] tracking-[0.1em] text-white/25">
          <Lock size={7} strokeWidth={1.8} />
          PRIVATE NOTES {redline.privateNoteCount}
        </span>
      </header>

      <div
        className="mt-1.5 rounded-sm border px-2 py-1.5"
        style={{ borderColor: palette.border, background: palette.bg }}
      >
        <div className="flex items-start gap-1.5">
          <Icon
            size={11}
            strokeWidth={1.8}
            className="mt-[1px] shrink-0"
            style={{ color: palette.text }}
          />
          <div className="min-w-0">
            <p className="text-[10px] leading-snug" style={{ color: palette.text }}>
              {redline.headline}
            </p>
            <p className="mt-0.5 font-mono text-[6px] tracking-[0.14em]" style={{ color: palette.dim }}>
              {STATE_META[redline.state] || 'UNKNOWN'}
            </p>
          </div>
        </div>

        {redline.state === 'blocked' && (
          <p className="mt-1.5 border-t border-white/[0.06] pt-1 font-mono text-[7px] text-red-100/75">
            命中 <span className="text-red-200">{redline.guardHits}</span> 处 ·
            AI 回复中的秘密已替换为占位文本
          </p>
        )}

        {redline.state === 'drift' && (
          <p className="mt-1.5 border-t border-white/[0.06] pt-1 font-mono text-[6px] leading-relaxed text-amber-100/60">
            缺失字段：{redline.driftFields.join(' / ') || '—'} ·
            guardTriggered = {String(redline.guardTriggered)}
          </p>
        )}

        {redline.state !== 'drift' && (
          <p className="mt-1 break-words font-mono text-[6px] leading-relaxed tracking-[0.03em] text-white/30">
            {redline.note}
          </p>
        )}
      </div>

      <ul className="mt-1.5 grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[6px] tracking-[0.04em] text-white/35">
        <li>user.has_secrets = {String(redline.userHasSecrets)}</li>
        <li>char.has_secrets = {String(redline.characterHasSecrets)}</li>
        <li>private_note_count = {redline.privateNoteCount}</li>
        <li>guard_triggered = {String(redline.guardTriggered)}</li>
      </ul>
    </section>
  )
}
