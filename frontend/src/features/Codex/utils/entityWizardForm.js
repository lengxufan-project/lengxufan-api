/** 新建实体表单的纯校验 / 组装逻辑。 */

const INVALID_NAME = /[/\\:*?"<>|]/

export function validateName(name) {
  const trimmed = String(name || '').trim()
  if (!trimmed) return '名称必填'
  if (trimmed.length > 40) return '名称最多 40 字'
  if (INVALID_NAME.test(trimmed)) return '名称不能包含 / \\ : * ? " < > | 等字符'
  return ''
}

/** 字段名与 workbench 解析器一致：race / moral_spectrum / faction / resource_point。 */
export function buildAttributes({ race, moral, faction, resource, scenery, clothing, item }) {
  const attrs = {}
  const singleLine = (value) => String(value ?? '').replace(/\r?\n/g, ' ').trim()
  if (String(race).trim()) attrs.race = String(race).trim()
  if (moral !== '') {
    attrs.moral_spectrum = Math.max(-100, Math.min(100, Number(moral)))
  }
  if (String(faction).trim()) attrs.faction = String(faction).trim()
  if (resource !== '') attrs.resource_point = Math.max(0, Number(resource))
  if (singleLine(scenery)) attrs.scenery_description = singleLine(scenery)
  if (singleLine(clothing)) attrs.clothing_description = singleLine(clothing)
  if (singleLine(item)) attrs.item_description = singleLine(item)
  return attrs
}
