import { useState } from 'react'
import { normalizeIntent } from '@mock/chatData'
import { useChatStore } from '../stores/useChatStore'
import ChatBubble from '../components/chat/ChatBubble'
import IntentField from '../components/common/IntentField'

const turnIndex = (id) => Number(String(id).replace('turn-', '')) || 0

export default function AnnotationView() {
  const annotateMsgId = useChatStore((s) => s.annotateMsgId)
  const activeTurnId = useChatStore((s) => s.activeTurnId)
  const messages = useChatStore((s) => s.messages)
  const traceData = useChatStore((s) => s.traceData)
  const updateUserIntent = useChatStore((s) => s.updateUserIntent)
  const back = useChatStore((s) => s.back)

  const turnId = annotateMsgId || activeTurnId || 'turn-?'
  const turnNo = turnId.replace('turn-', '')

  // 上下文回放：展示到本轮为止的所有历史对话，便于往上翻阅
  const historyMessages = messages.filter(
    (message) => turnIndex(message.turnId) <= turnIndex(turnId),
  )

  const init = normalizeIntent(traceData[turnId]?.user_intent)
  const [surface, setSurface] = useState(init.surface)
  const [motive, setMotive] = useState(init.motive)
  const [inference, setInference] = useState(init.inference)

  const save = async () => {
    const intent = {
      surface: surface.trim(),
      motive: motive.trim(),
      inference: inference.trim(),
    }

    // V1 saveAnnotation 已剥离：只更新本地 Zustand + persist 自动落盘。
    updateUserIntent(turnId, intent)
    back()
  }

  return (
    <section className="flex h-full flex-col">
      {/* 顶栏 */}
      <header className="flex h-16 shrink-0 items-center justify-between border-b border-white/10 px-4">
        <button
          type="button"
          onClick={back}
          className="rounded-md border border-white/10 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-gray-800 hover:text-white"
        >
          ← 取消
        </button>
        <h2 className="font-mono text-sm tracking-widest text-gray-200">
          意图批注 · 第 {turnNo} 轮
        </h2>
        <span className="w-16" />
      </header>

      <div className="flex flex-1 flex-col overflow-y-auto p-4">
        <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col">
          {/* 上半部分：上下文回放（固定高度内可滚动） */}
          <div className="max-h-[30vh] shrink-0 space-y-3 overflow-y-auto rounded-xl border border-white/5 bg-gray-900/30 p-3">
            {historyMessages.length === 0 ? (
              <p className="py-6 text-center text-sm text-gray-500">
                （暂无上下文）
              </p>
            ) : (
              historyMessages.map((message) => (
                <ChatBubble key={message.id} message={message} showMeta />
              ))
            )}
          </div>

          {/* 下半部分：结构化表单 */}
          <div className="mt-6 space-y-4 pb-4">
            <IntentField
              label="[ 表层意图 ]"
              hint="我这句话字面意思是什么。"
              value={surface}
              onChange={setSurface}
              placeholder="写下我这句话的字面意思…"
            />
            <IntentField
              label="[ 深层动机 ]"
              hint="我其实想试探 / 掩饰什么。"
              value={motive}
              onChange={setMotive}
              placeholder="写下我隐藏的真实动机…"
            />
            <IntentField
              label="[ 对AI的推断 ]"
              hint="我从他的回复里看出了什么。"
              value={inference}
              onChange={setInference}
              placeholder="写下我从 AI 回复中读出的信息…"
            />

            <button
              type="button"
              onClick={save}
              className="w-full rounded-xl bg-blue-600 py-3.5 text-base font-medium text-white transition-colors hover:bg-blue-500"
            >
              [ 保存并返回 ]
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
