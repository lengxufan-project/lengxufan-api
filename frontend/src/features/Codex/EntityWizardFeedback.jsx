/** 新建实体向导的反馈面板：错误 / 同名冲突 / 势力逆推建议 / 成功。 */

export function WizardError({ error }) {
  if (!error) return null
  return (
    <p className="mt-3 rounded-sm border border-red-400/30 bg-red-500/5 px-2.5 py-1.5 text-[10px] text-red-200/80">
      {error}
    </p>
  )
}

export function WizardConflict({ conflict, submitting, onUpdate }) {
  if (!conflict) return null
  return (
    <div className="mt-3 rounded-sm border border-amber-300/30 bg-amber-400/5 px-2.5 py-2">
      <p className="text-[10px] text-amber-100/80">同名实体已存在</p>
      {conflict.existing ? (
        <button
          type="button"
          onClick={onUpdate}
          disabled={submitting}
          className="mt-1.5 rounded-sm border border-amber-300/35 px-2 py-[2px] text-[10px] text-amber-100/85 disabled:opacity-40"
        >
          {submitting ? '更新中…' : '改用更新（PUT）'}
        </button>
      ) : (
        <p className="mt-1 font-mono text-[8px] text-white/35">
          当前列表未同步到该条目，请刷新列表后重试。
        </p>
      )}
    </div>
  )
}

export function WizardSuggest({ submitting, onConfirm, onCancel }) {
  return (
    <div className="mt-3 rounded-sm border border-cyan-300/30 bg-cyan-400/5 px-2.5 py-2">
      <p className="text-[10px] text-cyan-100/85">当前无匹配势力，是否创建新势力？</p>
      <div className="mt-1.5 flex gap-1.5">
        <button
          type="button"
          disabled={submitting}
          onClick={onConfirm}
          className="rounded-sm border border-cyan-300/35 bg-cyan-400/10 px-2.5 py-[2px] text-[10px] text-cyan-100 disabled:opacity-40"
        >
          {submitting ? '创建中…' : '创建'}
        </button>
        <button
          type="button"
          disabled={submitting}
          onClick={onCancel}
          className="rounded-sm border border-white/15 px-2.5 py-[2px] text-[10px] text-white/55 disabled:opacity-40"
        >
          取消并清空
        </button>
      </div>
    </div>
  )
}

export function WizardSuccess({ success, onOpenGraph, onClose }) {
  return (
    <div className="mt-4 rounded-sm border border-emerald-300/25 bg-emerald-400/5 px-3 py-2.5">
      <p className="text-[11px] text-emerald-100/85">已写入世界目录</p>
      <p className="mt-1 font-mono text-[9px] text-white/40">
        {success.name} · {success.entityType === 'faction' ? '势力' : '角色'} ·
        已生成 .md
      </p>
      <div className="mt-2 flex items-center gap-2">
        <button
          type="button"
          onClick={onOpenGraph}
          className="rounded-sm border border-emerald-300/35 px-2.5 py-[2px] text-[10px] text-emerald-100/85"
        >
          去看新节点 →
        </button>
        <button
          type="button"
          onClick={onClose}
          className="text-[10px] text-white/45 hover:text-white/70"
        >
          完成
        </button>
      </div>
    </div>
  )
}
