/**
 * “本轮可播放打字机”标记：模块级、非持久化。
 * 只有新到且请求成功的 AI 回复会写入；历史消息 / 刷新恢复 / 失败降级都不写。
 *
 * 仅记录最近一条待播放消息的 id：同一时刻只有最新 AI 气泡会播放，
 * 单值即可，且内存恒定。查询必须是非破坏性的——React StrictMode
 * 会二次执行 useState 初始化，破坏性消费会让开发环境直接失去动画。
 */
let pendingId = null

export function markTypewriter(id) {
  if (id) pendingId = id
}

export function isTypewriterPending(id) {
  return Boolean(id) && id === pendingId
}

/** 气泡卸载（切换视图 / 列表重挂）时清除，回来后直接整段显示。 */
export function clearTypewriter(id) {
  if (id === pendingId) pendingId = null
}
