import { Lock, RefreshCw, Search } from 'lucide-react'
import { isEntryLocked } from './utils/codexAccess'

const SECTIONS = [
  { id: 'world', name: '世界规则', code: 'RULES' },
  { id: 'faction', name: '种族与势力', code: 'FACTIONS' },
  { id: 'character', name: '角色档案', code: 'CHARACTERS' },
]

/** 左侧树状目录：世界规则 / 种族与势力 / 角色档案。 */
export default function CodexTree({
  activeType,
  onType,
  query,
  onQuery,
  items,
  loading,
  error,
  selected,
  onSelect,
  onReload,
  role,
  unlocked,
}) {
  // user 视角下隐藏“底层规则定义”入口。
  const sections =
    role === 'admin' ? SECTIONS : SECTIONS.filter((item) => item.id !== 'world')

  return (
    <aside className="flex min-h-0 w-full shrink-0 flex-col border-b border-white/[0.08] lg:w-[248px] lg:border-b-0 lg:border-r">
      <div className="border-b border-white/[0.06] px-3 py-2">
        <p className="font-mono text-[8px] tracking-[0.18em] text-cyan-200/45">
          CODEX // 目录
        </p>
      </div>

      <nav className="flex shrink-0 gap-1 border-b border-white/[0.06] px-2 py-1.5">
        {sections.map((section) => (
          <button
            key={section.id}
            type="button"
            onClick={() => onType(section.id)}
            className={`rounded-sm border px-2 py-1 text-[10px] transition-colors ${
              activeType === section.id
                ? 'border-cyan-300/40 bg-cyan-400/10 text-cyan-100'
                : 'border-transparent text-white/40 hover:text-white/70'
            }`}
          >
            {section.name}
          </button>
        ))}
      </nav>

      {role !== 'admin' && (
        <p className="px-3 py-1.5 font-mono text-[8px] leading-relaxed text-white/25">
          用户视角：底层规则定义入口已隐藏。
        </p>
      )}

      {(activeType === 'character' || activeType === 'faction') && (
        <div className="flex shrink-0 items-center gap-1.5 border-b border-white/[0.06] px-2 py-1.5">
          <Search size={11} strokeWidth={1.8} className="text-white/30" />
          <input
            value={query}
            onChange={(event) => onQuery(event.target.value)}
            placeholder="搜索名称"
            className="min-w-0 flex-1 bg-transparent text-[11px] text-white outline-none placeholder:text-white/25"
          />
          <button
            type="button"
            onClick={onReload}
            aria-label="刷新列表"
            className="text-white/35 hover:text-white/70"
          >
            <RefreshCw size={11} strokeWidth={1.8} />
          </button>
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
        {activeType === 'world' && (
          <p className="rounded-sm border border-white/[0.06] px-2.5 py-2 text-[10px] leading-relaxed text-white/35">
            世界规则未接入：后端暂无对应接口，本目录不编造规则条目。
          </p>
        )}

        {activeType !== 'world' && loading && (
          <p className="px-2 py-2 text-[10px] text-white/35">读取档案列表…</p>
        )}

        {activeType !== 'world' && error && (
          <p className="px-2 py-2 text-[10px] leading-relaxed text-amber-200/65">
            {error}
          </p>
        )}

        {activeType !== 'world' && !loading && !error && items.length === 0 && (
          <p className="rounded-sm border border-white/[0.06] px-2.5 py-2 text-[10px] leading-relaxed text-white/35">
            {activeType === 'faction'
              ? '势力实体尚未入库（后端 type=faction 当前返回空列表）。'
              : '暂无角色档案。可在右上角“+ 新建实体”写入世界目录。'}
          </p>
        )}

        {activeType !== 'world' &&
          items.map((entity) => {
            const locked = isEntryLocked(entity, role, unlocked)
            const active = selected?.entity_id === entity.entity_id
            return (
              <button
                key={entity.entity_id}
                type="button"
                onClick={() => onSelect(entity)}
                className={`mb-0.5 flex w-full items-center gap-1.5 rounded-sm border px-2 py-1.5 text-left transition-colors ${
                  active
                    ? 'border-cyan-300/30 bg-cyan-400/[0.07]'
                    : 'border-transparent hover:bg-white/[0.025]'
                }`}
              >
                <span className="min-w-0 flex-1 truncate text-[11px] text-white/70">
                  {entity.name || '未命名'}
                </span>
                {locked && (
                  <span className="inline-flex shrink-0 items-center gap-0.5 font-mono text-[8px] text-amber-200/60">
                    <Lock size={8} strokeWidth={1.8} />
                    未解锁
                  </span>
                )}
              </button>
            )
          })}
      </div>
    </aside>
  )
}
