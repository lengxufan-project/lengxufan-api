import { useState } from 'react'
import { ChevronDown, ChevronUp, Loader2, Wand2 } from 'lucide-react'
import { createEntity } from '@/api/codexApi'
import { decomposeConcept } from '@/api/worldConsoleApi'
import { createWorldDir, moveWorldNode } from '@/api/worldTreeApi'
import { useTreeStore } from '@/features/Tree/stores/useTreeStore'

const TYPE_LABEL = { character: '角色', faction: '势力', location: '地点', item: '物品' }

function textOf(value) {
  if (value == null) return ''
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return value.map((item) => textOf(item)).filter(Boolean).join('、')
  if (typeof value === 'object') return textOf(value.label || value.name || value.title || JSON.stringify(value))
  return String(value)
}

function normalizeSuggestion(item) {
  if (typeof item === 'string') return { name: item, type: 'character', folder: '' }
  return {
    name: item?.name || item?.title || '',
    type: item?.type || item?.entity_type || 'character',
    folder: item?.folder || item?.folder_hint || item?.parent_hint || '',
  }
}

const BLOCKS = [
  ['definition', '定义'],
  ['legal_categories', '法律分类'],
  ['priority', '轻重缓急'],
  ['organization_logic', '组织咬合逻辑'],
]

/**
 * 宏观词汇解构：输入词 → POST /api/world/decompose。
 * 后端未就绪时只显示状态，不用前端假数据；确认骨架走既有实体创建 + mkdir/move。
 */
export default function MacroDecomposePanel({ onRefresh }) {
  const root = useTreeStore((state) => state.root)
  const [open, setOpen] = useState(false)
  const [word, setWord] = useState('')
  const [state, setState] = useState({ status: 'idle', data: null, error: null })
  const [checked, setChecked] = useState([])
  const [target, setTarget] = useState('')
  const [running, setRunning] = useState(0)
  const [failures, setFailures] = useState([])

  const dirs = (root?.children || []).filter((node) => node.type === 'dir')
  const suggestions = (state.data?.suggested_entities || state.data?.suggestedEntities || state.data?.entities || [])
    .map(normalizeSuggestion)
    .filter((item) => item.name)

  const runDecompose = async () => {
    if (!word.trim()) return
    setState({ status: 'loading', data: null, error: null })
    setChecked([])
    setFailures([])
    const result = await decomposeConcept(word.trim())
    if (!result.ok) {
      setState({
        status: 'error',
        data: null,
        error: result.notReady
          ? '后端未就绪：/api/world/decompose 尚未注册（404/405）'
          : result.error || `HTTP ${result.status}`,
      })
      return
    }
    setState({ status: 'ready', data: result.data || {}, error: null })
  }

  const toggle = (name) => {
    setChecked((previous) =>
      previous.includes(name) ? previous.filter((item) => item !== name) : [...previous, name],
    )
  }

  const createSkeleton = async () => {
    if (!checked.length) return
    setFailures([])
    setRunning(0)
    const targetDir = target
    if (targetDir) await createWorldDir(targetDir)
    const rows = suggestions.filter((item) => checked.includes(item.name))
    const failed = []
    for (let index = 0; index < rows.length; index += 1) {
      const row = rows[index]
      setRunning(index + 1)
      const entityType = row.type === 'faction' ? 'faction' : 'character'
      const created = await createEntity({ name: row.name, entityType })
      if (!created.ok) {
        failed.push(`${row.name}：${created.error || `HTTP ${created.status}`}`)
        continue
      }
      const entity = created.data?.entity || created.data?.item || created.data
      const markdownPath = entity?.markdown_path || created.data?.markdown_path
      if (markdownPath) {
        const moved = await moveWorldNode(markdownPath, targetDir || row.folder)
        if (!moved.ok) failed.push(`${row.name}：移动失败 ${moved.error || moved.status}`)
      }
    }
    setFailures(failed)
    setRunning(0)
    onRefresh?.()
  }

  return (
    <section className="shrink-0 border-b border-white/[0.06]">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center gap-1.5 px-3 py-2 text-left"
      >
        <Wand2 size={11} strokeWidth={1.8} className="text-violet-200/60" />
        <span className="font-mono text-[9px] tracking-[0.16em] text-white/40">MACRO DECOMPOSE</span>
        <span className="ml-auto text-white/25">
          {open ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
        </span>
      </button>

      {open && (
        <div className="space-y-2 px-3 pb-3">
          <div className="flex items-center gap-1.5">
            <input
              value={word}
              onChange={(event) => setWord(event.target.value)}
              placeholder="输入一个宏观词，如 犯罪"
              className="min-w-0 flex-1 rounded-sm border border-white/10 bg-transparent px-2 py-1 text-[11px] text-white/80 placeholder:text-white/25 focus:border-violet-300/40 focus:outline-none"
            />
            <button
              type="button"
              disabled={!word.trim() || state.status === 'loading'}
              onClick={runDecompose}
              className="inline-flex items-center gap-1 rounded-sm border border-violet-300/30 px-2 py-[3px] text-[10px] text-violet-100/85 disabled:opacity-40"
            >
              {state.status === 'loading' ? (
                <Loader2 size={10} strokeWidth={1.8} className="animate-spin" />
              ) : null}
              解构
            </button>
          </div>

          {state.status === 'error' && (
            <p className="rounded-sm border border-amber-300/25 px-2 py-1 text-[9px] leading-relaxed text-amber-100/70">
              {state.error}
            </p>
          )}

          {state.status === 'ready' && (
            <div className="max-h-64 space-y-2 overflow-y-auto">
              {BLOCKS.map(([key, label]) => {
                const value = textOf(state.data?.[key])
                if (!value) return null
                return (
                  <div key={key}>
                    <p className="font-mono text-[8px] tracking-[0.14em] text-white/25">{label}</p>
                    <p className="text-[10px] leading-relaxed text-white/55">{value}</p>
                  </div>
                )
              })}
              {suggestions.length === 0 && (
                <p className="text-[10px] text-white/30">后端未返回建议实体列表。</p>
              )}
              {suggestions.length > 0 && (
                <div>
                  <p className="font-mono text-[8px] tracking-[0.14em] text-white/25">
                    建议实体 · 勾选后创建骨架
                  </p>
                  <div className="mt-1 space-y-0.5">
                    {suggestions.map((item) => (
                      <label key={item.name} className="flex cursor-pointer items-center gap-1.5 text-[10px] text-white/60">
                        <input
                          type="checkbox"
                          checked={checked.includes(item.name)}
                          onChange={() => toggle(item.name)}
                          className="h-3 w-3 accent-violet-400"
                        />
                        <span className="min-w-0 flex-1 truncate">{item.name}</span>
                        <span className="shrink-0 font-mono text-[8px] text-white/25">
                          {TYPE_LABEL[item.type] || item.type}
                          {item.folder ? ` · ${item.folder}` : ''}
                        </span>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              {suggestions.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <select
                    value={target}
                    onChange={(event) => setTarget(event.target.value)}
                    className="rounded-sm border border-white/10 bg-transparent px-2 py-[3px] text-[10px] text-white/60 focus:outline-none"
                  >
                    <option value="">根目录</option>
                    {dirs.map((node) => (
                      <option key={node.path} value={node.path}>
                        {node.name}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={!checked.length}
                    onClick={createSkeleton}
                    className="rounded-sm border border-violet-300/30 bg-violet-400/10 px-2 py-[3px] text-[10px] text-violet-100/85 disabled:opacity-40"
                  >
                    {running > 0 ? `创建中 ${running}/${checked.length}` : '确认生成骨架'}
                  </button>
                  {dirs.length === 0 && (
                    <span className="font-mono text-[8px] text-white/25">先在左栏新建分类</span>
                  )}
                </div>
              )}

              {failures.length > 0 && (
                <ul className="space-y-0.5 rounded-sm border border-red-400/20 px-2 py-1">
                  {failures.map((item) => (
                    <li key={item} className="text-[9px] text-red-200/70">{item}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
