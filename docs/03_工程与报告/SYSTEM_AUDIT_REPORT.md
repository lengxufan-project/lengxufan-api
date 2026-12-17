# 全仓系统审计报告（只读）

- 范围：`frontend/`、`workbench/`、`workbench/src-tauri/`、`backend/`、`data/mock/`、`docs/`
- 方法：静态阅读 + 全仓符号检索 + `git status` / 目录清单；**未修改任何代码或数据文件，未运行 npm install / build / dev / 测试**
- 三态口径：**不存在** = 文件/字段/组件没有；**存在但未接线** = 代码在但无调用方/无消费者/数据源为 mock；**存在且可用** = 有调用链与可验证落点
- 日期：2026-11-05

---

## 0. 结论先行

1. **两套前端是两条互不重叠的产品线**。`frontend/` 是唯一接通聊天与 Flask 的用户侧主线（`frontend/src/api/v2ChatApi.js:4`）；`workbench/` 是本地 Markdown 数据工具线（IndexedDB + 关系图，`workbench/src/storage/db.ts:41`），没有聊天、没有任何后端请求（`workbench/src` 全仓检索 `fetch(` / `/api/` 0 命中）。不存在“一个主入口统管两套”的实现。
2. **目标闭环断在 4 处**：workbench → 后端无数据桥；后端角色 → 前端聊天未接线（聊天写死 `lengxufan`）；v2 回复 → 24 容器无适配器（容器仍读 v1 `/api/state`）；500 文件规模与静默监听未验证/未接线。
3. **后端 v2 是“叙事内核”，不是世界引擎**：entities/cognition/events/memory 四域有具体结构与持久化、有 `handle_chat` 编排，但**没有任何 HTTP 读接口**；场景只有时钟，`mainline_thread` 从未赋值，能力档位完全缺失，常识检索不存在。
4. **24 容器与 HSC-12 被混为一谈**：24 容器定义在 `data/mock/chatData.js:1-52`；HSC-12（L0–L12 共 13 档）在 `data/mock/hscData.js:12-96, 137`。两者都不在后端。
5. **AI 模型真实接入**：`/api/v2/chat` 默认走 LLM（`backend/routes/chat_v2_routes.py:42`），本机 `.env` 中 Alibaba/GLM/DeepSeek/SiliconFlow Key 均已设置；失败时有三层兜底。

---

## 一、前端骨架与视图基建

### 1.1 路由切换与动画

| 判断 | 三态 | 证据 |
|---|---|---|
| `frontend/` 使用 `AnimatePresence mode="wait"` 串行切换舞台 | **存在且可用** | `frontend/src/App.jsx:2` 引入；`:21` `<AnimatePresence mode="wait">`；`:22/26/35/51/64` 五个舞台 `intro/hub/terminal_select/chat/cognition` |
| 动画方式为 **opacity + scale**（terminal_select 1.02→1、chat 1.03→1、cognition 仅 opacity），退场只做 opacity | **存在且可用** | `frontend/src/App.jsx:38-40`、`:54-56`、`:67-69` |
| `workbench/` 使用 `AnimatePresence` | **不存在** | 全仓 `AnimatePresence` 仅命中 `frontend/src` 4 个文件；`workbench/src` 0 命中 |
| `workbench/` 视图切换为条件渲染，无过渡动画 | **存在但无动画** | `workbench/src/App.tsx:129-136`（graph）、`:137-146`（editor）直接按 `view` 布尔渲染 |

结论：两套前端的动画基建不在同一水平。`workbench` 没有进入/退场过渡，只有 CSS 层面的面板样式。

### 1.2 `useUserStore.js`（Zustand）

| 判断 | 三态 | 证据 |
|---|---|---|
| `useUserStore.js` 文件及其 store | **不存在** | 全仓检索 `UserStore|userStore|useUser` **0 命中** |
| 实际存在的 store：`useSystemStore`（`auxiliaryEnabled` 等系统开关） | **存在且可用** | `frontend/src/store/useSystemStore.js` |
| `useChatStore`（消息、`currentView`、`traceData`、`activeTurnId` 等） | **存在且可用** | `frontend/src/features/Chat/stores/useChatStore.js`；消费者 `frontend/src/features/Chat/ChatDashboard.jsx:3,12-15` |
| `useV2ChatStore`（v2 洞察数据） | **存在且可用**，但仅服务洞察面板 | `frontend/src/features/Chat/components/insight/SystemInsightPanel.jsx:23-26` 明确“只读消费 useV2ChatStore”；挂载点 `frontend/src/features/Chat/views/ChatView.jsx:186` |

因此“用户 store 管理了什么字段、谁在读”这个问题在本仓库不成立——没有该 store，用户侧状态被拆进 `useChatStore` / `useSystemStore`。

### 1.3 四个视图的真实身份

| 用户点名视图 | `frontend/` | `workbench/` | 三态 |
|---|---|---|---|
| `ProfileView` | **不存在**；等价物是聊天内 `ProfileDrawer`，数据来自 `useChatStore.activeProfile` | **不存在**（无人物档案视图） | 名称不存在；抽屉**存在且可用**（`ChatDashboard.jsx:47-50`，`ProfileDrawer.jsx:1-6`） |
| `WorldView` | **不存在** | **不存在** | 不存在 |
| `AdminView` | **不存在** | **不存在** | 不存在 |
| `GodView`（关系图） | **不存在** | 名称不存在；等价物是 `GraphView`，源码注释自称 God View | **存在且可用**（`workbench/src/ui/graph/GraphView.tsx:17-19`） |

`modulesConfig`：

| 判断 | 三态 | 证据 |
|---|---|---|
| Hub 的 `modulesConfig` 配置数组 | **不存在** | 全仓检索 `modulesConfig` **0 命中** |
| Hub 的模块来自 mock 轨道节点，不是可配置数组 | **存在但数据源为 mock** | `frontend/src/features/Hub/HubView.jsx:8` `import { orbitNodes } from '@mock/galaxyData'`；`:338` 渲染、`:361` 传给轨道 |

所以“Profile/World/Admin/God 是否挂进 Hub 的 modulesConfig”没有实现基础：Hub 只挂了 mock 的宏观行星，不承载上述四个视图。

### 1.4 `ChatDashboard` 推演面板

| 判断 | 三态 | 证据 |
|---|---|---|
| `TracePanel.jsx` 抽屉组件 | **不存在** | 全仓无 `TracePanel` 文件/引用 |
| 推演实际是**独立互斥视图** `TraceView`，不是内挂抽屉 | **存在且可用** | `frontend/src/features/Chat/ChatDashboard.jsx:8` 导入、`:44` `currentView === 'trace' && <TraceView />` |
| `activeTurnId` 是否传入 | **未通过 props 传入**；`TraceView` 自己从 store 读 | `frontend/src/features/Chat/views/TraceView.jsx:14` `useChatStore((s) => s.activeTurnId)` |
| 无当前轮次时会回退到 `buildTurnTrace('turn-?')` 的 mock | **存在但为兜底 mock** | `TraceView.jsx:19-20` |

结论：推演面板从未改成抽屉；它是与 chat/history/annotate 并列的第四个互斥视图，`activeTurnId` 由 store 直接读取，不存在“忘了传参”的问题，也不存在 props 契约。

### 1.5 各视图数据源

| 区域 | 数据源 | 三态 | 证据 |
|---|---|---|---|
| Hub 行星 | `data/mock/galaxyData.js` | mock | `HubView.jsx:8` |
| 角色选择（HSC） | `data/mock/hscData.js` | mock | `TerminalSelectView.jsx:17-22`；筛选逻辑 `:1157-1161` |
| 聊天消息 | `/api/v2/chat` + store 初始化 | 后端 API | `useChatSender.js:4,70`；`v2ChatApi.js:19` |
| 24 容器/溯源 | `/api/state`（v1）映射；失败回退 mock | 后端 API（v1）+ mock 兜底 | `chatApi.js:320` “用真实 /api/state 覆盖 24 容器”；`:485-494` 初始化与失败回退 |
| 人物档案 | `useChatStore.activeProfile`（mock/消息解析） | mock/本地 | `ChatDashboard.jsx:13,47-50`；`ProfileDrawer.jsx:1-6` |
| 认知视图 | `useChatStore` | 本地派生 | `CognitionView.jsx:1-3` 只导入 `useChatStore`，无请求 |
| workbench 关系图 | IndexedDB（`genesis-workbench` v3） | 本地 DB | `db.ts:41`；`repository.ts:70-73` |

---

## 二、后端 V2 微内核

### 2.1 四域真实实现程度

| 模块 | 数据结构 | 持久化 | HTTP 读接口 | 编排调用 | 三态 |
|---|---|---|---|---|---|
| entities | `ENTITY_TYPES={character,user,item}`、`IdentityCore` 冻结、`SENSITIVE_KEYS`、`EntityRecord.public_view()` | `entities.json` 整文件；`JsonEntityRepository.upsert`（`backend/entities/repository.py:67-79`） | **无** | `public_view`、`_ensure_user_entity`（`orchestrator.py:120-125`） | **存在且可用（仅内部链路）** |
| cognition | `Belief`（置信度 + 证据锚点）、`PrivateNote`（`backend/cognition/models.py:54-156`） | `cognition.json` 整文件覆盖（`service.py:212-217`） | **无** | `observe / snapshot`（`orchestrator.py:146, 270`） | **存在且可用（仅 observe 接线）** |
| events | `EventRecord`（双时态、哈希链、归属锁）、`SceneState`（`events/models.py:32-168, 146-168`） | `events.jsonl` 追加 + `scene.json` 原子替换（`events/repository.py:71-92, 128-148`） | **无** | `advance_time / append_user_message / append_ai_reply`（`orchestrator.py:128,133,226`） | **存在且可用（只写不读）** |
| memory | `MemoryItem`（active/archive、importance、anchor）（`memory/models.py:61-84`） | `memories.json` 整文件覆盖 | **无** | `recall / remember / degrade`（`orchestrator.py:164,242,254,266`） | **存在且可用（词面检索）** |

关键区分：

- **有数据结构 ≠ 有编排调用**。`move_scene`（`backend/events/service.py:40`）只有定义，全仓无调用方；`mainline()`（`service.py:146`）只有定义，无 HTTP 入口。
- **有编排调用 ≠ 有读接口**。四域只在 `POST /api/v2/chat` 一次请求内被调用，域外无读入口。路由注册清单见 `backend/routes/__init__.py:14-23`，v2 只有 `backend/routes/chat_v2_routes.py:25` 一条 `POST /v2/chat`。
- 角色/势力数据在 v2 里只有 `character/user/item` 三类（`entities/models.py:16`），**没有 faction、没有 relation 实体**。

### 2.2 `handle_chat` 真实执行顺序（按行号）

入口：`backend/routes/chat_v2_routes.py:25` → `orchestrator.py:93 handle_chat`。

| # | 动作 | 证据 |
|---|---|---|
| 1 | trace 初始化 | `orchestrator.py:116` |
| 2 | 角色公开视图 / 确保用户实体（首次会写 `entities.json`） | `orchestrator.py:120-125` |
| 3 | 场景钟 +1 分钟，写 `scene.json` | `orchestrator.py:128` |
| 4 | 先写用户事件，作为后续认知/记忆锚点，写 `events.jsonl` | `orchestrator.py:133` |
| 5 | 认知衰减 + `observe` 更新信念，写 `cognition.json` | `orchestrator.py:146` |
| 6 | 召回记忆（读 `memories.json`，命中会回写访问计数） | `orchestrator.py:164` |
| 7 | 组装纯公开上下文 | `orchestrator.py:168` |
| 8 | 调 LLM；异常则确定性兜底 | `orchestrator.py:182-189` |
| 9 | **secret_guard 硬拦截** | `orchestrator.py:193-223` |
| 10 | 写 AI 事件（挂 `causal_parent`），写 `events.jsonl` | `orchestrator.py:226` |
| 11 | 双事件锚定写记忆 + 遗忘降级 | `orchestrator.py:242, 254, 266` |
| 12 | 读快照、组装响应（含 `secret_blocked`） | `orchestrator.py:269-274` |

secret_guard 的确切位置：

- **之前**：LLM 生成（`:182-189`）已经完成，回复是明文；尚未写任何 AI 事件或记忆。
- **位置**：`:195-223`，汇总 secrets 与本轮自报真名，命中则替换，产出 `secret_blocked` 与 trace `secret_guard{blocked,hits}`。
- **之后**：`:226` 写 AI 事件、`:242/:254` 写记忆、`:269-270` 读快照。保证事件流与记忆不落明文。
- 返回值 `secret_blocked` 在 `:274` 作为一等字段返回。

### 2.3 四个概念的调用事实

| 概念 | 三态 | 证据 |
|---|---|---|
| 场景状态机 | **部分（只有钟，无状态机）** | `SceneState` 仅 `scene_id/location/narrative_time/tick/event_count/last_event_id/mainline_thread`（`events/models.py:146-168`）；`advance_time` 只做分钟加法（`events/service.py:25`）；`move_scene` 无调用（`events/service.py:40`）；每轮固定 +1 分钟（`orchestrator.py:128`） |
| 事件主线控制 | **部分（字段齐全，无控制）** | `mainline_thread` 字段 `events/models.py:156`，默认值/反序列化 `:178, :191`；**全仓无赋值点**；`mainline()` 只按该字段过滤（`events/service.py:146-148`）；无创建/切换/关闭接口 |
| 能力档位约束 | **不存在** | 全仓检索 `capability|能力档|tier|HSC` 在后端 **0 命中**；`EntityRecord` 只有 `public_attributes`（`entities/models.py:72-145`），无等级/权限字段，无前置校验 |
| 常识检索 | **不存在** | v2 上下文只拿 `location` 与 `narrative_time`（`services/v2_reply_engine.py:29, 55, 69-70`）；v1 是硬编码模板与天气池（`lengxufan_core/cognition/scene_engine.py:30-31`；`world_state.py:26-47, 61-72`）；无知识库、无检索函数 |

---

## 三、本地工作台与 MD 解析

### 3.1 文件夹拖拽 / 挂载 / 静默监听

| 能力 | 三态 | 证据 |
|---|---|---|
| 浏览器内文件夹拖拽（FSA） | **存在且可用（仅 Chromium 类桌面）** | `workbench/src/hooks/useMountSource.ts:84-91` `directoryFromDrop`；能力矩阵 `capability.ts:73-78` target=`web-fsa`、`folderPick: native` |
| 文件夹选择器 | **存在且可用（同上）** | `useMountSource.ts:70-82` `pickDirectory`；非 native 时只提示，不支持 |
| 只读快照导入（非 Chromium 兜底） | **存在且可用（只读）** | `capability.ts:21-24, 42-45, 58-61` target=`web-snapshot`/`mobile`；`App.tsx:55` `onSnapshot` |
| Tauri 原生文件夹选择 | **存在但未接线** | Rust 侧在 `src-tauri` 有命令注册（`main.rs:32`），但 `workbench/src` 全仓检索 `invoke|listen(` **0 命中**；`capabilities/default.json:6` 只授 `core:default`、`dialog:default`，未接 fs/watch |
| Rust `notify` 静默监听 | **存在但未接线、且未编译** | `src-tauri/src/watch.rs:1-18` 有 notify、双层去抖与回环抑制；`main.rs:3` 明写“本机没有 Rust 工具链，本文件未经编译验证”；前端能力仍硬编码 `silentWatch: 'none'`（`capability.ts:24,45,61,77`） |

结论：当前真实可用的只有“浏览器 FSA 手动挂载 + 手动/首次同步”；**静默监听没有一条可用链路**，桌面壳能力处于“Rust 源码 + 未编译 + 前端不调用”的三重未接线状态。

### 3.2 解析器

| 判断 | 三态 | 证据 |
|---|---|---|
| 解析在 Web Worker 中执行 | **存在且可用** | `workbench/src/parser/parseClient.ts:11` `new Worker(...)`；`parser.worker.ts:18` 收包解析并回传 |
| Worker 并发池 | **不存在**；只有 1 个 worker，分批串行 | `parseClient.ts:11` 单例 `worker`；`:45-46` `for` 循环按 50 条切片顺序 `await` |
| 批量大小 | **50 条/批** | `parseClient.ts:3` `BATCH_SIZE = 50` |
| 增量判定链路 | **路径差 → size+mtime → SHA-256 → 解析**，顺序与设计一致 | `workbench/src/services/syncFsa.ts:10` 注释即契约；`:33-35` mtime+size 快筛；`:40-44` 读取 + `hashText` 命中才重解析；`:57` 仅变化项进解析 |
| 主线程不读文件 | **不成立（实现与设计相反）** | `syncFsa.ts:33-57` 在主线程 `await readFileText` 并 `await hashText`，逐文件串行 |
| 几千文件性能路径 | **未验证，且存在明确瓶颈** | 仅 4 个样例文件（`workbench/samples/characters/lin-xuefan.md`、`factions/qin-mo.md`、`factions/star-council.md`、`broken/tolerant.md`）；瓶颈：①主线程顺序读盘+SHA-256；②单 Worker 50 条/批；③落库单事务内逐条 `await put`（`storage/applySync.ts:7, 14-53`）；④内存持有全部文档正文（`syncRecords.ts:60-72`） |

设计文档要求 `Scanner Worker + Parser Pool(2-4) + DB Writer`、`xxhash64`、`200-500/事务`（`docs/WORKBENCH_ARCH.md:167, 175-177, 186-187`），实现均未落地。500 个角色文件在 Chromium FSA 下大概率能跑完，但**没有实测证据**；3000 文件量级会先卡在主线程读盘/hash。

### 3.3 双向绑定写回

| 判断 | 三态 | 证据 |
|---|---|---|
| 数据模式改属性后写回 `.md` | **存在且可用** | `workbench/src/ui/editor/EditorPanel.tsx:70-86` 预览确认 → `onSave`；`services/writeback.ts` 负责落盘 |
| 写回定位策略 | **锚点定位 + 内容哈希基线** | `writeback.ts:30` 注释 “baseHash + WriteAnchor validation”；`:62` 生成 journal；锚点由 `parseCore.ts:56-61` 产出（名称锚点、扩展块、关系行号） |
| 失败回滚 | **journal-first + 校验回滚 + UI 回滚** | 先写 journal `writeback.ts:71`；失败用 `restoreSource` 回滚 `:77`；写入后校验失败同样回滚 `:89`；UI 捕获后回滚草稿 `EditorPanel.tsx:78-82` |
| 外部改动保护 | **存在且可用** | `baseHash` 校验（`writeback.ts:30` 注释与实现）；哈希不符即拒绝写入并回滚 |

结论：写回是本仓库少数“闭环完整”的能力之一，但只在 web-fsa（Chromium）路径可用；Tauri 原生写回未接线。

### 3.4 后端 MD 解析器

| 判断 | 三态 | 证据 |
|---|---|---|
| `backend/md_parser.py` 或等价模块 | **不存在** | `backend/**/*parser*.py` Glob **0 文件**；后端也无 frontmatter / Markdown 解析代码 |
| 前端解析器是否可算后端能力 | **不算** | 解析器全部在 `workbench/src/parser/`，产物只进浏览器 IndexedDB，从未上传后端 |

---

## 四、数据主动脉与连通性

### 4.1 两套前端的数据来源

| 数据 | `frontend/` | `workbench/` |
|---|---|---|
| 聊天 | `POST /api/v2/chat`（`useChatSender.js:4,70`；`v2ChatApi.js:19`） | **不存在聊天 UI/请求**（`workbench/src` 检索 `chat|fetch\(|/api/` 0 命中） |
| 角色 | HSC mock（`TerminalSelectView.jsx:17-22`）+ `/api/state` 单角色快照 | 本地 MD 解析 → IDB `characters`（`repository.ts:42-43`；`identity.ts:15-18,49-52`） |
| 势力 | mock（Hub/角色数据内） | 本地 MD 解析 → IDB `factions`（`repository.ts:49-50`；`applySync.ts:17-21`） |
| 24 容器 | `/api/state`（v1）→ `buildTraceFromState`（`chatApi.js:320, 532`） | **不存在** |
| 关系 | 无关系图 | IDB `relations`（`repository.ts:70-73`；`db.ts:62-64`） |

`/api/state` 的实际归属：`backend/routes/state_routes.py:6-8` 读 v1 引擎；`docs/API_CONTRACT.md:407` 也明确“本接口走旧引擎，与 v2 完全独立”。因此前端看到的“世界状态/容器”与 v2 聊天依据的认知/记忆是两套现实。

### 4.2 `hscData.js` 与后端认知字典对齐

**先纠正一个前提**：`hscData.js` 不是 24 容器，也不承载 HSC-12 的完整等级体系。

| 事实 | 证据 |
|---|---|
| `hscData.js` 定义 5 个标签维度：`tier / geo / lineage / capital / law` | `data/mock/hscData.js:12` `HSC_TAG_CATEGORIES`；维度 id 见同文件 `:18-30` 区域 |
| 等级为 **L0–L12 共 13 档**，前端 `tier` 只作为标签值 | `hscData.js:12-96`；`HSC_TAGS` 由分类展开 `:78` |
| HSC 角色集合 | `hscData.js:137` `HSC_CHARACTERS` |
| 后端完全没有 HSC 字典 | 后端全仓检索 `hsc|tier|l0|l12` **0 命中** |

差异清单：

| 维度 | 前端 `hscData` | 后端 v2 | 差异 |
|---|---|---|---|
| 等级层级 | L0–L12（13 档） | 无 | **完全缺失** |
| 标签维度 | tier/geo/lineage/capital/law | 无对应字段 | **完全缺失** |
| 实体类型 | character（HSC 角色） | `character/user/item`（`entities/models.py:16`） | 无 faction / 无势力实体 |
| 身份 | `tags` 内的身份标签 | `IdentityCore.real_name/real_identity`（`models.py:35-43`） | 语义不同：前端是可展示标签，后端是密封事实 |
| 属性 | `tags` + 展示字段 | `public_attributes`（自由 dict） | 无共享枚举，无字段名对齐 |
| 关系 | 无结构化关系 | **无** | 两边都没有可对齐的关系模型 |

结论：**对齐度为 0**。不存在“字段名对不上”那么简单的问题——后端没有这套字典，也没有消费方。

### 4.3 本地 DB → God View 证据链

| 环节 | 证据 |
|---|---|
| 挂载后加载 | `useMountSource.ts:41` / `:114` → `ws.loadData(storage, mount.id)` |
| 并行拉取 | `useWorkspace.ts:32-37` `listDocuments / getEntities / listParseErrors / getRelations` |
| repository 读 IDB | `repository.ts:70-73` `getAllFromIndex('relations','by-mount')` 或 `getAll('relations')`；目标实体解析 `:74-80` 区域 |
| 对外暴露 | `useWorkbench.ts:40` `ws.setRelations(await storage.getRelations(...))`；`:52` 返回 `relations` |
| 传入图组件 | `App.tsx:129-135` `<LoadedGraphView ... relations={wb.relations} />` |
| 构图 | `GraphView.tsx:19` `buildGraph(entities, relations)`；`graphData.ts:47-58` 固定分层 + 未挂载虚线 |
| 渲染 | `GraphCanvas.tsx:15` `ReactFlow` |

结论：**这条链路存在且可用**。唯一前置是必须挂载并完成一次同步；未挂载/无关系空态也有明确提示（`GraphView.tsx:45-49`）。

---

## 五、概念落地真相

| 概念 | 判定 | 证据与缺口 |
|---|---|---|
| 场景状态机 | **部分** | 有 `SceneState` 与 `scene.json`（`events/models.py:146-168`；`events/repository.py:128-148`），有请求驱动的 +1 分钟（`orchestrator.py:128`）。缺：阶段枚举、进入/离开、触发条件、自主 tick；`move_scene` 无调用（`events/service.py:40`） |
| 事件主线控制 | **部分** | 字段齐全（`thread_id`、`causal_parent`、`mainline_thread`），AI 事件挂父链（`orchestrator.py:226-237`）。缺：`mainline_thread` 全仓无赋值；无主线/支线结构；无创建/切换接口；`mainline()` 无 HTTP 入口（`events/service.py:146`） |
| 能力档位约束 | **完全未实现** | 后端无等级/权限字段与校验（后端检索 0 命中）；前端 HSC 仅用于筛选展示（`TerminalSelectView.jsx:1157-1161`），不构成任何行为前置约束 |
| AI 模型真实接入 | **可用（依赖外部 Key）** | 默认开启：`VB_V2_USE_LLM` 缺省 `"1"`（`chat_v2_routes.py:42`）；注入引擎 `:45-50`；真实调用 `v2_reply_engine.py:23 model_router.call(messages)`；本机 `.env` 中 Alibaba/GLM/DeepSeek/SiliconFlow Key 均非空。兜底三层：`orchestrator.py:189`、`chat_v2_routes.py:45-53`、`api/router.py:81` 固定沉默句。开关位置：环境变量 `VB_V2_USE_LLM=0` 关闭 |

补充：`api/router.py:28-81` 的平台顺序与重试是真实实现，不是 Mock；但 Ollama 本地 Key 为空仍会尝试并失败，属于可观测的无效重试，不影响最终兜底。

---

## 六、闭环缺口与行动路径

目标闭环：**拖入含 500 个角色 MD 的文件夹 → 解析入库 → 上帝视角看到势力关系图 → 点开角色聊天 → 看到 24 容器变化**。

### 6.1 断点清单（4 处）

| # | 断点 | 类型 | 证据 | 影响 |
|---|---|---|---|---|
| A | workbench 解析结果无法进入后端 | **接口没有 + 两套系统不通** | workbench 只有 IDB（`repository.ts:70`），无 `fetch`/`/api`；后端无导入接口，v2 只认自己的 `entities.json` | 500 角色入库后，Flask/前端完全看不见 |
| B | 后端角色 → 前端聊天未接线 | **接口有，前端不消费** | 后端有 `/api/characters`（`character_routes.py:12`）；前端聊天写死 `charId: 'lengxufan'`（`useChatSender.js:70`），不读角色列表，也不传选中角色 | 只能和冷旭帆聊，点其他角色无效 |
| C | v2 回复 → 24 容器无适配 | **两套系统不通** | 容器来自 `/api/state`（v1）的 `buildTraceFromState`（`chatApi.js:320, 532`；`useChatSender.js:87,117`）；v2 结果只进 `useV2ChatStore`，仅被洞察面板消费（`SystemInsightPanel.jsx:23-26`） | 聊完 v2 后容器动态字段几乎不变；v2 认知/事件/记忆不投射 |
| D | 500 文件规模与自动监听 | **实现未验证 / 未接线** | 样例仅 4 文件；主线程顺序读+hash（`syncFsa.ts:33-57`）；单 Worker 50/批（`parseClient.ts:3,11,45`）；`silentWatch: 'none'`（`capability.ts:77`） | 冷启动可用但无实测；外部改动不会自动进库 |

硬断是 A、B；C 是数据源错位；D 是规模风险。

### 6.2 行动清单（按依赖顺序）

| 顺序 | 动作 | 工作量 | 阻塞其他项 | 需要用户决策 |
|---|---|---|---|---|
| 1 | 明确产品主线：`frontend`（聊天）还是 `workbench`（数据工具）为唯一入口 | 中 | **是**（决定后续所有接线方向） | **是** |
| 2 | 建立 workbench → 后端的导入通道（导出 JSON / 直接读同一 MD 目录 / 后端解析器） | 中 | **是**（A） | 是（选导入方式） |
| 3 | 前端角色列表接 `/api/characters`，把选中 `charId` 传入 `/api/v2/chat` | 小 | 否（B） | 否 |
| 4 | 给 v2 增加读接口（entities/cognition/events/memory 快照） | 中 | 是（C） | 否 |
| 5 | 做 v2 → 24 容器适配器；补齐 emotion/relationship/ability 或明确删除这些容器 | 中 | 否（C） | **是**（容器契约取舍） |
| 6 | 解析性能改造：Scanner Worker + Parser Pool + DB Writer，500/3000 文件基准 | 大 | 否（D） | 是（是否接受工期） |
| 7 | 编译 Rust 桌面壳并接通 `invoke`/`listen`，启用静默监听 | 中 | 否（D） | **是**（是否安装 Rust 工具链） |
| 8 | 在真实 500 角色文件夹上跑一次端到端回归（挂载→同步→关系图→写回） | 小 | 否 | 否 |

不建议在 1/2 未决策前先做 4/5：否则适配器会基于错误的主线返工。

### 6.3 单独说明：「24 容器变化」这一环

| 问题 | 事实 | 证据 |
|---|---|---|
| 容器数据在后端哪个模块 | **不在 v2 四域**。最近似的是 v1 `EngineService` 状态快照（情绪、关系、世界、最近思考） | `backend/services/engine_service.py` 的 `get_state_snapshot`；`backend/routes/state_routes.py:6-8`；`docs/API_CONTRACT.md:407` |
| 前端在哪套里渲染 | 只在 `frontend/` 的 `TraceView` | `frontend/src/features/Chat/views/TraceView.jsx:57` `TraceAllContainers`；容器定义 `data/mock/chatData.js:23-52` |
| 中间缺什么 | ① v2 响应没有容器投影；② v2 没有 emotion/relation/ability 字段；③ 前端 `buildTraceFromState` 只对 `/api/state` 做 diff；④ 两套状态源不同步 | `chatApi.js:320, 532`；`useChatSender.js:87,117`；`SystemInsightPanel.jsx:23-26`；`docs/ENGINEERING_STATUS_REPORT.md:96` |

逐容器映射（24 个）：

| 组 | 容器 | 后端对应 | 状态 |
|---|---|---|---|
| A | char | `entities` character + `public_view` | 部分（无情绪/关系/能力） |
| A | user | `entities` user | 可用（内部） |
| A | item | `entities` item | 可用（内部） |
| A | relation | 无关系模型 | **不存在** |
| A | identity | `IdentityCore`（密封，不公开） | 存在但不可展示 |
| A | ability | 无 | **不存在** |
| B | scene | `SceneState` | 部分（无天气/门禁） |
| B | event | `EventRecord` | 可用（写）/无读接口 |
| B | weather | 仅 v1 `world_state` 硬编码 | 不存在于 v2 |
| B | time | `SceneState.narrative_time` | 部分（仅钟） |
| B | place | `SceneState.location` | 部分 |
| B | gate | 无 | **不存在** |
| C | secret | `EntityRecord.secrets`（永不公开） | 存在但不可展示 |
| C | cognition | `Belief` | 可用（无读接口） |
| C | hidden | `IdentityCore` | 存在但不可展示 |
| C | memory | `MemoryItem` | 可用（无读接口） |
| C | intent | 无 | **不存在** |
| C | emotion | 仅 v1 引擎 | 不存在于 v2 |
| D | timeAdvancer | `advance_time` | 部分（请求驱动） |
| D | emotionEngine | 无（v1 有情绪更新） | 不存在于 v2 |
| D | reasoningEngine | 无显式引擎 | **不存在** |
| D | voiceEngine | 无 | **不存在** |
| D | langGenerator | `LLMReplyEngine` | 可用（无逐步 trace） |
| D | syncEngine | 无 | **不存在** |

---

## 七、与既有文档的矛盾

以代码为准，冲突如下：

| 文档说法 | 代码事实 | 冲突性质 |
|---|---|---|
| `docs/WORKBENCH_ARCH.md:39` “增量静默监听：Tauri 原生（Rust notify）” | Rust 有源码但 `main.rs:3` 明写未编译；前端 `invoke`/`listen` 0 命中；能力硬编码 `silentWatch: 'none'`（`capability.ts:77`） | **设计 vs 实现**：监听不可用 |
| `docs/WORKBENCH_ARCH.md:175-177` Scanner Worker / Parser Pool(2–4) / DB Writer | 实际主线程顺序读+hash（`syncFsa.ts:33-57`）、单 Worker（`parseClient.ts:11`）、落库在调用方单事务内逐条写（`applySync.ts:7,14-53`） | **设计 vs 实现**：Worker 分工未落地 |
| `docs/WORKBENCH_ARCH.md:22` 落库“200–500 条/事务分批” | 无分批，单事务 `for` 循环逐条 `put`（`applySync.ts:14-53`） | **设计 vs 实现** |
| `docs/WORKBENCH_ARCH.md:167` hash 用 `xxhash64(WASM)` 首轮 + SHA-256 基线 | 实际只有 `hashText`（`syncFsa.ts:44`），无 xxhash 依赖/实现 | **设计 vs 实现** |
| `docs/WORKBENCH_ARCH.md:186` 解析并发 `min(4, hardwareConcurrency-1)` | 单 Worker、50/批顺序 | **设计 vs 实现** |
| `docs/API_CONTRACT.md:19` `/api/state` = “世界状态 + 角色快照” LIVE | 该接口走 v1（`state_routes.py:6-8`），同文档 `:407` 自认“旧引擎，与 v2 独立”；v2 世界状态未投射 | **文档内部张力**：说“世界状态”但实为 v1 进程状态 |
| `docs/ENGINEERING_STATUS_REPORT.md:13` “HSC 只存在于前端 mock 与设计文档” | 基本正确，但需更精确：HSC 是 `hscData.js` 的 5 维标签 + L0–L12（13 档）；“24 容器”是另一份 mock（`chatData.js:1-52`），不是 HSC | **表述不精确**，非事实冲突 |
| `docs/ENGINEERING_STATUS_REPORT.md:87` “前端是否自行做档位限制，不在本报告范围” | 本次已核实：前端仅做筛选展示（`TerminalSelectView.jsx:1157-1161`），无任何档位约束 | **补充结论**，非冲突 |
| `docs/ENGINEERING_STATUS_REPORT.md:34` v2 reply engine “可用” | 与代码一致；前提是外部模型 Key 可用（本机已配置） | 无冲突 |

`docs/WORLD_ENGINE_ARCHITECTURE.md` 是纯设计文档；本次不把它当作实现声明，未列入冲突。

---

## 附录：审计边界

- 只执行了：`git status`、目录列举、`Get-Content`、Read、Grep、Glob。
- 未执行：`npm install`、`npm run build`、`npm run dev`、任何测试、任何写操作（本报告文件除外）。
- 未验证运行时行为：LLM 实际响应质量、500 文件同步耗时、Tauri 编译结果、浏览器 FSA 权限细节，均标记为“未验证/推断”。
