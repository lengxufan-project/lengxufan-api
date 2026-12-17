import VisualFields from './VisualFields'

export function Field({ label, hint, children }) {
  return (
    <label className="block">
      <span className="font-mono text-[9px] tracking-[0.12em] text-cyan-200/55">
        {label}
      </span>
      {children}
      {hint && (
        <span className="mt-1 block font-mono text-[8px] leading-relaxed text-white/30">
          {hint}
        </span>
      )}
    </label>
  )
}

const inputClass =
  'mt-1 w-full rounded-sm border border-cyan-300/20 bg-transparent px-2.5 py-1.5 text-sm text-white outline-none focus:border-cyan-300/50'

/** 向导三步表单内容（纯展示，状态由 EntityWizard 持有）。 */
export default function EntityWizardSteps({
  step,
  name,
  onName,
  entityType,
  onEntityType,
  race,
  onRace,
  moral,
  onMoral,
  faction,
  onFaction,
  resource,
  onResource,
  visual,
  onVisual,
}) {
  return (
    <div className="mt-3 space-y-3">
      {step === 1 && (
        <Field label="名称（必填，1–40 字）">
          <input
            autoFocus
            value={name}
            onChange={(event) => onName(event.target.value)}
            maxLength={40}
            className={inputClass}
          />
        </Field>
      )}

      {step === 2 && (
        <>
          <Field label="分类">
            <div className="mt-1 flex gap-2">
              {[
                { id: 'character', label: '角色' },
                { id: 'faction', label: '势力' },
              ].map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => onEntityType(option.id)}
                  className={`flex-1 rounded-sm border px-2 py-1.5 text-xs ${
                    entityType === option.id
                      ? 'border-cyan-300/40 bg-cyan-400/10 text-cyan-100'
                      : 'border-white/10 text-white/45'
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </Field>
          {entityType === 'faction' && (
            <p className="font-mono text-[8px] leading-relaxed text-amber-200/55">
              势力类型后端可能返回 400（尚未接入）；失败会如实提示，不会假装成功。
            </p>
          )}
        </>
      )}

      {step === 3 && (
        <>
          <Field label="种族">
            <input
              value={race}
              onChange={(event) => onRace(event.target.value)}
              maxLength={40}
              className={inputClass}
            />
          </Field>
          <Field
            label={`道德光谱（-100..100）${moral === '' ? '' : ` · ${moral}`}`}
          >
            <input
              type="range"
              min="-100"
              max="100"
              value={moral || 0}
              onChange={(event) => onMoral(event.target.value)}
              className="mt-2 w-full accent-cyan-400"
            />
          </Field>
          <Field label="隶属势力">
            <input
              value={faction}
              onChange={(event) => onFaction(event.target.value)}
              maxLength={40}
              className={inputClass}
            />
          </Field>
          <Field label="资源点">
            <input
              type="number"
              min="0"
              value={resource}
              onChange={(event) => onResource(event.target.value)}
              className={inputClass}
            />
          </Field>
          <VisualFields values={visual} onChange={onVisual} />
          <p className="font-mono text-[8px] leading-relaxed text-white/30">
            字段名 race / moral_spectrum / faction / resource_point 与 workbench
            解析器一致；提交后由后端写入世界目录并生成 .md。
          </p>
        </>
      )}
    </div>
  )
}
