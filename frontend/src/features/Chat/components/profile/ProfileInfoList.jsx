/**
 * 人物档案基础信息列表（纯 UI）。
 * items: [{ k: 字段名, v: 展示值 }]
 */
export default function ProfileInfoList({ items }) {
  return (
    <section>
      <h3 className="mb-3 font-mono text-xs tracking-widest text-gray-500">
        [ 基础信息 ]
      </h3>
      <div className="space-y-2.5">
        {items.map((detail) => (
          <div
            key={detail.k}
            className="flex items-start justify-between gap-3 text-sm"
          >
            <span className="shrink-0 text-gray-500">{detail.k}</span>
            <span className="whitespace-pre-wrap text-right text-gray-100">
              {detail.v}
            </span>
          </div>
        ))}
      </div>
    </section>
  )
}
