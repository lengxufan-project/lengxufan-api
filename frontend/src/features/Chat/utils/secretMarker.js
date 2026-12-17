/** 后端秘密硬拦截在回复中留下的占位文本。 */
export const SECRET_PLACEHOLDER = '【该信息已加密】'

/**
 * 判断一条 AI 回复是否发生过秘密拦截。
 *
 * 依据两项：
 *   - 本轮 v2 记录 secrets.guardTriggered === true；
 *   - 回复文本含占位符（保留原文，不替换）。
 * 任一命中即高亮，宁可为占位文本加角标，也不假装“未拦截”。
 */
export function isEncryptedReply(text, record) {
  if (record?.secrets?.guardTriggered === true) return true
  return String(text ?? '').includes(SECRET_PLACEHOLDER)
}
