import { intentToPlain, normalizeIntent } from '@mock/chatData'
import { useState } from 'react'
import { useChatStore } from '../stores/useChatStore'

/**
 * 溯源页"我的意图"编辑逻辑：本地草稿状态 + 保存（仅本地）。
 * 与 UI 分离，供 UserIntentPanel 消费。
 *
 * V1 saveAnnotation 已剥离：后端 /api/annotate 路由已归档（history_routes），
 * 用户意图批注只保留在前端 localStorage 中。
 */
export default function useIntentEditor(trace, activeTurnId) {
  const updateUserIntent = useChatStore((s) => s.updateUserIntent)

  const [editing, setEditing] = useState(false)
  const [surface, setSurface] = useState('')
  const [motive, setMotive] = useState('')
  const [inference, setInference] = useState('')

  const displayIntent = intentToPlain(trace?.user_intent) || '（暂无标注）'

  const openEdit = () => {
    const intent = normalizeIntent(trace?.user_intent)
    setSurface(intent.surface)
    setMotive(intent.motive)
    setInference(intent.inference)
    setEditing(true)
  }

  const cancelEdit = () => setEditing(false)

  const saveEdit = async () => {
    if (!activeTurnId) {
      setEditing(false)
      return
    }

    const intent = {
      surface: surface.trim(),
      motive: motive.trim(),
      inference: inference.trim(),
    }

    // V1 saveAnnotation 已剥离：只更新本地 Zustand 状态 + persist 自动落盘。
    updateUserIntent(activeTurnId, intent)
    setEditing(false)
  }

  return {
    displayIntent,
    editing,
    surface,
    motive,
    inference,
    setSurface,
    setMotive,
    setInference,
    openEdit,
    cancelEdit,
    saveEdit,
  }
}
