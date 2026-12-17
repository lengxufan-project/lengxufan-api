import { useUserStore } from '@/store/useUserStore'

/**
 * 双模式视角切换（Player / Admin）。
 *
 * 注意：这是界面分级，不是安全边界。任何用户都能直接调用后端接口，
 * 因此文案避免“受保护 / 加密 / 破解”，只说“视角切换”。
 */
export default function RoleToggle({ className = '' }) {
  const role = useUserStore((state) => state.role)
  const setRole = useUserStore((state) => state.setRole)

  const options = [
    { id: 'player', label: 'PLAYER' },
    { id: 'admin', label: 'ADMIN' },
  ]

  return (
    <div className={`flex items-center gap-1.5 ${className}`}>
      <div
        role="group"
        aria-label="视角切换"
        title="视角切换（仅界面分级，不是安全边界）"
        className="flex overflow-hidden rounded-sm border border-white/12"
      >
        {options.map((option) => (
          <button
            key={option.id}
            type="button"
            onClick={() => setRole(option.id)}
            className={`px-2 py-[2px] font-mono text-[8px] tracking-[0.12em] transition-colors ${
              role === option.id
                ? 'bg-cyan-400/15 text-cyan-100'
                : 'bg-transparent text-white/35 hover:text-white/65'
            }`}
          >
            {option.label}
          </button>
        ))}
      </div>
      {role === 'admin' && (
        <span className="rounded-sm border border-violet-300/25 bg-violet-400/10 px-1.5 py-[1px] font-mono text-[8px] tracking-[0.08em] text-violet-200/80">
          管理员视角
        </span>
      )}
    </div>
  )
}
