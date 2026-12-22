# WORKBENCH_ARCH · Markdown 工作台当前状态

> 当前状态：独立工作台源码存在；不是 Flask V2 主应用页面，也不是 8 人世界运行时。原始长设计稿保存在 `docs/_legacy/WORKBENCH_ARCH_DESIGN.md`。

## 1. 定位

`workbench/` 是独立的 Markdown 文档与关系图工作台。它围绕本地目录挂载、Markdown 解析、编辑、同步、IndexedDB 缓存和关系图组织代码，与 Flask 的实体/事件/认知/记忆四域不是同一进程或同一权威存储。

## 2. 当前技术栈

根据 `workbench/package.json`：

- React 19、TypeScript、Vite 8
- `markdown-it` + `yaml`：Markdown/frontmatter 处理
- `idb`：IndexedDB
- `@xyflow/react`：关系图
- `tsx`：smoke 脚本运行

另有 `workbench/src-tauri/` Rust/Tauri 源码，包含文档、库、路径与 watch 相关模块；本次未构建或运行桌面壳。

## 3. 源码分层

| 路径 | 当前职责 |
|---|---|
| `src/App.tsx`、`main.tsx` | 工作台界面入口 |
| `src/hooks/` | workspace、mount source 和 workbench 状态组织 |
| `src/fs/` | 浏览器文件系统访问、能力检测、回退和文本编码 |
| `src/parser/` | Markdown/frontmatter/扩展块/关系解析、锚点、worker 和渲染 |
| `src/storage/` | IndexedDB、同步应用、repository 和关系解析 |
| `src/services/` | 挂载、FSA/快照同步、写回、记录与关系构建 |
| `src/domain/` | 领域类型、同步契约与能力定义 |
| `src/ui/editor/` | 阅读、源码、数据、扩展编辑和 diff 视图 |
| `src/ui/graph/` | 图布局、节点/边、冲突信号与检查器 |
| `src-tauri/` | 桌面文档、路径、库和监听能力源码 |

## 4. 可用脚本

```powershell
cd workbench
npm install
npm run typecheck
npm run build
npm run smoke
```

这些是 package.json 中已声明的脚本，不是本次已执行结果。本次文档整理未运行 workbench 安装、typecheck、build、smoke 或 Tauri 构建；其通过状态标为**待核实**。

## 5. 与 Flask V2 的边界

| 问题 | 当前回答 |
|---|---|
| workbench 是否就是当前角色聊天前端 | 否 |
| 是否可直接替代 `/api/v2/state` | 否 |
| IndexedDB 是否是 Flask 世界权威 | 否，是工作台本地缓存/镜像 |
| 挂载 V2 world 目录后是否自动同步所有 JSON/JSONL | 不能这样推断；它主要处理 Markdown 文档 |
| 修改 Markdown 是否等于已调用后端同步 API | 不一定；必须区分浏览器/桌面写回与 Flask 世界档案服务 |
| 后端 694 项测试是否覆盖 workbench | 不覆盖 |

若要让两者协作，必须显式定义：同一目录的挂载方式、frontmatter 字段映射、写回冲突、后端 rescan/sync 时机、关系解析差异和备份策略。不能仅凭两边都使用 Markdown 就宣称闭环。

## 6. 后续验证清单

1. 执行 typecheck、build、smoke 并记录真实结果。
2. 在浏览器验证目录挂载、解析、编辑、写回和重载后的 IndexedDB 状态。
3. 在临时 Markdown 世界目录验证与 Flask `/world/tree`、`/world/rescan`、`/world/sync` 的协作，不使用正式数据。
4. 验证 frontmatter、关系扩展块和锚点在两边解析的差异。
5. 单独构建 Tauri 桌面壳并验证 watch；未执行前保持待核实。

架构设计背景见 `_legacy/WORKBENCH_ARCH_DESIGN.md`；当前代码状态以本简报和源码为准。
