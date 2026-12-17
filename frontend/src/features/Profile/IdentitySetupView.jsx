import { useState } from 'react'
import { Dices, Sparkles } from 'lucide-react'
import { useIdentityStore } from './stores/useIdentityStore'

/**
 * 身份初始化 · 系统生成流（Phase 2）。
 *
 * 用户只需要两件事：
 *   1) 输入名字；
 *   2) 点「随机生成初始人设」——身份 / 公开人设 / 隐藏标签从本地 Mock 池抽取。
 * 抽完之后三个字段都可以单行修改。
 *
 * 提交只调用一次 POST /api/v2/chat（char_id: "system"）。接口不通时
 * store 会把真实状态码与档案写进 localStorage 兜底，并照常放行到 Hub，
 * 不在界面上暴露红色后端报错。
 */

const IDENTITY_POOL = [
  '夜班巡夜人',
  '旧城修表匠',
  '码头记账人',
  '落魄私家侦探',
  '失窃画作修复师',
  '地下诊所医生',
  '市档案馆管理员',
  '街角占卜师',
]

const PERSONA_POOL = [
  '白天替人修表，夜里替人改档案',
  '接单不问来路，只问价钱',
  '仍在天亮前绕城一圈，像什么都没发生',
  '靠变卖旧物维持体面，从不解释来处',
  '知道每一条走私航线的名字，但从不上船',
  '自称旅行画师，实际在替人寻找失窃旧物',
  '替人保管记忆，也替人删掉记忆',
  '在雨里摆摊，只给愿意听真话的人算命',
]

const TAG_POOL = [
  { chaos: 5, law: 5, deception: 0 },
  { chaos: 5, law: 0, deception: 5 },
  { chaos: 0, law: 5, deception: 0 },
  { chaos: 5, law: 0, deception: 0 },
  { chaos: 0, law: 0, deception: 5 },
]

const TAG_FIELDS = [
  { key: 'chaos', label: '混沌', tone: 'text-rose-300/75' },
  { key: 'law', label: '秩序', tone: 'text-sky-300/75' },
  { key: 'deception', label: '欺骗', tone: 'text-purple-300/75' },
]

const pick = (pool) => pool[Math.floor(Math.random() * pool.length)]

export default function IdentitySetupView({ onBack, onDone }) {
  const saved = useIdentityStore()
  const [name, setName] = useState(saved.name)
  const [identity, setIdentity] = useState(saved.identity || '')
  const [persona, setPersona] = useState(saved.persona || '')
  const [tags, setTags] = useState(saved.tags || { chaos: 0, law: 0, deception: 0 })
  const [generated, setGenerated] = useState(Boolean(saved.identity || saved.persona))
  const [hint, setHint] = useState(null)

  const submitting = saved.submitStatus === 'submitting'
  const canSubmit = name.trim().length > 0 && !submitting

  const handleGenerate = () => {
    setIdentity(pick(IDENTITY_POOL))
    setPersona(pick(PERSONA_POOL))
    setTags({ ...pick(TAG_POOL) })
    setGenerated(true)
    setHint(null)
  }

  const handleTag = (key, value) => {
    const next = Math.max(0, Math.min(10, Number(value) || 0))
    setTags((previous) => ({ ...previous, [key]: next }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (!canSubmit) {
      setHint('请先输入名字')
      return
    }
    // store 对网络失败也返回 ok:true（本地兜底），因此这里总是进入 Hub。
    await saved.submitIdentity({ name, identity, persona, tags })
    onDone?.()
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="absolute inset-0 flex items-center justify-center overflow-y-auto bg-tech-bg px-4 py-8"
    >
      <button
        type="button"
        onClick={onBack}
        className="absolute left-4 top-4 flex items-center gap-1.5 font-mono text-[9px] tracking-[0.14em] text-cyan-200/45 transition-colors hover:text-white"
      >
        ← 返回中枢
      </button>
      <div className="w-full max-w-md rounded-sm border border-cyan-300/20 bg-white/[0.02] p-5 backdrop-blur-sm">
        <header className="border-b border-cyan-300/10 pb-3">
          <p className="font-mono text-[9px] tracking-[0.28em] text-cyan-200/45">
            IDENTITY // 系统生成
          </p>
          <h1 className="mt-1 text-lg font-medium text-white">生成你的初始档案</h1>
          <p className="mt-1 text-[11px] leading-relaxed text-white/40">
            输入名字，其余身份信息由系统从本地词池抽取，抽完可单行修改。
          </p>
        </header>

        <div className="mt-4 space-y-4">
          <label className="block">
            <span className="font-mono text-[10px] tracking-[0.14em] text-cyan-200/60">
              名字 <span className="text-cyan-200/45">*</span>
            </span>
            <input
              value={name}
              onChange={(event) => {
                setName(event.target.value)
                setHint(null)
              }}
              maxLength={40}
              placeholder="例如：陆银"
              className="mt-1 w-full rounded-sm border border-cyan-300/20 bg-transparent px-3 py-2 text-sm text-white outline-none placeholder:text-white/25 focus:border-cyan-300/50"
            />
          </label>

          <button
            type="button"
            onClick={handleGenerate}
            className="flex w-full items-center justify-center gap-2 rounded-sm border border-cyan-300/30 bg-cyan-400/10 py-2.5 text-sm text-cyan-100/90 transition-colors hover:border-cyan-300/55 hover:bg-cyan-400/20"
          >
            {generated ? (
              <Dices size={14} strokeWidth={1.8} />
            ) : (
              <Sparkles size={14} strokeWidth={1.8} />
            )}
            {generated ? '重新随机生成' : '随机生成初始人设'}
          </button>

          {generated && (
            <div className="space-y-3 border-t border-cyan-300/10 pt-3">
              <label className="block">
                <span className="font-mono text-[10px] tracking-[0.14em] text-cyan-200/60">
                  IDENTITY // 身份
                </span>
                <input
                  value={identity}
                  onChange={(event) => setIdentity(event.target.value)}
                  maxLength={40}
                  className="mt-1 w-full rounded-sm border border-cyan-300/20 bg-transparent px-3 py-2 text-sm text-white outline-none focus:border-cyan-300/50"
                />
              </label>

              <label className="block">
                <span className="font-mono text-[10px] tracking-[0.14em] text-cyan-200/60">
                  PERSONA // 公开人设
                </span>
                <input
                  value={persona}
                  onChange={(event) => setPersona(event.target.value)}
                  maxLength={80}
                  className="mt-1 w-full rounded-sm border border-cyan-300/20 bg-transparent px-3 py-2 text-sm text-white outline-none focus:border-cyan-300/50"
                />
              </label>

              <div>
                <span className="font-mono text-[10px] tracking-[0.14em] text-cyan-200/60">
                  HIDDEN TAGS // 隐藏标签
                </span>
                <div className="mt-1 grid grid-cols-3 gap-2">
                  {TAG_FIELDS.map((field) => (
                    <label key={field.key} className="block">
                      <span className={`font-mono text-[9px] tracking-[0.12em] ${field.tone}`}>
                        {field.label}
                      </span>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={Number(tags?.[field.key]) || 0}
                        onChange={(event) => handleTag(field.key, event.target.value)}
                        className="mt-0.5 w-full rounded-sm border border-white/10 bg-transparent px-2 py-1.5 text-sm text-white outline-none focus:border-cyan-300/40"
                      />
                    </label>
                  ))}
                </div>
              </div>

              <p className="font-mono text-[9px] leading-relaxed text-white/30">
                身份与标签来自本地 Mock 词池，仅用于界面展示与本地档案；不会伪造后端数据。
              </p>
            </div>
          )}
        </div>

        {hint && (
          <p className="mt-3 font-mono text-[10px] text-amber-200/65">{hint}</p>
        )}

        <div className="mt-4 flex items-center justify-end gap-2 border-t border-cyan-300/10 pt-3">
          <button
            type="submit"
            disabled={!canSubmit}
            className="rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-4 py-1.5 text-xs font-medium text-cyan-100 transition-colors hover:border-cyan-300/60 hover:bg-cyan-400/20 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {submitting ? '正在接入…' : '完成并进入中枢'}
          </button>
        </div>
      </div>
    </form>
  )
}
