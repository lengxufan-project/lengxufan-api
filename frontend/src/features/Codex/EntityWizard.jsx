import { X } from 'lucide-react'
import EntityWizardSteps from './EntityWizardSteps'
import {
  WizardConflict,
  WizardError,
  WizardSuggest,
  WizardSuccess,
} from './EntityWizardFeedback'
import useEntityWizard from './hooks/useEntityWizard'

/**
 * 【+新建实体】向导（模块 C）。
 * 后端自动在世界目录生成 .md；400/409 均如实提示。
 * 状态与提交逻辑见 hooks/useEntityWizard.js。
 */
export default function EntityWizard({ onClose, onOpenGraph }) {
  const wizard = useEntityWizard({ onClose, onOpenGraph })
  const {
    step, setStep, submitting, error, conflict, suggest, success,
  } = wizard

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/55 px-4">
      <div className="max-h-[88vh] w-full max-w-md overflow-y-auto rounded-sm border border-cyan-300/20 bg-[#060b12]/95 p-4 backdrop-blur-xl">
        <div className="flex items-start justify-between">
          <div>
            <p className="font-mono text-[8px] tracking-[0.18em] text-cyan-200/45">
              NEW ENTITY // 写入世界目录
            </p>
            <h2 className="mt-0.5 text-base font-medium text-white">新建实体</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="关闭" className="text-white/40 hover:text-white">
            <X size={15} strokeWidth={1.8} />
          </button>
        </div>

        {success ? (
          <WizardSuccess
            success={success}
            onOpenGraph={wizard.openGraph}
            onClose={onClose}
          />
        ) : (
          <>
            <div className="mt-3 flex gap-1">
              {['名称', '分类', '属性'].map((label, index) => (
                <span
                  key={label}
                  className={`flex-1 rounded-sm border px-1.5 py-1 text-center font-mono text-[8px] ${
                    step === index + 1
                      ? 'border-cyan-300/35 text-cyan-100'
                      : 'border-white/[0.06] text-white/30'
                  }`}
                >
                  {index + 1} {label}
                </span>
              ))}
            </div>

            <EntityWizardSteps
              step={step}
              name={wizard.name}
              onName={wizard.setName}
              entityType={wizard.entityType}
              onEntityType={wizard.setEntityType}
              race={wizard.race}
              onRace={wizard.setRace}
              moral={wizard.moral}
              onMoral={wizard.setMoral}
              faction={wizard.faction}
              onFaction={wizard.setFaction}
              resource={wizard.resource}
              onResource={wizard.setResource}
              visual={wizard.visual}
              onVisual={wizard.handleVisual}
            />

            <WizardError error={error} />
            <WizardConflict conflict={conflict} submitting={submitting} onUpdate={wizard.handleUpdate} />
            {suggest && (
              <WizardSuggest
                submitting={submitting}
                onConfirm={() => wizard.submit({ createFaction: true })}
                onCancel={wizard.cancelSuggest}
              />
            )}

            <div className="mt-4 flex items-center justify-between">
              <button type="button" onClick={() => (step === 1 ? onClose?.() : setStep(step - 1))} className="text-[11px] text-white/45 hover:text-white/70">
                {step === 1 ? '取消' : '上一步'}
              </button>
              {step < 3 ? (
                <button type="button" disabled={submitting} onClick={wizard.handleNext} className="rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-4 py-1.5 text-[11px] text-cyan-100 disabled:opacity-40">
                  下一步
                </button>
              ) : (
                <button type="button" onClick={() => wizard.submit()} disabled={submitting} className="rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-4 py-1.5 text-[11px] text-cyan-100 disabled:opacity-40">
                  {submitting ? '写入中…' : '提交到世界目录'}
                </button>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
