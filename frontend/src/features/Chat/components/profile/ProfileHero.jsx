/**
 * 人物档案左侧主视觉：渐变背景 + 发光头像 + 名字/副标题。
 * 纯展示，角色外观由 ProfileDrawer 传入的 meta 决定。
 */
export default function ProfileHero({ meta, name, initial }) {
  return (
    <div className="flex items-center justify-center border-b border-white/10 bg-gradient-to-br from-blue-900/20 to-black p-6 md:col-span-2 md:border-b-0 md:border-r md:border-white/10">
      <div className="flex flex-col items-center gap-5">
        <div
          className={`flex h-32 w-32 items-center justify-center rounded-full text-5xl font-bold ring-2 ${meta.glow} ${meta.avatarBg}`}
        >
          {initial}
        </div>
        <div className="text-center">
          <p className="text-2xl font-medium text-white">{name}</p>
          <p className="mt-1.5 font-mono text-xs tracking-widest text-gray-400">
            {meta.sub}
          </p>
        </div>
      </div>
    </div>
  )
}
