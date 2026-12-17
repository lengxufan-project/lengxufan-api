import { useRef } from 'react'
import { useUserStore } from '@/store/useUserStore'

/**
 * 人物档案关系网：信任度进度条 + 当前阶段（纯 UI）。
 * user 视角叠加战争迷雾（纯 CSS 径向渐变，指针事件穿透，不阻断交互）。
 */
export default function ProfileRelation({ relation, missing }) {
  const trustPct = relation.trustPct
  const hasTrust = trustPct !== null
  const role = useUserStore((state) => state.role)
  const sectionRef = useRef(null)

  const handleMouseMove = (event) => {
    const element = sectionRef.current
    if (!element) return
    const rect = element.getBoundingClientRect()
    element.style.setProperty('--fog-x', `${event.clientX - rect.left}px`)
    element.style.setProperty('--fog-y', `${event.clientY - rect.top}px`)
  }

  return (
    <section
      ref={sectionRef}
      onMouseMove={role === 'user' ? handleMouseMove : undefined}
      className="relative"
    >
      {role === 'user' && (
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 z-10 rounded-sm"
          style={{
            background:
              'radial-gradient(circle 72px at var(--fog-x, 50%) var(--fog-y, 50%), rgba(2,6,23,0.04) 0%, rgba(2,6,23,0.52) 70%, rgba(2,6,23,0.62) 100%)',
          }}
        />
      )}
      <h3 className="mb-3 font-mono text-xs tracking-widest text-gray-500">
        [ 关系网 ]
      </h3>
      <div>
        <div className="mb-1.5 flex items-center justify-between text-sm">
          <span className="text-gray-400">{relation.label}</span>
          <span className="font-mono text-xs text-accent-blue">
            {hasTrust ? `${trustPct}%` : missing}
          </span>
        </div>
        <div className="h-2 w-full overflow-hidden rounded-full bg-white/10">
          <div
            className="h-full rounded-full bg-gradient-to-r from-blue-500 to-emerald-400 transition-all duration-500"
            style={{ width: `${hasTrust ? trustPct : 0}%` }}
          />
        </div>
        <p className="mt-2 text-xs text-gray-500">
          当前阶段：{relation.stage}
        </p>
      </div>
    </section>
  )
}
