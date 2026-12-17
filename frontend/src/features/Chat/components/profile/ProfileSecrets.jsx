/**
 * 人物档案隐藏设定：红框秘密列表（纯 UI）。
 * secrets: [{ k: 标签, v: 内容 }]
 */
export default function ProfileSecrets({ secrets }) {
  return (
    <section>
      <h3 className="mb-3 font-mono text-xs tracking-widest text-rose-400">
        [ 隐藏设定 ]
      </h3>
      <div className="space-y-2">
        {secrets.map((secret, index) => (
          <div
            key={`${secret.k}-${index}`}
            className="flex items-start justify-between gap-3 rounded-lg border border-rose-900/60 bg-rose-950/20 px-3 py-2 text-sm"
          >
            <span className="shrink-0 text-rose-300/80">{secret.k}</span>
            <span className="whitespace-pre-wrap text-right text-rose-100">
              {secret.v}
            </span>
          </div>
        ))}
      </div>
    </section>
  )
}
