import { useState } from 'react'
import { CircleDollarSign, Lock, ShieldCheck, User } from 'lucide-react'

import { useIdentityStore } from './stores/useIdentityStore'

/**
 * 用户主页（profile stage）。
 *
 * 数据边界：
 *   - UID / 阵营 / 公开人设 / 隐藏标签来自本地身份 store（初始化时已真实建实体）；
 *   - 官方币 / 黑市币 / 威望：后端没有经济接口，显示占位 0 并明确标注，
 *     不冒充真实余额；
 *   - 子系统解锁态为本地分级，不是安全边界；
 *   - 「保存公开人设」走 PUT /api/v2/entities/<id>，失败原样显示后端 error。
 */

const SUBSYSTEMS = [
  { id: 'chat', name: '意识链接', code: 'CHAT', unlocked: true },
  { id: 'console', name: '创世纪（仅限管理员）', code: 'CONSOLE', unlocked: true },
  { id: 'cognition', name: '神经测写', code: 'COGNITION', unlocked: true },
  { id: 'realm', name: '异能者秘境', code: 'SECRET REALM', unlocked: false },
  { id: 'cultivation', name: '修仙系统', code: 'CULTIVATION', unlocked: false },
]

const TAG_LABELS = [
  { key: 'chaos', label: '混沌', className: 'text-rose-300/80 border-rose-300/25' },
  { key: 'law', label: '秩序', className: 'text-sky-300/80 border-sky-300/25' },
  {
    key: 'deception',
    label: '欺骗',
    className: 'text-purple-300/80 border-purple-300/25',
  },
]

function StatRow({ label, value, note }) {
  return (
    <div className="flex items-center justify-between border-b border-white/5 py-2">
      <span className="font-mono text-[10px] tracking-[0.14em] text-white/40">
        {label}
      </span>
      <span className="text-right">
        <span className="block text-sm text-white/85">{value}</span>
        {note && (
          <span className="mt-0.5 block font-mono text-[9px] text-white/25">
            {note}
          </span>
        )}
      </span>
    </div>
  )
}

export default function UserProfileView({ onBack, onOpenSetup }) {
  const identity = useIdentityStore()
  const [persona, setPersona] = useState(identity.persona)

  const saving = identity.personaSaveStatus === 'saving'
  const canSave = !saving && persona.trim() !== identity.persona

  const handleSave = async () => {
    await identity.updatePersona(persona)
  }

  const tags = TAG_LABELS.filter(
    (tag) => Number(identity.tags?.[tag.key]) > 0,
  )

  return (
    <section className="absolute inset-0 flex flex-col overflow-y-auto bg-tech-bg px-4 py-6">
      <header className="flex items-center justify-between border-b border-cyan-300/10 pb-3">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-full border border-cyan-300/30 bg-cyan-400/[0.05] text-cyan-100/80">
            <User size={16} strokeWidth={1.7} />
          </span>
          <div>
            <p className="font-mono text-[9px] tracking-[0.24em] text-cyan-200/45">
              观察者档案
            </p>
            <h1 className="text-lg font-medium text-white">
              {identity.name || '观测者'}
            </h1>
          </div>
        </div>
        <button
          type="button"
          onClick={onBack}
          className="rounded-sm border border-white/10 px-3 py-1.5 text-xs text-white/55 transition-colors hover:border-white/25 hover:text-white"
        >
          返回中枢
        </button>
      </header>

      <div className="mx-auto mt-5 w-full max-w-3xl space-y-5">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-sm border border-cyan-300/15 p-4">
            <h2 className="font-mono text-[10px] tracking-[0.16em] text-cyan-200/55">
              基础身份
            </h2>
            <div className="mt-2">
              <StatRow label="UID" value={identity.userId} />
              <StatRow label="阵营" value="散人" note="未加入任何势力" />
              <StatRow
                label="实体 ID"
                value={identity.entityId || '未建立'}
                note={identity.entityId ? '已写入后端实体库' : '请先完成初始化'}
              />
              <StatRow
                label="公开人设"
                value={identity.persona || '未填写'}
              />
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="font-mono text-[9px] tracking-[0.14em] text-white/30">
                隐藏标签
              </span>
              {tags.length > 0 ? (
                tags.map((tag) => (
                  <span
                    key={tag.key}
                    className={`rounded-sm border px-2 py-[1px] font-mono text-[10px] ${tag.className}`}
                  >
                    {tag.label} +{Number(identity.tags[tag.key])}
                  </span>
                ))
              ) : (
                <span className="font-mono text-[10px] text-white/25">
                  未观测到倾向
                </span>
              )}
            </div>
          </div>

          <div className="rounded-sm border border-cyan-300/15 p-4">
            <h2 className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.16em] text-cyan-200/55">
              <CircleDollarSign size={11} strokeWidth={1.8} />
              资产与威望
            </h2>
            <div className="mt-2">
              <StatRow label="官方币" value="0" />
              <StatRow label="黑市币" value="0" />
              <StatRow label="威望" value="0" />
            </div>
            <p className="mt-2 font-mono text-[9px] leading-relaxed text-amber-200/50">
              后端未提供经济 / 威望接口，以上为占位 0，不代表真实余额。
            </p>
          </div>
        </div>

        <div className="rounded-sm border border-cyan-300/15 p-4">
          <h2 className="font-mono text-[10px] tracking-[0.16em] text-cyan-200/55">
            子系统解锁态
          </h2>
          <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {SUBSYSTEMS.map((system) => (
              <div
                key={system.id}
                className={`flex items-center justify-between rounded-sm border px-3 py-2 ${
                  system.unlocked
                    ? 'border-cyan-300/20 text-white/80'
                    : 'border-white/10 text-white/35'
                }`}
              >
                <span className="flex items-center gap-2 text-sm">
                  {system.unlocked ? (
                    <ShieldCheck size={12} strokeWidth={1.8} className="text-cyan-300/70" />
                  ) : (
                    <Lock size={12} strokeWidth={1.8} className="text-white/30" />
                  )}
                  {system.name}
                  <span className="font-mono text-[9px] text-white/30">
                    ({system.code})
                  </span>
                </span>
                <span
                  className={`font-mono text-[10px] ${
                    system.unlocked ? 'text-cyan-200/70' : 'text-white/25'
                  }`}
                >
                  {system.unlocked ? '已解锁' : '未解锁'}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-sm border border-cyan-300/15 p-4">
          <h2 className="font-mono text-[10px] tracking-[0.16em] text-cyan-200/55">
            修改公开人设
          </h2>
          <textarea
            value={persona}
            onChange={(event) => setPersona(event.target.value)}
            maxLength={200}
            rows={3}
            placeholder="别人能观察到的身份、态度或来意"
            className="mt-2 w-full resize-none rounded-sm border border-cyan-300/20 bg-transparent px-3 py-2 text-sm leading-relaxed text-white outline-none placeholder:text-white/25 focus:border-cyan-300/50"
          />

          {identity.personaSaveError && (
            <p className="mt-2 rounded-sm border border-amber-300/25 bg-amber-300/5 px-3 py-2 text-xs text-amber-200/70">
              {identity.personaSaveError}
            </p>
          )}
          {identity.personaSaveStatus === 'saved' && (
            <p className="mt-2 text-xs text-emerald-300/70">
              已保存到后端实体 public_attributes。
            </p>
          )}
          {identity.personaSaveStatus === 'saved-local' && (
            <p className="mt-2 text-xs text-white/45">
              已保存到本地档案（未连接后端实体）。
            </p>
          )}

          <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
            {onOpenSetup && (
              <button
                type="button"
                onClick={onOpenSetup}
                className="rounded-sm border border-white/10 px-3 py-1.5 text-xs text-white/50 transition-colors hover:border-white/25 hover:text-white"
              >
                重新初始化
              </button>
            )}
            <button
              type="button"
              onClick={handleSave}
              disabled={!canSave}
              className="rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-4 py-1.5 text-xs font-medium text-cyan-100 transition-colors hover:border-cyan-300/60 hover:bg-cyan-400/20 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {saving ? '保存中…' : '保存公开人设'}
            </button>
          </div>
          {!identity.entityId && (
            <p className="mt-2 font-mono text-[9px] leading-relaxed text-white/30">
              当前为本地档案模式（Phase 2 起不再显式建实体）：修改仅写入浏览器本地存储，
              不会伪造后端同步成功。
            </p>
          )}
        </div>
      </div>
    </section>
  )
}
