/**
 * 底部固定输入框（纯 UI）。
 * Enter 触发发送；输入值由 ChatView 通过 useChatSender 管理。
 * “紧急脱离”已移动到 BattleHUD 底部，避免同一视图出现两个重复入口。
 */
export default function ChatInput({ value, onChange, onSend }) {
  return (
    <footer className="shrink-0 border-t border-cyan-300/10 bg-white/[0.012] p-3 backdrop-blur-sm">
      <div className="flex items-center gap-2 rounded-full border border-cyan-300/15 bg-[#070d16]/80 px-4 py-2">
        <span
          aria-hidden
          className="h-1.5 w-1.5 shrink-0 rounded-full bg-cyan-300/60 shadow-[0_0_7px_rgba(125,232,255,0.6)]"
        />
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') onSend()
          }}
          placeholder="输入消息..."
          className="flex-1 bg-transparent text-sm text-white outline-none placeholder:text-gray-500"
        />
        <button
          type="button"
          onClick={onSend}
          className="rounded-full bg-blue-600 px-5 py-1.5 text-sm font-medium text-white transition-colors hover:bg-blue-500"
        >
          发送
        </button>
      </div>
    </footer>
  )
}
