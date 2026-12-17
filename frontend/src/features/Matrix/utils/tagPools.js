/** 穿搭式组合器的标签池与纯函数。标签池写死在配置里，用户可追加 / 删除自定义项。 */

export const TAG_GROUPS = [
  {
    key: 'bio',
    label: '生物底层',
    options: ['人类', '妖族', '人鱼族', '赛博改造体'],
  },
  {
    key: 'social',
    label: '社会形态',
    options: ['霸权', '血缘', '地缘', '契约', '信仰'],
  },
  {
    key: 'scale',
    label: '规模',
    options: ['城邦', '跨国', '部落', '隐秘组织'],
  },
  {
    key: 'moral',
    label: '道德与合法性',
    options: ['高道德·非法', '低道德·合法', '中立'],
  },
]

export const EMPTY_SELECTION = {
  bio: [],
  social: [],
  scale: [],
  moral: [],
}

export function optionsOf(group, custom) {
  const extras = custom?.[group.key] || []
  return [...group.options, ...extras]
}

export function selectedTotal(selection) {
  return TAG_GROUPS.reduce(
    (total, group) => total + (selection[group.key]?.length || 0),
    0,
  )
}

export function summaryOf(selection) {
  const parts = TAG_GROUPS.flatMap((group) => selection[group.key] || [])
  return parts.join(' + ')
}

/** 只把有勾选的组作为维度；多选会在该维度产生交叉组合。 */
export function buildDimensions(selection) {
  return TAG_GROUPS.map((group) => ({
    label: group.label,
    options: (selection[group.key] || []).map((value) => ({
      value,
      label: value,
    })),
  })).filter((dimension) => dimension.options.length > 0)
}

export function readCustomOptions() {
  try {
    const raw = window.localStorage.getItem('tag-composer::custom')
    const parsed = raw ? JSON.parse(raw) : {}
    return typeof parsed === 'object' && parsed ? parsed : {}
  } catch {
    return {}
  }
}

export function writeCustomOptions(custom) {
  try {
    window.localStorage.setItem('tag-composer::custom', JSON.stringify(custom))
  } catch {
    // 仅丢失自定义标签，不影响组合
  }
}
