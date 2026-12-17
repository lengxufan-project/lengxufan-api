/**
 * 意图标注输入框：批注页与溯源页编辑态共用。
 */
export default function IntentField({
  label,
  hint,
  value,
  onChange,
  placeholder,
  rows = 4,
  labelClassName = 'text-sm tracking-widest text-gray-200',
}) {
  return (
    <div>
      <label
        className={`mb-1.5 block font-mono ${labelClassName}`}
      >
        {label}
      </label>
      <textarea
        value={value}
        onChange={(event) => onChange(event.target.value)}
        rows={rows}
        placeholder={placeholder}
        className="w-full resize-y whitespace-pre-wrap rounded-lg border border-white/10 bg-[#0a0c10] p-3 text-sm leading-relaxed text-gray-100 outline-none transition-colors focus:border-blue-500"
      />
      <p className="mt-1 text-xs text-gray-500">{hint}</p>
    </div>
  )
}
