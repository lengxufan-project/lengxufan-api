import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, X } from 'lucide-react'

/**
 * 全息输入 / 确认弹层，替代 window.prompt / window.confirm。
 *
 * - mode='prompt' 时确认回调携带输入值；
 * - mode='confirm' 时只回调确认；
 * - 父级每次打开时换 key，保证输入框从 defaultValue 重新挂载。
 */
export default function HoloDialog({
  open,
  mode = 'prompt',
  title,
  description,
  defaultValue = '',
  confirmLabel = '确认',
  destructive = false,
  onConfirm,
  onClose,
}) {
  const [value, setValue] = useState(defaultValue)

  const confirm = () => {
    if (mode === 'prompt' && !value.trim()) return
    onConfirm?.(mode === 'prompt' ? value.trim() : undefined)
    onClose?.()
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-[90] flex items-center justify-center bg-black/65 px-4"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          onClick={onClose}
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label={title}
            className="w-full max-w-sm rounded-sm border bg-[#04101c] p-4"
            initial={{ opacity: 0, y: 10, scale: 0.985 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            onClick={(event) => event.stopPropagation()}
            style={{
              borderColor: destructive ? 'rgba(251,113,133,0.35)' : 'rgba(125,232,255,0.24)',
              boxShadow: '0 0 30px rgba(56,189,248,0.12), inset 0 0 24px rgba(125,232,255,0.04)',
            }}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="flex items-center gap-1.5 font-mono text-[8px] tracking-[0.18em] text-cyan-200/45">
                  {destructive && <AlertTriangle size={10} strokeWidth={1.8} />}
                  SYSTEM DIALOG // 全息确认
                </p>
                <h3 className="mt-1 text-sm text-white/90">{title}</h3>
                {description && (
                  <p className="mt-1 text-[10px] leading-relaxed text-white/40">{description}</p>
                )}
              </div>
              <button type="button" onClick={onClose} aria-label="关闭" className="text-white/35 hover:text-white/70">
                <X size={14} strokeWidth={1.8} />
              </button>
            </div>

            {mode === 'prompt' && (
              <input
                autoFocus
                value={value}
                onChange={(event) => setValue(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') confirm()
                }}
                className="mt-3 w-full rounded-sm border border-white/12 bg-transparent px-2.5 py-1.5 text-[12px] text-white/85 focus:border-cyan-300/40 focus:outline-none"
                placeholder="输入名称"
              />
            )}

            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-sm border border-white/12 px-3 py-1.5 text-[11px] text-white/55 hover:border-white/30"
              >
                取消
              </button>
              <button
                type="button"
                onClick={confirm}
                disabled={mode === 'prompt' && !value.trim()}
                className={`rounded-sm border px-3 py-1.5 text-[11px] disabled:opacity-35 ${
                  destructive
                    ? 'border-rose-400/45 bg-rose-500/15 text-rose-50 hover:bg-rose-500/25'
                    : 'border-cyan-300/35 bg-cyan-400/10 text-cyan-100 hover:bg-cyan-400/15'
                }`}
              >
                {confirmLabel}
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
