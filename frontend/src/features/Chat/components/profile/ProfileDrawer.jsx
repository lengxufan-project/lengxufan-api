import { useChatStore } from '../../stores/useChatStore'
import { buildProfile, pickTrace } from '../../utils/profileParser'
import ProfileHero from './ProfileHero'
import ProfileInfoList from './ProfileInfoList'
import ProfileRelation from './ProfileRelation'
import ProfileSecrets from './ProfileSecrets'

// 角色外观只区分 AI / 用户，人物数据全部来自 traceData。
const ROLE_META = {
  ai: {
    sub: 'AI · 心智推演主体',
    glow: 'ring-blue-500/50 shadow-[0_0_60px_rgba(59,130,246,0.35)]',
    avatarBg: 'bg-blue-600/25 text-blue-200',
  },
  user: {
    sub: '用户 · 我方',
    glow: 'ring-emerald-500/50 shadow-[0_0_60px_rgba(16,185,129,0.35)]',
    avatarBg: 'bg-emerald-600/25 text-emerald-200',
  },
}

/**
 * 人物档案大画幅抽屉：点击头像从右侧滑出。
 * 数据解析全部交给 utils/profileParser，本文件只负责布局总装。
 */
export default function ProfileDrawer({ role, onClose }) {
  const traceData = useChatStore((state) => state.traceData)
  const activeTurnId = useChatStore((state) => state.activeTurnId)

  const meta = ROLE_META[role]
  if (!meta) return null

  const trace = pickTrace(traceData, activeTurnId)
  const profile = buildProfile(role, trace)

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="flex h-full w-[60vw] flex-col border border-white/10 bg-[#0d1117]/80 backdrop-blur-xl"
        onClick={(event) => event.stopPropagation()}
      >
        {/* 顶栏 */}
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-white/10 px-4">
          <h2 className="font-mono text-sm tracking-widest text-gray-200">
            人物档案
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-white/10 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-gray-800 hover:text-white"
          >
            ✕ 关闭
          </button>
        </div>

        {/* 主体：左 40% 渐变 + 右 60% 列表 */}
        <div className="grid flex-1 grid-cols-1 overflow-y-auto md:grid-cols-5">
          <ProfileHero meta={meta} name={profile.name} initial={profile.initial} />

          <div className="space-y-6 p-6 md:col-span-3">
            <ProfileInfoList items={profile.info} />
            <ProfileRelation
              relation={profile.relation}
              missing={profile.missing}
            />
            <ProfileSecrets secrets={profile.secrets} />
          </div>
        </div>
      </div>
    </div>
  )
}
