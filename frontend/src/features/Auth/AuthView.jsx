import { useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowLeft, ArrowRight, Phone, UserRound } from 'lucide-react'
import { useIdentityStore } from '@/features/Profile/stores/useIdentityStore'

/**
 * AuthView —— Intro 之后的极简登录页（Mock）。
 *
 * 只做两件事：
 *   1) 手机号 / 游客一键登录，生成本地 UID 写入 useIdentityStore；
 *   2) 把下一步交给 App：已有身份档案 → Hub，否则 → 身份初始化。
 *
 * 这里不校验验证码、不请求后端：登录只是本地会话初始化，不会伪造 200。
 */

const genUid = (prefix) =>
  `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`

export default function AuthView({ onAuthed, onBack }) {
  const setSession = useIdentityStore((state) => state.setSession)
  const [phone, setPhone] = useState('')
  const [hint, setHint] = useState(null)

  const phoneValid = /^\d{11}$/.test(phone.trim())
  const submitting = false

  const handleLogin = ({ method }) => {
    if (method === 'phone' && !phoneValid) {
      setHint('请输入 11 位手机号（Mock 登录，不发送验证码）')
      return
    }
    const userId =
      method === 'phone'
        ? `u-${phone.trim().slice(-4)}-${Date.now().toString(36)}`
        : genUid('guest')
    setSession({ userId, method })
    onAuthed?.()
  }

  return (
    <div className="absolute inset-0 flex items-center justify-center overflow-y-auto bg-tech-bg px-4 py-8 text-gray-200">
      {/* 背景微光，保持与 Hub 一致的深空基调 */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'radial-gradient(90% 70% at 50% 20%, rgba(34,211,238,0.08), transparent 65%), radial-gradient(60% 50% at 80% 90%, rgba(76,29,149,0.12), transparent 70%)',
        }}
      />

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
        className="relative w-full max-w-sm rounded-sm border border-cyan-300/20 bg-white/[0.02] p-6 backdrop-blur-sm"
        style={{ boxShadow: '0 0 40px rgba(34,211,238,0.06)' }}
      >
        <button
          type="button"
          onClick={onBack}
          className="absolute -top-11 left-0 flex items-center gap-1.5 font-mono text-[9px] tracking-[0.14em] text-cyan-200/45 transition-colors hover:text-white"
        >
          <ArrowLeft size={12} strokeWidth={1.8} />
          返回入场
        </button>
        <header className="text-center">
          <p className="font-mono text-[9px] tracking-[0.32em] text-cyan-200/45">
            GENESIS · ACCESS
          </p>
          <h1 className="mt-2 text-xl font-medium tracking-[0.1em] text-white">
            意识接入
          </h1>
          <p className="mt-1 text-[11px] tracking-[0.08em] text-white/40">
            选择你的接入方式
          </p>
        </header>

        <div className="mt-7 space-y-3">
          <label className="block">
            <span className="font-mono text-[10px] tracking-[0.14em] text-cyan-200/60">
              PHONE // 手机号
            </span>
            <div className="mt-1 flex items-center gap-2 rounded-sm border border-cyan-300/20 px-3 py-2 focus-within:border-cyan-300/45">
              <Phone size={13} strokeWidth={1.6} className="text-cyan-200/50" />
              <input
                value={phone}
                onChange={(event) => {
                  setPhone(event.target.value.replace(/\D/g, '').slice(0, 11))
                  setHint(null)
                }}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') handleLogin({ method: 'phone' })
                }}
                inputMode="numeric"
                placeholder="11 位手机号"
                className="w-full bg-transparent text-sm text-white outline-none placeholder:text-white/25"
              />
            </div>
          </label>

          {hint && (
            <p className="font-mono text-[10px] leading-relaxed text-amber-200/65">
              {hint}
            </p>
          )}

          <button
            type="button"
            disabled={submitting}
            onClick={() => handleLogin({ method: 'phone' })}
            className="group flex w-full items-center justify-center gap-2 rounded-sm border border-cyan-300/35 bg-cyan-400/10 py-2.5 text-sm font-medium text-cyan-100 transition-colors hover:border-cyan-300/60 hover:bg-cyan-400/20 disabled:cursor-not-allowed disabled:opacity-40"
          >
            手机号登录
            <ArrowRight
              size={14}
              strokeWidth={1.8}
              className="transition-transform duration-300 group-hover:translate-x-0.5"
            />
          </button>

          <button
            type="button"
            disabled={submitting}
            onClick={() => handleLogin({ method: 'guest' })}
            className="flex w-full items-center justify-center gap-2 rounded-sm border border-white/10 py-2.5 text-sm text-white/60 transition-colors hover:border-white/25 hover:text-white"
          >
            <UserRound size={14} strokeWidth={1.6} />
            游客一键登录
          </button>
        </div>

        <p className="mt-6 border-t border-white/8 pt-3 font-mono text-[9px] leading-relaxed text-white/30">
          Mock 登录：不校验验证码、不上传手机号。UID 仅保存在本地浏览器，
          用于后续 /api/v2/chat 的 user_id 字段。
        </p>
      </motion.div>
    </div>
  )
}
