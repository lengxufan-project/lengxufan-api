/** 视角分级：user 模式下未解锁条目只做视觉标记，不构成安全边界。 */
export function isEntryLocked(entity, role, unlocked = []) {
  if (role !== 'user') return false
  const attrs = entity?.public_attributes || {}
  if (attrs.locked === true || attrs.hidden === true) return true
  if (Array.isArray(unlocked) && unlocked.length > 0) {
    return !unlocked.includes(entity?.entity_id)
  }
  return false
}
