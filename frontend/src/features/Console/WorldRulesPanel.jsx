import { Lock } from 'lucide-react'

/** 世界规则 Tab：锁定模块在这里集中登记，不再出现在中枢轨道与主页。 */
const WORLD_RULES = [
  {
    id: 'psychic',
    name: '异能者秘境',
    desc: '灵气复苏后的异能觉醒与秘境探索',
    hint: '当前世界尚未开启灵气复苏',
  },
  {
    id: 'cultivation',
    name: '修仙系统',
    desc: '道统、境界与宗门关系的推演',
    hint: '当前世界尚未开启灵气复苏',
  },
]

export default function WorldRulesPanel() {
  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-3 py-2">
      <p className="font-mono text-[8px] leading-relaxed tracking-[0.14em] text-white/25">
        RULES // 世界规则
      </p>
      <p className="mt-1 text-[10px] leading-relaxed text-white/35">
        以下模块随世界规则解锁，不属于当前可进入的入口。
      </p>

      <div className="mt-3 space-y-2">
        {WORLD_RULES.map((rule) => (
          <div
            key={rule.id}
            className="rounded-sm border border-amber-300/15 bg-amber-400/[0.03] px-2.5 py-2"
          >
            <div className="flex items-center gap-1.5">
              <Lock size={10} strokeWidth={1.8} className="text-amber-300/55" />
              <p className="text-[11px] text-white/65">{rule.name}</p>
              <span className="ml-auto rounded-sm border border-amber-300/30 px-1 py-[1px] font-mono text-[7px] text-amber-200/70">
                未解锁
              </span>
            </div>
            <p className="mt-1 text-[9px] leading-relaxed text-white/35">{rule.desc}</p>
            <p className="mt-0.5 font-mono text-[8px] text-amber-200/45">{rule.hint}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
