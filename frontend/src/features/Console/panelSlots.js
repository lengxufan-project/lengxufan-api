/**
 * 右侧操作面板注册表。
 *
 * 约定：每个插槽只声明 `{ id, title, component }` 与可选的
 * `when(context)` / `props(context)`；`ConsoleRightPane` 按数组顺序渲染。
 * 以后新增「修仙模块」「异能模块」只需新增组件并在模块初始化时调用
 * `registerPanelSlot({ id, title, component, ... })`，不改主视图代码。
 */

import MatrixWorkbench from '@/features/Matrix/MatrixWorkbench'
import ConsoleInjectPanel from './ConsoleInjectPanel'
import MacroDecomposePanel from './MacroDecomposePanel'

const DEFAULT_SLOTS = [
  {
    id: 'inject',
    title: '双链注入',
    component: ConsoleInjectPanel,
    when: (context) => Boolean(context?.entity),
    props: (context) => ({
      entity: context.entity,
      resolveWikiLink: context.resolveWikiLink,
      onRefresh: context.onRefresh,
    }),
  },
  {
    id: 'matrix',
    title: '理念矩阵',
    component: MatrixWorkbench,
    props: (context) => ({ embedded: true, onOpenGraph: context.onOpenGraph }),
  },
  {
    id: 'decompose',
    title: '宏观解构',
    component: MacroDecomposePanel,
    props: (context) => ({ onRefresh: context.onRefresh }),
  },
]

let extraSlots = []

export const PANEL_SLOTS = DEFAULT_SLOTS

/** 追加一个操作面板插槽；id 重复或缺少 component 时直接忽略。 */
export function registerPanelSlot(slot) {
  if (!slot?.id || !slot?.component) return
  const exists = [...DEFAULT_SLOTS, ...extraSlots].some((item) => item.id === slot.id)
  if (exists) return
  extraSlots = [...extraSlots, slot]
}

/** 当前上下文可用的插槽列表（含解析后的 props）。 */
export function listPanelSlots(context = {}) {
  return [...DEFAULT_SLOTS, ...extraSlots]
    .filter((slot) => slot.component)
    .filter((slot) => (slot.when ? slot.when(context) : true))
    .map((slot) => ({
      id: slot.id,
      title: slot.title,
      component: slot.component,
      resolvedProps: slot.props ? slot.props(context) : {},
    }))
}
