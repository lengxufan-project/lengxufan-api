/**
 * HubBackdrop —— 中枢星系的底层星空（视差第 0 层）。
 * 深空底色、星云、多重星场与流星都在这里；
 * 巨型倾斜星环已拆到 HoloRings（中层视差），本组件不再承担星环。
 * 与 HubView 的布局 / 交互逻辑完全解耦。
 */

/** 细密星场（每个 radial-gradient 为一个极小星点，按不同尺寸平铺） */
const FINE_STARS = [
  'radial-gradient(1px 1px at 8% 12%, rgba(255,255,255,0.85), transparent)',
  'radial-gradient(1px 1px at 21% 64%, rgba(186,247,255,0.8), transparent)',
  'radial-gradient(1px 1px at 34% 27%, rgba(255,255,255,0.65), transparent)',
  'radial-gradient(1px 1px at 47% 81%, rgba(147,197,253,0.75), transparent)',
  'radial-gradient(1px 1px at 58% 19%, rgba(255,255,255,0.9), transparent)',
  'radial-gradient(1px 1px at 69% 52%, rgba(186,247,255,0.6), transparent)',
  'radial-gradient(1px 1px at 78% 88%, rgba(255,255,255,0.75), transparent)',
  'radial-gradient(1px 1px at 89% 36%, rgba(196,211,255,0.7), transparent)',
  'radial-gradient(1px 1px at 4% 74%, rgba(255,255,255,0.55), transparent)',
  'radial-gradient(1px 1px at 27% 8%, rgba(255,224,178,0.6), transparent)',
  'radial-gradient(1px 1px at 64% 95%, rgba(255,255,255,0.5), transparent)',
  'radial-gradient(1px 1px at 92% 66%, rgba(186,247,255,0.55), transparent)',
]

const FINE_STAR_SIZES = [
  '190px 170px',
  '240px 220px',
  '160px 200px',
  '280px 240px',
  '210px 190px',
  '260px 230px',
  '170px 150px',
  '230px 260px',
  '200px 180px',
  '250px 210px',
  '150px 190px',
  '220px 200px',
]

/** 中等亮度的星点（带一点光晕） */
const MID_STARS = [
  'radial-gradient(1.6px 1.6px at 14% 31%, rgba(255,255,255,0.95), rgba(186,247,255,0.35) 55%, transparent)',
  'radial-gradient(1.4px 1.4px at 38% 73%, rgba(186,247,255,0.85), rgba(59,130,246,0.2) 58%, transparent)',
  'radial-gradient(1.8px 1.8px at 62% 17%, rgba(255,255,255,0.9), rgba(186,247,255,0.28) 52%, transparent)',
  'radial-gradient(1.3px 1.3px at 84% 58%, rgba(196,211,255,0.85), rgba(59,130,246,0.18) 60%, transparent)',
  'radial-gradient(1.5px 1.5px at 8% 86%, rgba(255,233,196,0.8), rgba(255,196,120,0.16) 56%, transparent)',
  'radial-gradient(1.7px 1.7px at 26% 9%, rgba(255,255,255,0.82), rgba(186,247,255,0.22) 58%, transparent)',
  'radial-gradient(1.4px 1.4px at 72% 91%, rgba(186,247,255,0.8), rgba(56,189,248,0.2) 56%, transparent)',
  'radial-gradient(1.5px 1.5px at 94% 22%, rgba(255,255,255,0.78), rgba(147,197,253,0.2) 60%, transparent)',
  'radial-gradient(1.2px 1.2px at 52% 44%, rgba(255,255,255,0.72), rgba(186,247,255,0.18) 62%, transparent)',
  'radial-gradient(1.6px 1.6px at 18% 54%, rgba(255,255,255,0.7), rgba(96,165,250,0.16) 60%, transparent)',
]

const MID_STAR_SIZES = [
  '360px 330px',
  '420px 380px',
  '500px 440px',
  '460px 420px',
  '390px 360px',
  '520px 470px',
  '480px 400px',
  '440px 460px',
  '340px 320px',
  '400px 370px',
]

/** 更亮的大星（稀疏分布，带明显光晕） */
const BRIGHT_STARS = [
  'radial-gradient(2.4px 2.4px at 19% 24%, rgba(255,255,255,1), rgba(186,247,255,0.4) 38%, transparent)',
  'radial-gradient(2px 2px at 66% 12%, rgba(255,255,255,0.95), rgba(147,197,253,0.32) 42%, transparent)',
  'radial-gradient(2.6px 2.6px at 83% 74%, rgba(255,255,255,0.9), rgba(186,247,255,0.28) 42%, transparent)',
  'radial-gradient(2.2px 2.2px at 35% 88%, rgba(255,241,214,0.92), rgba(255,196,120,0.22) 44%, transparent)',
  'radial-gradient(1.9px 1.9px at 8% 47%, rgba(255,255,255,0.85), rgba(96,165,250,0.22) 46%, transparent)',
  'radial-gradient(2.5px 2.5px at 57% 67%, rgba(255,255,255,0.88), rgba(56,189,248,0.2) 44%, transparent)',
]

const BRIGHT_STAR_SIZES = [
  '740px 640px',
  '860px 760px',
  '960px 820px',
  '800px 720px',
  '700px 600px',
  '900px 800px',
]

/** 少量手工放置的闪耀星，带 CSS 呼吸闪烁 */
const TWINKLE_STARS = [
  { left: '7%', top: '17%', size: 2.5, color: 'rgba(255,255,255,0.92)', dur: '4.6s', delay: '0s' },
  { left: '23%', top: '9%', size: 1.8, color: 'rgba(186,247,255,0.85)', dur: '6.2s', delay: '1.4s' },
  { left: '38%', top: '23%', size: 2, color: 'rgba(255,255,255,0.8)', dur: '5.4s', delay: '0.8s' },
  { left: '53%', top: '7%', size: 2.8, color: 'rgba(214,252,255,0.95)', dur: '7s', delay: '2.1s' },
  { left: '71%', top: '19%', size: 2.2, color: 'rgba(255,255,255,0.85)', dur: '5.8s', delay: '0.4s' },
  { left: '86%', top: '11%', size: 1.7, color: 'rgba(196,211,255,0.8)', dur: '6.6s', delay: '3s' },
  { left: '13%', top: '68%', size: 2.1, color: 'rgba(255,233,196,0.85)', dur: '6s', delay: '1.9s' },
  { left: '29%', top: '84%', size: 1.7, color: 'rgba(255,255,255,0.72)', dur: '5.1s', delay: '2.6s' },
  { left: '44%', top: '79%', size: 2.3, color: 'rgba(186,247,255,0.8)', dur: '7.4s', delay: '0.2s' },
  { left: '69%', top: '72%', size: 2.6, color: 'rgba(255,255,255,0.9)', dur: '5.6s', delay: '1.1s' },
  { left: '82%', top: '57%', size: 1.9, color: 'rgba(147,197,253,0.82)', dur: '6.8s', delay: '2.9s' },
  { left: '93%', top: '86%', size: 2.2, color: 'rgba(255,255,255,0.78)', dur: '5.9s', delay: '0.6s' },
  { left: '4%', top: '39%', size: 1.6, color: 'rgba(255,255,255,0.65)', dur: '7.2s', delay: '3.4s' },
  { left: '59%', top: '46%', size: 1.6, color: 'rgba(186,247,255,0.65)', dur: '4.8s', delay: '1.7s' },
]

export default function HubBackdrop() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 z-0 overflow-hidden">
      {/* 背景动效所需 keyframes（纯 CSS，无 WebGL） */}
      <style>{`
        @keyframes hv-breathe-blue {
          0%, 100% { opacity: .5; transform: scale(1); }
          50% { opacity: .82; transform: scale(1.08); }
        }
        @keyframes hv-breathe-violet {
          0%, 100% { opacity: .32; transform: scale(1); }
          50% { opacity: .62; transform: scale(1.1); }
        }
        @keyframes hv-breathe-gold {
          0%, 100% { opacity: .22; transform: scale(1); }
          50% { opacity: .46; transform: scale(1.06); }
        }
        @keyframes hv-star-field {
          0%, 100% { opacity: .72; }
          50% { opacity: 1; }
        }
        @keyframes hv-star-twinkle {
          0%, 100% { opacity: .32; transform: scale(.72); }
          50% { opacity: 1; transform: scale(1.18); }
        }
        @keyframes hv-particle-rise {
          0% { transform: translate3d(0, 0, 0); opacity: 0; }
          10% { opacity: .8; }
          55% { opacity: .4; }
          100% { transform: translate3d(var(--dx, -30px), -44vh, 0); opacity: 0; }
        }
        @keyframes hv-meteor {
          0% { transform: translate3d(0, 0, 0) rotate(-32deg); opacity: 0; }
          3% { opacity: .8; }
          11% { opacity: .5; }
          20%, 100% { transform: translate3d(72vw, 44vh, 0) rotate(-32deg); opacity: 0; }
        }
        @keyframes hv-scan-drift {
          to { background-position: 0 44px; }
        }
        .hv-star {
          position: absolute;
          border-radius: 9999px;
          background: var(--star-color, #fff);
          box-shadow:
            0 0 4px var(--star-color, #fff),
            0 0 12px var(--star-color, #fff),
            0 0 22px rgba(125, 232, 255, 0.24);
          animation: hv-star-twinkle var(--star-dur, 5s) ease-in-out infinite;
          animation-delay: var(--star-delay, 0s);
          will-change: transform, opacity;
        }
        .hv-particle {
          position: absolute;
          width: 2px;
          height: 2px;
          border-radius: 9999px;
          background: #7ce8ff;
          box-shadow: 0 0 6px rgba(0, 240, 255, 0.75), 0 0 14px rgba(0, 240, 255, 0.32);
          animation: hv-particle-rise var(--dur, 12s) linear infinite;
          will-change: transform, opacity;
        }
        .hv-particle--gold {
          background: #ffd58a;
          box-shadow: 0 0 6px rgba(255, 196, 120, 0.75), 0 0 14px rgba(255, 196, 120, 0.3);
        }
        .hv-meteor {
          position: absolute;
          width: 130px;
          height: 1px;
          border-radius: 9999px;
          background: linear-gradient(90deg, transparent, rgba(214, 252, 255, 0.7));
          animation: hv-meteor var(--meteor-dur, 11s) linear infinite;
          animation-delay: var(--meteor-delay, 0s);
          opacity: 0;
          will-change: transform, opacity;
        }
      `}</style>

      {/* ---- 星河贴图：真实星云底图，cover 铺满，opacity 0.6 ---- */}
      <img
        src="/assets/galaxy.jpg"
        alt=""
        draggable="false"
        className="absolute inset-0 h-full w-full select-none object-cover opacity-60"
      />

      {/* ---- 深蓝→紫全屏星云基底：多层 radial 叠加，screen 融合出深空氛围 ---- */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(125% 92% at 50% 36%, #0a1738 0%, #151040 46%, #241045 68%, #040614 100%), radial-gradient(90% 70% at 78% 22%, rgba(88,28,135,0.5), transparent 60%), radial-gradient(80% 60% at 12% 82%, rgba(30,64,175,0.42), transparent 58%)',
          mixBlendMode: 'screen',
          opacity: 0.72,
        }}
      />

      {/* ---- 深空蓝黑着色：半透明罩在星河图上，统一整体色调 ---- */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(ellipse 82% 68% at 50% 42%, rgba(11,26,54,0.6) 0%, rgba(7,18,36,0.62) 34%, rgba(3,10,22,0.72) 64%, rgba(1,3,8,0.86) 100%)',
        }}
      />

      {/* 银河尘埃带（斜向的柔光，不抢中心恒星） */}
      <div
        className="absolute left-1/2 top-1/2"
        style={{
          width: '210vw',
          height: '42vh',
          transform: 'translate(-50%, -50%) rotate(-26deg)',
          background:
            'linear-gradient(90deg, transparent 0%, rgba(59,130,246,0.06) 18%, rgba(186,247,255,0.1) 42%, rgba(255,255,255,0.14) 50%, rgba(186,247,255,0.09) 58%, rgba(59,130,246,0.05) 82%, transparent 100%)',
          filter: 'blur(28px)',
          opacity: 0.55,
        }}
      />

      {/* 星云：左上幽蓝、右下青色、中心暖金 */}
      <div
        className="absolute left-[-16%] top-[-22%] h-[62vmax] w-[62vmax] rounded-full blur-3xl"
        style={{
          background:
            'radial-gradient(circle, rgba(76,29,149,0.26), rgba(30,64,175,0.12) 42%, rgba(76,29,149,0) 70%)',
          animation: 'hv-breathe-violet 19s ease-in-out infinite',
        }}
      />
      <div
        className="absolute bottom-[-24%] right-[-14%] h-[64vmax] w-[64vmax] rounded-full blur-3xl"
        style={{
          background:
            'radial-gradient(circle, rgba(0,240,255,0.14), rgba(59,130,246,0.07) 42%, rgba(0,240,255,0) 70%)',
          animation: 'hv-breathe-blue 14s ease-in-out infinite',
        }}
      />
      <div
        className="absolute left-[30%] top-[46%] h-[40vmax] w-[40vmax] rounded-full blur-3xl"
        style={{
          background: 'radial-gradient(circle, rgba(255,196,120,0.12), rgba(255,196,120,0) 62%)',
          animation: 'hv-breathe-gold 16s ease-in-out infinite',
        }}
      />

      {/* ---- 密集星场：三层不同密度的平铺星点 ---- */}
      <div
        className="absolute inset-0"
        style={{
          backgroundImage: FINE_STARS.join(','),
          backgroundSize: FINE_STAR_SIZES.join(','),
          backgroundRepeat: 'repeat',
          animation: 'hv-star-field 8s ease-in-out infinite',
        }}
      />
      <div
        className="absolute inset-0"
        style={{
          backgroundImage: MID_STARS.join(','),
          backgroundSize: MID_STAR_SIZES.join(','),
          backgroundRepeat: 'repeat',
          animation: 'hv-star-field 12s ease-in-out infinite reverse',
          animationDelay: '1.5s',
        }}
      />
      <div
        className="absolute inset-0"
        style={{
          backgroundImage: BRIGHT_STARS.join(','),
          backgroundSize: BRIGHT_STAR_SIZES.join(','),
          backgroundRepeat: 'repeat',
          animation: 'hv-star-field 16s ease-in-out infinite',
          animationDelay: '3s',
        }}
      />

      {/* 手工星点的呼吸闪烁 */}
      {TWINKLE_STARS.map((star, index) => (
        <span
          key={index}
          className="hv-star"
          style={{
            left: star.left,
            top: star.top,
            width: star.size,
            height: star.size,
            ['--star-color']: star.color,
            ['--star-dur']: star.dur,
            ['--star-delay']: star.delay,
          }}
        />
      ))}

      {/* 巨大星环已拆到 HoloRings（独立中层视差），此处只保留星空与尘埃 */}

      {/* 缓慢下移的扫描线网格：增强空间纵深（背景位移动画） */}
      <div
        className="absolute inset-0 bg-scanline bg-[length:100%_4px] opacity-[0.06]"
        style={{ animation: 'hv-scan-drift 38s linear infinite' }}
      />

      {/* 缓慢上浮的星际尘埃（青色主 + 金色点缀） */}
      <div className="absolute inset-0 opacity-70">
        <span className="hv-particle" style={{ left: '10%', top: '52%', ['--dx']: '-26px', ['--dur']: '11s', animationDelay: '0s' }} />
        <span className="hv-particle" style={{ left: '24%', top: '44%', ['--dx']: '-44px', ['--dur']: '13s', animationDelay: '1.6s' }} />
        <span className="hv-particle hv-particle--gold" style={{ left: '38%', top: '58%', ['--dx']: '-18px', ['--dur']: '14s', animationDelay: '0.8s' }} />
        <span className="hv-particle" style={{ left: '56%', top: '46%', ['--dx']: '-36px', ['--dur']: '12s', animationDelay: '2.2s' }} />
        <span className="hv-particle" style={{ left: '68%', top: '60%', ['--dx']: '-24px', ['--dur']: '15s', animationDelay: '3.4s' }} />
        <span className="hv-particle hv-particle--gold" style={{ left: '80%', top: '42%', ['--dx']: '-46px', ['--dur']: '12.5s', animationDelay: '1.2s' }} />
        <span className="hv-particle" style={{ left: '90%', top: '56%', ['--dx']: '-20px', ['--dur']: '13.5s', animationDelay: '4s' }} />
        <span className="hv-particle" style={{ left: '6%', top: '38%', ['--dx']: '-30px', ['--dur']: '12.5s', animationDelay: '2.8s' }} />
        <span className="hv-particle" style={{ left: '46%', top: '34%', ['--dx']: '-22px', ['--dur']: '16s', animationDelay: '5.2s' }} />
        <span className="hv-particle hv-particle--gold" style={{ left: '62%', top: '30%', ['--dx']: '-34px', ['--dur']: '17s', animationDelay: '6.4s' }} />
      </div>

      {/* 极淡的流星 */}
      <span className="hv-meteor" style={{ left: '12%', top: '12%', ['--meteor-dur']: '13s', ['--meteor-delay']: '2s' }} />
      <span className="hv-meteor" style={{ left: '58%', top: '4%', ['--meteor-dur']: '17s', ['--meteor-delay']: '9s' }} />

      {/* 中枢中心青色辉光（为恒星提供环境反射） */}
      <div
        className="absolute left-1/2 top-1/2 h-[78vh] w-[78vh] -translate-x-1/2 -translate-y-1/2 rounded-full"
        style={{
          background:
            'radial-gradient(circle, rgba(0,240,255,0.09) 0%, rgba(59,130,246,0.05) 40%, transparent 70%)',
          animation: 'hv-breathe-blue 13s ease-in-out infinite',
        }}
      />

      {/* 四周极弱的径向暗角：轻微收束视线，不压掉星河细节 */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_32%,rgba(0,0,0,0.16)_62%,rgba(0,0,0,0.34)_84%,rgba(0,0,0,0.5)_100%)]" />
    </div>
  )
}
