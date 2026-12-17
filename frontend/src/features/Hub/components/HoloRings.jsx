/**
 * HoloRings —— 地球背后的巨型全息星环层（中层视差）。
 *
 * 3 个极巨大的倾斜星环：青色系、低不透明度、慢速自转 / 呼吸。
 * 纯 CSS（conic-gradient + radial-gradient + border），不抢占前景对比度；
 * 通过 prop `reduced` 在窄屏 / prefers-reduced-motion 时只保留 1–2 个且停止自转。
 */
export default function HoloRings({ reduced = false, warpActive = false }) {
  const opacity = warpActive ? 0.32 : 1

  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-0 overflow-hidden"
      style={{ opacity, transition: 'opacity 600ms ease' }}
    >
      <style>{`
        @keyframes hub-ring-rotate {
          to { transform: rotate(360deg); }
        }
        @keyframes hub-ring-breathe {
          0%, 100% { opacity: .34; }
          50% { opacity: .58; }
        }
      `}</style>

      {/* 环 1：conic-gradient 分段光弧，缓慢自转 */}
      <div
        className="absolute left-1/2 top-1/2"
        style={{
          width: '168vmax',
          height: '168vmax',
          marginLeft: '-84vmax',
          marginTop: '-84vmax',
          transform: 'rotateX(64deg) rotateZ(-18deg) scaleY(0.42)',
        }}
      >
        <div
          className="absolute inset-0 rounded-full"
          style={{
            background:
              'conic-gradient(from 20deg, transparent 0deg, rgba(125,232,255,0.22) 26deg, transparent 58deg, transparent 140deg, rgba(96,165,250,0.18) 168deg, transparent 210deg, transparent 300deg, rgba(125,232,255,0.14) 330deg, transparent 356deg)',
            WebkitMaskImage:
              'radial-gradient(circle, transparent 61%, #000 63%, #000 68%, transparent 70%)',
            maskImage:
              'radial-gradient(circle, transparent 61%, #000 63%, #000 68%, transparent 70%)',
            animation: reduced ? 'none' : 'hub-ring-rotate 180s linear infinite',
            filter: 'blur(1.5px)',
          }}
        />
      </div>

      {/* 环 2：细线条椭圆，反向极慢自转 */}
      <div
        className="absolute left-1/2 top-1/2"
        style={{
          width: '132vmax',
          height: '132vmax',
          marginLeft: '-66vmax',
          marginTop: '-66vmax',
          transform: 'rotateX(62deg) rotateZ(12deg) scaleY(0.34)',
          opacity: 0.6,
        }}
      >
        <span
          className="absolute inset-0 rounded-full"
          style={{
            border: '1px solid rgba(125,232,255,0.16)',
            boxShadow:
              '0 0 40px rgba(56,189,248,0.09), inset 0 0 80px rgba(56,189,248,0.05)',
            animation: reduced ? 'none' : 'hub-ring-rotate 240s linear infinite reverse',
          }}
        />
        <span
          className="absolute inset-[6%] rounded-full"
          style={{
            border: '1px solid rgba(255,255,255,0.05)',
            animation: 'hub-ring-breathe 16s ease-in-out infinite',
          }}
        />
      </div>

      {/* 环 3：窄屏 / reduced 时隐藏，保持 1–2 个环的约束 */}
      {!reduced && (
        <div
          className="absolute left-1/2 top-1/2"
          style={{
            width: '96vmax',
            height: '96vmax',
            marginLeft: '-48vmax',
            marginTop: '-48vmax',
            transform: 'rotateX(60deg) rotateZ(-28deg) scaleY(0.3)',
            opacity: 0.34,
          }}
        >
          <span
            className="absolute inset-0 rounded-full"
            style={{
              border: '1px dashed rgba(255,213,138,0.14)',
              boxShadow: '0 0 50px rgba(255,196,120,0.05)',
              animation: 'hub-ring-breathe 22s ease-in-out infinite',
            }}
          />
        </div>
      )}

      {/* 环心辉光：把星环与地球连成一个整体 */}
      <div
        className="absolute left-[58%] top-[61%] h-[120vmax] w-[120vmax] -translate-x-1/2 -translate-y-1/2 rounded-full"
        style={{
          background:
            'radial-gradient(circle, rgba(34,211,238,0.08) 0%, rgba(56,189,248,0.04) 38%, transparent 66%)',
          filter: 'blur(24px)',
        }}
      />
    </div>
  )
}
