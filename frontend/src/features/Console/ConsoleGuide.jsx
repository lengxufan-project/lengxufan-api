const STEPS = [
  {
    title: '① 选维度',
    body: '右栏「维度编辑器」里增删维度与选项，然后点上方「生成矩阵」。',
  },
  {
    title: '② 交叉生成 / 批量',
    body: '点「生成矩阵」后，单格点开选「角色 / 势力」→「确认生成并写入」（预览用「预览模式」+「生成预览」）。多格则在下方「生成预览」里勾选，点「批量生成（N）」；生成中可「中止」。组合总数超过 24 会禁用「生成矩阵」。',
  },
  {
    title: '③ 写入到哪里',
    body: '写入成功后实体由后端落盘；若返回 parent_hint（如 [走私]），前端会自动建同名文件夹并移动 md 归档。',
  },
  {
    title: '④ 一键归位到左栏树',
    body: '点左栏顶部「刷新」→ 展开「世界树」即可看到新 md。把文件拖到目标分类即可归档；也可以右键分类选「新建角色 MD（此处）」直接建在该目录。',
  },
  {
    title: '⑤ 在树里查看',
    body: '点树里的文件，中栏显示正文；正文中的 [[实体名]] 可点击跳转，底部「反向链接」列出引用它的文档。',
  },
  {
    title: '穿搭组合器',
    body: '点右栏顶部「穿搭组合器」，四组标签多选后点「推演生成」；「重掷」会生成新版本，不覆盖旧结果。',
  },
]

/** 右栏操作指南：只写按钮级步骤，不给空泛描述。 */
export default function ConsoleGuide() {
  return (
    <div className="shrink-0 border-b border-white/[0.06] bg-cyan-400/[0.02] px-3 py-2">
      <p className="font-mono text-[8px] tracking-[0.16em] text-cyan-200/40">
        GUIDE // 如何从维度走到左栏树
      </p>
      <div className="mt-1.5 max-h-52 space-y-1.5 overflow-y-auto pr-1">
        {STEPS.map((step) => (
          <div key={step.title}>
            <p className="text-[10px] text-white/70">{step.title}</p>
            <p className="text-[9px] leading-relaxed text-white/40">{step.body}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
