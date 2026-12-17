import IntentField from '../common/IntentField'

/**
 * 溯源页右侧：我的意图展示 / 编辑表单 + 修改按钮（纯 UI）。
 * 所有草稿状态与保存请求由 useIntentEditor 提供。
 */
export default function UserIntentPanel({ editor }) {
  const {
    displayIntent,
    editing,
    saving,
    surface,
    motive,
    inference,
    setSurface,
    setMotive,
    setInference,
    openEdit,
    cancelEdit,
    saveEdit,
  } = editor

  return (
    <div className="rounded-xl border border-white/10 bg-blue-950/30 p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-mono text-sm tracking-widest text-gray-200">
          [ 我的意图与标注 ]
        </h3>
        {!editing && (
          <button
            type="button"
            onClick={openEdit}
            className="rounded-md border border-white/10 px-2.5 py-1 font-mono text-xs text-gray-300 transition-colors hover:bg-gray-800 hover:text-white"
          >
            [修改]
          </button>
        )}
      </div>

      <div className="flex-1">
        {editing ? (
          <div className="space-y-3">
            <IntentField
              label="[ 表层意图 ]"
              hint="我这句话字面意思是什么。"
              value={surface}
              onChange={setSurface}
              rows={3}
              placeholder="我这句话字面意思是什么。"
              labelClassName="text-xs tracking-widest text-gray-400"
            />
            <IntentField
              label="[ 深层动机 ]"
              hint="我其实想试探 / 掩饰什么。"
              value={motive}
              onChange={setMotive}
              rows={3}
              placeholder="我其实想试探 / 掩饰什么。"
              labelClassName="text-xs tracking-widest text-gray-400"
            />
            <IntentField
              label="[ 对AI的推断 ]"
              hint="我从他的回复里看出了什么。"
              value={inference}
              onChange={setInference}
              rows={3}
              placeholder="我从他的回复里看出了什么。"
              labelClassName="text-xs tracking-widest text-gray-400"
            />
          </div>
        ) : (
          <div className="rounded-lg border border-white/10 bg-[#0a0c10] px-3 py-3">
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-gray-200">
              {displayIntent}
            </p>
          </div>
        )}
      </div>

      {editing && (
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            onClick={saveEdit}
            disabled={saving}
            className="rounded-md bg-accent-blue px-3 py-1.5 text-sm text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? '保存中…' : '保存'}
          </button>
          <button
            type="button"
            onClick={cancelEdit}
            className="rounded-md border border-white/10 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-gray-800"
          >
            取消
          </button>
        </div>
      )}
    </div>
  )
}
