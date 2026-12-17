/** 理念矩阵的默认维度与纯函数工具。 */

// 维度与选项不再限制为 3/4，可自由添加；真正受限的是“可生成的组合数”。
export const MAX_DIMENSIONS = 100
export const MAX_OPTIONS = 100
export const MAX_CELLS = 24

export const DEFAULT_DIMENSIONS = [
  {
    key: 'dim_1',
    label: '立场',
    options: [
      { value: 'opt_1', label: '秩序' },
      { value: 'opt_2', label: '混沌' },
      { value: 'opt_3', label: '中立' },
    ],
  },
  {
    key: 'dim_2',
    label: '手段',
    options: [
      { value: 'opt_1', label: '强硬' },
      { value: 'opt_2', label: '迂回' },
    ],
  },
]

/** 组合数 = 各维选项数相乘；任何一维为空则视为 0。 */
export function countCells(dimensions) {
  if (!dimensions.length) return 0
  return dimensions.reduce(
    (total, dimension) => total * Math.max(0, dimension.options.length),
    1,
  )
}

/** 键名自动成对且稳定：维度 dim_<n>，选项 opt_<n>。 */
export function normalizeDimensions(dimensions) {
  return dimensions.map((dimension, dimensionIndex) => ({
    key: `dim_${dimensionIndex + 1}`,
    label: dimension.label,
    options: dimension.options.map((option, optionIndex) => ({
      value: `opt_${optionIndex + 1}`,
      label: option.label,
    })),
  }))
}

export function describeOverflow(count) {
  return count > MAX_CELLS ? `共 ${count} 格，超过 ${MAX_CELLS} 格上限` : ''
}
