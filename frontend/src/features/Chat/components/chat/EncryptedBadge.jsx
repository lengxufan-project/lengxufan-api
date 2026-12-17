import { Lock } from 'lucide-react'

/** 秘密拦截角标：只提示“发生过拦截”，不替换也不解释占位文本。 */
export default function EncryptedBadge() {
  return (
    <span className="mb-1 inline-flex items-center gap-1 rounded-sm border border-red-400/40 bg-red-500/10 px-1.5 py-[1px] font-mono text-[9px] tracking-[0.08em] text-red-200/85">
      <Lock size={8} strokeWidth={1.9} />
      内容已加密
    </span>
  )
}
