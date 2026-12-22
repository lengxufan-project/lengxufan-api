# Workbench 架构预案（本地 Markdown 工作台）

> 范围：`workbench/` 独立应用（Vite + React）的高可用设计。本文只做设计与契约，不含实现，不改任何代码。
> 判断标注：`[事实]` 为浏览器/平台规范约束；`[假设]` 为无实测数据的规模判断，需在 P0 阶段用真机校准。

---

## 0. 结论先行

| # | 判断项 | 结论 | 为什么 |
|---|---|---|---|
| 1 | 桌面运行形态 | **Tauri 作为第一写入端**；Electron 仅在团队无法维护 Rust 时作为等价备选 | 两者都能拿到原生 `notify`/`chokidar`，但 Tauri 常驻内存通常显著低于 Electron（约 1/4 量级，需实测），且 Rust 侧可先做路径过滤再跨 IPC，3000 文件场景事件量低一个量级 |
| 2 | 浏览器端定位 | **Chromium 桌面 Web 定位为"可写但不可监听"的二等公民**，不是主路径 | FSA 没有变更事件 API，只能轮询；且句柄权限在重启后默认需要用户手势重授权 |
| 3 | 移动端定位 | **iOS/Android 一律只读 + 快照导入，不承诺写回与监听** | iOS Safari 无 `showDirectoryPicker`；Android Chrome 同样不支持 FSA 目录选择（仅 OPFS 沙箱）。任何"手机直接改本地 md 文件夹"的方案都会在实现期坍塌 |
| 4 | PWA | **只做"离线查看 + 草稿暂存"**，不做文件系统工作台 | Service Worker 不能监听用户目录；PWA 的文件能力上限等于宿主浏览器 |
| 5 | 监听实现 | 桌面原生监听 + **双层去抖**；Web 端轮询仅作兜底，且默认关闭 | 单层 300ms 去抖在 `git checkout`/批量保存时仍会触发数百次解析；必须叠加"批次合并" |
| 6 | 增量判定 | **路径集合差 → size+mtime 快筛 → 内容 hash 确认**，顺序不可颠倒 | 先 hash 会把冷启动变成全量读盘（3000 文件 ≈ 30MB+ IO）；只用 mtime 会漏掉 `git checkout`、rsync、跨设备同步导致的"同 mtime 不同内容" |
| 7 | 解析优先级 | **围栏 JSON > `#`/`##` 标题结构 > 启发式兜底**；低优先级只补缺，不覆盖 | 显式结构是作者意图，启发式必然误判；覆盖式合并会让"手写正文"悄悄改掉结构化字段 |
| 8 | 重复实体 | **默认不自动合并，只告警 + 进人工裁决队列**；关系取并集，属性冲突取"来源优先级 + 告警" | 自动合并是不可逆的数据破坏，且无法判断哪个文件才是真相 |
| 9 | 写回定位 | **AST 节点位置 + 内容哈希基线**；禁止用"正则行号"直接改盘 | 正则行号在重复键、多行值、代码块、CRLF 下会改错行；纯 offset 在外部改动后必然错位 |
| 10 | 写回原子性 | 桌面 **temp + fsync + rename**；Web 端 **先备份到 IndexedDB 再截断写入**，并明确告知非原子 | FSA 的 `createWritable` 默认会先清空文件，写入中途失败即丢内容，没有备份就没有回滚 |
| 11 | 落库 | 单写者 IndexedDB Worker，**按 200–500 条/事务分批** | 逐条事务在 3000 实体下会把耗时放大 10 倍以上；单写者避免多 Tab 写竞争 |
| 12 | 数据一致性 | 库身份 = 根句柄/真实路径 + `.workbench/library.json` 哨兵；重挂载必须**全量 hash 对账**，禁止信任 mtime | 移动硬盘换盘符、iCloud 重同步、目录被替换都会让旧索引指向错误文件 |

**一句话结论**：写入能力必须按端分级（Tauri/Electron 全功能 → Chromium Web 只读+受限写 → 移动端只读），监听只承诺桌面端；解析与写回的核心复杂度集中在"增量判定、冲突检测、回环抑制"三处，其余都是外围。

---

## 1. 多端文件读写能力矩阵

### 1.1 总表

图例：`原生` = 无需额外授权即可用；`重授权` = 能力存在但每次会话/重启需用户手势重新授权；`不支持` = 平台无此能力，必须降级。

| 能力 | Tauri 桌面 | Electron 桌面 | Chromium 桌面 Web (FSA) | iOS Safari | Android Chrome | PWA（任意宿主） |
|---|---|---|---|---|---|---|
| 文件夹选择 | 原生（dialog 插件） | 原生（`dialog.showOpenDialog`） | 原生（`showDirectoryPicker`，需用户手势 + 安全上下文） | **不支持**（仅多选文件快照，目录结构不保证） | **不支持**（仅多选文件快照） | 随宿主：桌面原生 / 移动不支持 |
| 目录读取 | 原生（`fs` + scope） | 原生 | 原生（异步迭代 `entries()`） | 不支持（快照 `FileList` 无目录结构保证） | 不支持 | 随宿主 |
| 增量静默监听 | **原生**（Rust `notify`） | **原生**（`chokidar`） | **不支持**（无变更事件 API） | 不支持 | 不支持 | 不支持 |
| 写回文件 | 原生 | 原生 | 原生但**需重授权**（`createWritable` 前 `requestPermission('readwrite')`） | 不支持（只能导出下载/分享） | 不支持 | 随宿主；移动端不支持 |
| 句柄持久化 | 原生（路径即身份） | 原生 | 句柄可存 IndexedDB，但**权限默认需重授权**；Chrome 122+ 支持"每次访问允许"持久授权 | 不适用 | 不适用 | 随宿主 |
| 大文件流式读写 | 原生 | 原生 | 原生（`File.stream()` / `WritableStream`） | 不支持 | 不支持 | 随宿主 |

`[事实]` FSA 三个硬约束：① `showDirectoryPicker` 必须在用户手势的调用栈内；② 页面需安全上下文（https/localhost）；③ 权限分 `read` / `readwrite` 两档，`queryPermission` 只查不改，`requestPermission` 必须手势。

> 说明：Tauri 2 也能打包 iOS/Android，但其文件能力仍受系统沙箱与文件选择器约束，且需自行维护移动端插件；本预案不把 Tauri Mobile 计入移动端能力承诺，避免"桌面方案顺延到手机"的误判。

### 1.2 逐端判定树

```text
运行环境？
├─ Tauri / Electron
│   └─ 全能力：选择 → 监听 → 读 → 写 → 原子替换 → 备份日志
│       降级仅一种：目录不在授权 scope 内 → 引导用户重新选择目录（不静默扩大权限）
├─ 桌面 Chromium 系浏览器（Chrome/Edge/Arc）
│   ├─ 有 window.showDirectoryPicker？
│   │   ├─ 是 → 选择目录 → 授予 readwrite → 全量扫描 → 轮询/手动刷新
│   │   │        写回：每次会话先 queryPermission，非 granted 则 requestPermission（需点击触发）
│   │   └─ 否（Firefox / 旧版）→ 只读快照模式：<input webkitdirectory> 导入 → 无写回、无监听
│   └─ 隐私模式 / 权限被策略禁用 → 只读快照模式
├─ iOS Safari（含 iPadOS 桌面 UA）
│   └─ 只读快照：文件 App 选择 → 读取副本 → 解析进库 → 编辑结果"导出/分享"，不回写原目录
└─ Android Chrome
    └─ 只读快照：同 iOS；可选"分享到 Files"导出
```

### 1.3 各端降级方案（必须写进产品文案，不能只写在代码注释里）

| 端 | 降级方案 | 为什么这样做 | 不推荐的做法 |
|---|---|---|---|
| iOS / Android | ①"导入文件快照"（一次性解析，目录结构不保证）；②编辑结果导出为 `.md`/`.zip`；③草稿存 IndexedDB，下次同端可继续 | 移动端唯一稳定的写出口是系统分享/下载；强行模拟目录写回会在权限回调、后台挂起、文件提供器复制语义上反复失败 | 不推荐：用 `webkitdirectory` + `File` 对象伪造"写回原文件"；不推荐依赖第三方网盘 SDK 当文件系统 |
| 桌面 Web（无 FSA） | 只读快照 + 导出 | 无 FSA 时连句柄都没有，写回无从谈起 | 不推荐：落回 `<input type=file>` 后声称"已保存" |
| 桌面 Chromium Web（有 FSA） | 关闭静默监听，改为：可见时 5s 轮询 metadata + 手动"重新扫描" | 轮询 3000 文件是 O(n) 的 `getFile()`，代价高且不实时，只能兜底 | 不推荐：把轮询间隔压到 1s；不推荐对全库内容做轮询 hash |
| Tauri / Electron | 若监听初始化失败（网络盘/受限目录），退化为手动刷新 + 保存时校验 mtime | 网络盘 inotify 常失效，此时报错比假装实时更安全 | 不推荐：监听失败后静默降级且不提示用户 |
| PWA | 同宿主；额外提供"离线只读 + 草稿" | PWA 不新增任何文件系统能力 | 不推荐：把 PWA 当作移动端写回方案 |

### 1.4 移动端硬性约束（防坍塌）

1. **禁止**在移动端代码路径引用 `showDirectoryPicker`、`FileSystemDirectoryHandle`、`createWritable`——必须有能力探测 + 编译期可摇树的分支，避免运行时抛错。
2. 移动端进度/状态文案统一为"导入快照"，禁止出现"监听中""已同步到文件夹"。
3. 移动端不进入"双向绑定"流程，编辑器只写内存草稿；导出是唯一落盘动作。

---

## 2. 文件监听方案

### 2.1 桌面端实现要点

| 项 | Tauri（Rust `notify`） | Electron（`chokidar`） | 备注 |
|---|---|---|---|
| 监听器 | `notify` v6 `RecommendedWatcher`，`RecursiveMode::Recursive` | `chokidar.watch(root, { ignoreInitial: true, persistent: true })` | 只监听用户选定根目录，不监听全盘 |
| 事件来源 | OS inotify/FSEvents/ReadDirectoryChangesW | 同上（chokidar 封装） | FSEvents 有合并延迟，天然去抖约 100ms |
| 过滤位置 | **Rust 侧**先过滤再 `emit` 到前端 | **主进程**过滤后再 IPC | 过滤前置可把 IPC 事件量降 1–2 个数量级，这是性能关键而非优化项 |
| 事件投递 | 批量 `app.emit("fs:batch", {events, seq})` | `webContents.send("fs:batch")` | 禁止逐文件 `emit`，否则 3000 文件首次 git 切换会打爆 IPC |
| 事件语义 | `Create/Modify/Remove/Any` 归一化为 `added/changed/removed/renamed` | 同左 | 平台差异在 Rust/主进程内消化，前端只认 4 种语义 |

### 2.2 忽略规则（默认集，可在工作区配置覆盖）

```text
node_modules/        dist/  build/  .git/  .svn/  .hg/
.workbench/cache/    .obsidian/  .idea/  .vscode/
*.tmp  *.temp  *.swp  *.swo  *.bak  *~  .#*  4913
~$*                  .DS_Store  Thumbs.db  desktop.ini
*.crdownload  *.part  *.partial  *.lock
```

**为什么必须内置忽略**：`node_modules` 单目录可达 10 万文件，`notify` 递归监听会耗尽 inotify watch 上限（Linux 默认 8192），随后静默失效——表现为"前 10 分钟能监听，之后再也不刷新"。忽略 `*~`/`.#*`/`4913` 是因为 Vim/VSCode 的原子保存会产生临时文件风暴。

另支持工作区根下 `.workbenchignore`（gitignore 语法），只作用于扫描与监听，不改变磁盘。

### 2.3 去抖与合并策略

| 层 | 参数 | 作用 |
|---|---|---|
| L1 单文件静默窗口 | 最后事件后 **300ms** 无新事件才产出 | 过滤编辑器连续保存、`awaitWriteFinish` 类抖动 |
| L2 全批次合并窗口 | 首事件起 **1000ms** 强制结算 | 防止持续写入（大文件保存、git checkout）导致 L1 永不结算 |
| L3 路径去重 | 以 `realpath` 归并；同路径多事件**以结算时磁盘状态为准**：存在则归一为 `changed`（本轮新增的为 `added`），不存在才记为 `removed` | 原子保存会产生 `removed` + `added` 或 `rename`，若规则优先 `removed` 会误删刚保存的文件 |
| 目录级合并 | 同目录新增 ≥20 文件时合并为一次"目录扫描"而非 20 次单文件解析 | 批量 import 场景 |
| 上限保护 | 单批事件 >2000 条 → 丢弃明细，改为触发一次全量增量扫描 | 防止异常场景打爆内存 |

L1 用 300ms 而非 100ms：SSD 上编辑器保存常出现 2–3 段写入；100ms 会漏后半段。也不建议用 2s：交互反馈会明显迟滞。

### 2.4 写入回环抑制（自己写回引发的二次解析）

**问题链**：保存 → 文件变更 → 监听 → 判定为外部变更 → 重新解析 → 覆盖内存中更新的状态 → 触发冲突告警 → 用户困惑。

四道闸门，缺一不可：

| 闸门 | 机制 | 失效场景 |
|---|---|---|
| ① 空写短路 | 写前比较新旧内容 hash，相同则直接返回，不落盘、不发事件 | 无 |
| ② 自写指纹 | 写成功后登记 `{realpath, postHash, writtenAt}`，TTL 3s，最多 256 条 | 同路径 3s 内被外部程序再次写入（概率低，但仍会被判为外部变更，属可接受误报） |
| ③ 路径写锁 | `Map<realpath, {token, until}>`，写入期间（含 temp+rename）挂锁 | 跨进程写（另一个编辑器）不受控，需靠 ②④ |
| ④ 事件匹配 | 监听事件到达时若命中②且 `mtime` 落在写入窗口内 → 标记 `origin=self`，**跳过解析，仅更新索引中的 mtime** | 时钟回拨、网络盘 mtime 精度 1s |

注意：**不能只用 mtime 判自写**。Tauri/Electron 的 rename 会把 mtime 设为写入时刻，但 git checkout 同样会改 mtime，单凭 mtime 无法区分来源，必须叠加 ②。

### 2.5 Web 端（无监听）的兜底

- 仅在页面 `visibilityState === 'visible'` 且用户开启"自动检查"时轮询；默认关闭。
- 轮询只取 `getFile()` 的 `lastModified/size`（metadata 级），不做内容 hash；周期 5s，并发上限 8，3000 文件一轮预算 6–10s（桌面 Chromium 实测量级，需 P0 校准）。
- 命中变化后走与桌面相同的增量流水线，保证两套入口只有一套解析逻辑。
- 明确 UI 标识"非实时"，不允许显示"监听中"。

---

## 3. 增量解析流水线

### 3.1 三级判定的顺序与取舍

```text
扫描得到磁盘快照（path, size, mtime）
│
├─ ① 路径集合差：相对库索引新增 / 删除 / 重命名
│     ├─ 新增 → 进入读取与解析
│     └─ 删除 → 软删除（archive），不物理删解析结果
├─ ② size 或 mtime 与索引不一致 → 需要 hash
└─ ③ hash 不一致 → 真正需要解析；一致 → 只回填 mtime/size
```

| 级别 | 成本（3000 文件量级） | 能挡住什么 | 挡不住什么 | 为什么放在这个位置 |
|---|---|---|---|---|
| 路径差 | 几乎为 0 | 新增/删除/移动 | 内容变化 | 集合运算无需读文件 |
| size + mtime | 一次 stat/`getFile`，3000 次 ≈ 0.3–2s（原生）/2–8s（Web） | 绝大多数编辑器保存、touch | `git checkout`/rsync/云同步保留 mtime；mtime 精度 1s 的 FAT 盘 | 比 hash 便宜 10–100 倍，必须先做 |
| 内容 hash | 30MB 全量 ≈ 0.1–0.5s（原生）/0.5–2s（Web，`crypto.subtle`） | 同 mtime 同 size 的伪相等、空格级微改 | 无（可信） | 只在 ② 命中时才做，避免冷启动全量读盘 |

**结论**：不接受"只信 mtime"（会漏更新，写回时覆盖用户外部修改），也不接受"每次全量 hash"（3000 文件冷启动从 0.5s 退化到数十秒，且移动硬盘上 IO 抖动明显）。hash 用 **xxhash64（WASM）** 做首轮快筛，命中变化后再用 SHA-256 落库做冲突基线；单文件 >5MB 时按 4MB 分块计算，避免长任务。

索引中持久化 `contentHash / size / mtime / parsedAt / parseVersion`。`parseVersion` 变更（解析器升级）时忽略二级快筛，强制重解析全部命中文件，这是唯一的"全量重解析"合法入口。

### 3.2 Worker 分工

| Worker | 职责 | 输入 | 输出 | 为什么独立 |
|---|---|---|---|---|
| Scanner（扫描） | 目录遍历、过滤忽略规则、stat/`getFile` 取 metadata、产出路径快照 | 根句柄或根路径 + ignore 规则 | `ScanBatch`（≤200 条/消息） | 遍历是 IO 密集且易触发长任务，放主线程必然卡 UI |
| Parser Pool（2–4 个） | 单文件读取 + 解析为实体/势力/关系 + 错误记录 | `ParserRequest` | `ParserResponse` | CPU 密集、单文件可独立失败；池化可吃满多核又不抢主线程 |
| DB Writer（1 个） | IndexedDB 事务、批量 upsert、状态提交 | `CommitBatch` | `CommitResult` | **单写者**避免多 Tab/多 Worker 写竞争与事务交错 |

三条硬规则：① 主线程只做调度与 UI，不读文件、不解析；② 扫描与解析之间只传路径和 metadata，不传正文（正文由 Parser 自己读，减少结构化克隆开销）；③ DB Writer 永不并行，多个 Parser 的结果先进内存队列再合并提交。

### 3.3 分批大小与进度上报

| 项 | 取值 | 理由 |
|---|---|---|
| 扫描批 | 200 条/消息 | 结构化克隆 + 主线程处理可控制在 8ms 内 |
| 解析并发 | `min(4, hardwareConcurrency - 1)` | 留 1 核给 UI/DB；4 个以上在 3000 小文件上收益递减、内存上升 |
| 提交批 | 200–500 条记录/事务 | IDB 单事务过大在 Tab 关闭时回滚代价高，过小则事务开销翻倍 |
| 进度上报 | 节流 100ms，且变化 ≥1% 才发 | 每文件一次 `postMessage` 会在解析高峰产生数千条消息 |
| 单文件超时 | 10s（>5MB 大势力文件 30s） | 防止个别畸形文件卡死池 |

### 3.4 可中断与重入

- 每次扫描生成 `runId`（单调递增）。新扫描/新批次到达时 `abort()` 旧 `runId`，旧结果**丢弃但不回滚已提交部分**（已提交数据以 hash 为准，天然幂等）。
- 中断点只在"批边界"生效；单文件解析不可中断（单文件解析 <50ms，强行中断收益为负）。
- 可重入靠 **upsert 幂等**：`(libraryId, entityId, contentHash)` 唯一；同一文件重复解析结果覆盖自身，不产生重复关系。
- 崩溃恢复：`meta` 表保存 `lastRunId / cursor / phase`；重启后从 `phase` 继续，不从头开始，也不假设上次已完成。
- 删除采用**软删除**（`deletedAt`），保留 24h 或直到用户确认，避免监听抖动造成"删除→重建"丢数据。

### 3.5 错误隔离

| 层级 | 策略 |
|---|---|
| 单文件解析失败 | 记录 `ParseError`，该文件其它实体不回滚；文件标记 `status=error` 在列表可见 |
| 单文件读取失败（权限/文件消失） | 记录 `read_failed`，从本次批次剔除，不重试；下一轮扫描自然重试 |
| Parser Worker 崩溃 | 该 Worker 重建，当前文件判 `worker_crashed`，其余并发任务重新入队（≤2 次） |
| DB 事务失败 | 整批回滚，批次重试一次；仍失败则降级为 50 条/批，再失败则暂停流水线并提示（多为配额或磁盘满） |
| 错误记录上限 | 内存 500 条 + `errors` 表保留最近 2000 条，超出按 `code` 聚合计数 | 否则脏数据仓库会撑爆存储 |

**为什么不能"遇错即停"**：3000 文件里出现 1 个畸形文件是常态；整体中断会让用户无法判断是哪个文件的问题，也无法部分使用。

---

## 4. 解析容错规则

### 4.1 解析优先级（自高到低）

| 优先级 | 语法 | 产出 | 冲突时 |
|---|---|---|---|
| P0 | 文件头 YAML frontmatter（`id/type/name/faction`） | 实体身份与类型 | 最高，覆盖一切同名推断 |
| P1 | 围栏代码块（json 语言标记，含 `entity`/`faction`/`relations` 键） | 结构化记录，原样采用 | 覆盖标题推导出的同名字段 |
| P2 | 标题结构：`# 实体名` + `## 属性` + `## 关系` | 实体 + 属性键值 + 关系边 | 只补 P0/P1 缺失字段，**不覆盖** |
| P3 | 启发式：首个 H1 为名，`- 键：值` 行 | 弱实体 + 属性候选 | 标 `confidence: low`，进待确认列表 |
| P4 | 双链 `[[名称]]` | 关系边 `type=link` | 取并集，重复去重 |

**为什么优先级固定**：显式结构（frontmatter/JSON）是作者写死的意图；标题与启发式是推测。若让推测覆盖显式值，用户改 JSON 后正文里的旧标题会把新值改回去，形成"改了又变"的鬼故事。

### 4.2 脏数据处理口径

| 脏数据 | 处理 | 级别 | 为什么 |
|---|---|---|---|
| 多个 H1（一文件多主实体） | 以第一个 H1 为实体；其余 H1 作为"疑似子实体"记录 `multiple_h1` 告警，**不自动拆分** | warning | 拆分需要业务语义（势力成员 vs 独立实体），猜测会造出重复实体 |
| 标题层级跳级（H1→H4） | 按出现顺序栈式归并到最近的合法父级，记录 `heading_level_jump` | info | 层级只影响"属性归属哪个实体"，不应阻断解析 |
| `#实体名`（缺空格） | 识别为标题（`^#{1,6}\s*`），记录 `heading_missing_space` | warning | Markdown 规范要求空格，但中文作者高频遗漏；直接忽略会漏实体，直接报错会让整个文件不可用 |
| 行首 `#tag` 标签 | 若 `#` 后紧跟中文/字母且**整行仅此一段**、无空格 → 按标题处理；若出现在句中 → 普通文本 | — | 行首无空格的 `#` 天然二义，按"独占一行"作为判定边界 |
| 重复实体名（跨文件） | **不合并**。以 `id`（frontmatter/JSON）为主键；无 `id` 时用 `slug(相对路径)` 作 id；同名不同 id 记 `entity_name_conflict` 进人工裁决队列 | error | 合并不可逆且无法判定真相；人工裁决一次即可长期消解 |
| 重复实体名（同文件） | 同 id 视为同一实体，属性取并集；冲突值保留首个并告警 | warning | 同文件内通常是"补充描述"，取并集信息量最大 |
| 属性值含冒号 `出生地: 北境: 霜城` | **只按第一个冒号（半角 `:` 或全角 `：`）切分**，其余保留在值内 | — | 世界设定里地名、时间、台词高频含冒号；全切会截断值 |
| 键为空 / 值为空 | 键为空→丢弃并告警；值为空→保留空字符串并标 `empty_value` | info | 空键无意义；空值是作者预留字段的常见写法 |
| 重复属性键 | 同名键：数组类取并集去重，标量类取**首次出现**并 `duplicate_key` 告警 | warning | 首次通常是主定义，后续多为补充说明 |
| 代码块内的 `#` 行 | 必须忽略 | — | 解析必须先做**围栏状态机**再识别标题，禁止对原文直接正则扫 `^#` |
| CRLF / 混合换行 | 解析前统一为 `\n`（保留原始 EOL 标记用于写回） | — | 不统一会让 `## 属性\r` 的键名带 `\r`，匹配失败 |
| 非法 UTF-8 / BOM | BOM 剥离；解码出现替换字符 → 文件标 `encoding_unsupported`，**禁止进入写回队列** | error | 未知编码写回必然损坏原文 |
| JSON 块语法错误 | 该块跳过并 `json_invalid`（带行列），其余文件内容继续按 P2/P3 解析 | error | 一个坏 JSON 块不应使整篇 md 失效 |

### 4.3 错误记录结构

```ts
type ErrorLevel = 'fatal' | 'error' | 'warning' | 'info';

interface ParseErrorRecord {
  errorId: string;          // 稳定 id：hash(filePath + code + line + snippet)
  level: ErrorLevel;
  code: string;             // 机器可读：heading_missing_space / entity_name_conflict / json_invalid ...
  filePath: string;         // 相对库根的 POSIX 路径
  contentHash: string;      // 所属文件版本，避免旧错误挂在新内容上
  line?: number;            // 1-based
  column?: number;          // 1-based，按 Unicode 码点
  snippet?: string;         // ≤120 字符，已脱敏
  entityRef?: { id: string; name?: string };
  message: string;          // 面向用户的中文说明
  recoverable: boolean;     // 修正文件后是否自动消失
  action?: 'ignore' | 'open' | 'review' | 'reparse';
  runId: string;
  detectedAt: string;       // ISO 8601
}
```

约定：`fatal` 仅用于"整库不可用"（库根不可读、schema 版本不兼容）；单文件问题一律 `error` 及以下。错误去重以 `errorId` 为准，重解析时同 id 覆盖、消失则软删除，避免错误列表随每次扫描膨胀。

---

## 5. 双向绑定与写回安全

### 5.1 定位策略：AST 节点 vs 正则行定位

| 策略 | 原理 | 能解决的 | **失效场景** | 结论 |
|---|---|---|---|---|
| AST 节点位置 | 用 markdown 解析器（unified/remark 或 markdown-it + 位置标记）得到节点 `start/end offset`、标题路径、块类型 | 重复键、多行值、代码块内假标题、CRLF、缩进差异 | 无位置信息的解析器；流式超大文件（>5MB，解析成本高）；node 位置在规范化后偏移（需基于原文 offset，不是序列化后） | **推荐，唯一写回定位方式** |
| 正则行定位 | 按行号/行内容匹配目标键行 | 极小文件、明确唯一行 | 同键多次出现改错行；值跨行；`#` 出现在代码块；CRLF 导致 `\r` 不匹配；文件行增删后偏移漂移 | **不推荐**，只可作为 AST 失败时的降级，且必须二次校验 hash |
| 全文重序列化 | 解析 → 改 AST → `stringify` 整篇 | 实现简单 | 必然丢失用户排版（空行、对齐、注释、非标准写法），一次保存毁掉整篇 diff | **明确禁止** |

### 5.2 写回锚点（anchor）模型

```ts
interface WriteAnchor {
  filePath: string;
  baseHash: string;        // 读取时的内容 SHA-256，冲突检测基线
  headingPath: string[];   // 如 ["角色：冷旭帆", "属性"]
  nodeKind: 'keyLine' | 'jsonBlock' | 'frontmatter' | 'headingLine' | 'relationLine';
  occurrence: number;      // 同 headingPath + nodeKind 下的第 n 个，0-based
  startOffset: number;     // 基于 baseHash 对应的原文
  endOffset: number;
  rawSnippet: string;      // 原文片段，最终兜底校验
}
```

写回流程（每一步都可中止）：

```text
1. 重新读取磁盘内容 → 计算 diskHash
2. diskHash !== baseHash ?
   ├─ 是 → 进入冲突流程（5.3），不写
   └─ 否 → 3
3. 重新解析当前内容，按 headingPath + occurrence 定位节点
   ├─ 定位失败 → 记录 anchor_lost，转为"待人工确认"，不写
   └─ 成功 → 校验第 2 步得到的 start/end 与 anchor 的 rawSnippet 一致
4. 生成局部替换后的完整内容 → 计算 diff
5. diff 超阈值或涉及跨节点改动 → 需用户确认
6. 备份原文（IndexedDB journal）→ 写盘（原子替换/直接写）→ 验证写后 hash 与预期一致
7. 登记自写指纹，通知监听器忽略该路径
```

**为什么锚点必须带 `headingPath + occurrence`**：只存 offset 的锚点在文件被外部编辑一行后整体偏移，写入会切到相邻字段；只用 headingPath 不存 occurrence 会在重复的 `## 属性` 下改错块。

### 5.3 冲突检测与解决

| 场景 | 判定 | 处理 |
|---|---|---|
| 磁盘 hash = baseHash | 无冲突 | 直接写 |
| 磁盘 hash ≠ baseHash，且我们的修改与磁盘修改不重叠 | 可自动三方合并 | 按 AST 节点级三方合并；合并后 diff 展示，用户确认后写 |
| 磁盘 hash ≠ baseHash，同一节点被两边改动 | 真冲突 | **不写**，弹出三栏（基线/磁盘/我的），只允许"取磁盘/取我的/手工合并" |
| 文件被删除 | 冲突 | 不重建；提示"文件已不存在"，可另存为新文件 |
| 文件变成目录 / 权限失效 | 冲突 | 中止并提示重新授权/重新选择 |
| mtime 变化但 hash 未变 | 无冲突 | 视为 touch，仅更新索引，不写 |

**为什么不能"总是覆盖"**：用户可能在 VSCode、Obsidian、Git 分支里改同一文件；覆盖会静默丢失他人编辑，且无法追溯。宁可打断一次保存，也不能丢数据。

### 5.4 局部替换边界

- 只替换目标节点的**最小完整范围**：`keyLine` 替换整行（保留行尾 EOL 与缩进）；`jsonBlock` 只替换块内 JSON 文本（保留 fence 与语言标记）；`frontmatter` 只替换对应键行。
- 不触碰：相邻空行数量、未修改键的顺序、行内尾随空格、注释、其它实体的块。
- 禁止"顺手格式化"：写回不是 linter，任何非目标字符变化都会让 git diff 噪音化，削弱用户对工具的信任。
- 新增字段：插入到同 headingPath 下最后一个同类节点之后，缩进与分隔符复制邻近节点；新增实体：追加到文件末尾并保留一个空行分隔。

### 5.5 写回前 diff、回滚与并发写保护

| 机制 | 设计 | 为什么 |
|---|---|---|
| diff 预览 | 统一 diff（行级）+ 节点级摘要；改动 >10 行或跨 >2 节点时强制人工确认 | 大多数保存是 1 行；强制确认所有保存会让工具不可用 |
| 回滚日志 | IndexedDB `write_journal` 存 `{filePath, beforeContent, afterHash, at, libraryId}`；容量 100 条 / 50MB，环形淘汰；支持"撤销上一次写回" | Web 端写入非原子，必须有独立备份源；桌面端也用于误操作恢复 |
| 原子性 | 桌面：写 `*.workbench.tmp` → fsync → rename 覆盖 → 删除 tmp；Web：无 rename，只能 `createWritable` 覆盖，**写前必须备份** | rename 失败时原文件完好；直接覆盖失败则原文已毁 |
| 并发写 | 进程内 `Map<realpath, Promise>` 串行队列 + 写入令牌；同一路径排队，不同路径并行；跨进程不保证，靠 hash 冲突检测兜底 | 双击保存、自动保存与手动保存叠加是高频竞态 |
| 幂等 | 写前比较期望内容与当前内容，相同则跳过 | 避免"保存一次、监听一次、再写一次"的回环 |
| 编码 | 读时记录 BOM 类型与 EOL（`LF`/`CRLF`/混合取多数）；写时原样还原；默认 UTF-8 无 BOM | 编辑器/Windows 工具对 BOM 与 CRLF 敏感；混用会让 git 全文件 diff |
| 尾换行 | 保留原文是否有结尾换行，不擅自增删 | POSIX 工具与部分 linter 依赖此约定 |
| 只读保护 | 文件属性只读 / 目录无写权限 → 写前探测，失败给明确错误码，不重试 | 重试只会刷错误日志 |

### 5.6 双向绑定的边界声明

- **绑定的是"字段 ↔ 节点"，不是"整文件 ↔ 实体"**。一个文件可含多实体，一个实体也可能跨文件（`id` 相同则合并展示，但写回仍落在各自文件）。
- 编辑器内改动在内存中产生 `PendingEdit`，**只有显式保存才落盘**；不做自动写回（可选自动保存仅写 IndexedDB 草稿）。
- 关系图上的编辑（新增/删除关系）必须映射为源文件的具体关系行或 JSON 数组元素，不能只改索引库；否则下次全量扫描会把图上的修改抹掉。**索引永远是文件的投影，不是真相源。**

---

## 6. 性能预算

前提 `[假设]`：3000 个 `.md`、平均 8–12KB（总体约 30MB）；另 50 个"大势力"文件，单文件 0.3–2MB（总体 20–80MB）；机器为 4 核 / 16GB / SSD 的中端开发机。以下为设计预算，P0 阶段必须用真实库校准。

### 6.1 冷启动（首次全量入库）

| 阶段 | Tauri | Electron | Chromium Web (FSA) | 预算归属 |
|---|---|---|---|---|
| 目录遍历 + 过滤（3000 文件） | 0.2–0.6s | 0.4–1.2s | 0.5–1.5s | Rust/主进程/Scanner Worker |
| stat/`getFile` metadata | 0.1–0.4s | 0.2–0.6s | 2–7s（`getFile` 逐目录开销高） | 并发 8，仍受 JS 文件句柄限制 |
| 读取 + hash + 解析 3000 小文件 | 2–5s | 2–5s | 3–8s（无 Worker 时 +30%） | Parser Pool 3 并发 |
| 50 个大势力文件（20–80MB） | 4–10s | 5–12s | 8–20s | 单文件按 1–2MB/s 有效吞吐 |
| IndexedDB 入库（约 3000 实体 + 6000 关系 + 错误） | 0.5–1.5s | 同左 | 0.8–2s | 200–500 条/事务 |
| **合计** | **≈7–17s** | **≈8–20s** | **≈15–40s** | Web 端允许出现"首次耗时"提示 |

结论：冷启动必须**可增量展示**（先出实体列表，关系图后到），不能黑屏等到全部完成。大势力文件优先级低于小文件（小文件先完成可先可用）。

### 6.2 增量刷新（单文件保存）

| 环节 | 预算 |
|---|---|
| 监听事件 → 去抖结算 | 300ms（L1）/1000ms（L2） |
| stat + hash（单文件 10KB） | <5ms |
| 解析 + 入库（1 文件，≤10 实体） | <30ms |
| 关系图局部更新 | <16ms（仅重算受影响节点） |
| **端到端可见** | **<1.5s**（含去抖） |

若单文件改动需要 >150ms，视为实现缺陷而不是"正常性能"。

### 6.3 IndexedDB 事务与分批

| 项 | 策略 | 理由 |
|---|---|---|
| 写入单元 | 一次 `readwrite` 事务覆盖一个 batch 的**多 store**（entities / factions / relations / errors / files） | IDB 事务跨 store 也只有一个提交点，按 store 开事务会翻倍开销 |
| 批量 | 200–500 条记录/事务；大势力文件按实体块切分提交 | 事务过大在异常关闭时回滚成本高；过小则每次事务固定开销占主导 |
| 读取 | 列表分页 50 条，`getAll` 配合 index + `count`；禁止一次性 `getAll` 全库 | 主线程结构化克隆 3000 条会立即超过 50ms 长任务阈值 |
| 索引 | 预建 `entities.name`、`entities.type`、`relations.from/to`、`errors.level/code`、`files.contentHash` | 后建索引会全表扫描；关系图查询必须走复合索引 |
| 主键 | `[libraryId, id]` 复合键 | 多库共用同一 IDB，避免跨库覆盖 |
| 配额 | 库容量预估 = 正文索引 + 解析结果 ≈ 80–150MB；请求 `navigator.storage.persist()` | 未申请持久化时浏览器可能在磁盘紧张时清空整个库 |
| 升级 | `schemaVersion` + 逐版本迁移函数；迁移前导出快照到 OPFS | 迁移失败不可回滚，必须先备份 |

### 6.4 内存上限

| 对象 | 上限 | 超限动作 |
|---|---|---|
| 渲染进程常驻（索引 + 实体对象） | 150MB | 只保留实体摘要与关系边，正文按需从 IDB 取 |
| 正文缓存 | 64MB LRU（约 6000 个 10KB 文件） | 淘汰最久未用；当前编辑文件与 journal 永不淘汰 |
| Parser Worker 单文件缓冲 | 单文件 ≤10MB；大文件分块 4MB | 超过直接拒绝并报 `file_too_large` |
| 事件队列 | 2000 条 | 合并/丢弃明细，转为全量增量扫描 |
| 错误列表 | 500 条内存 + 2000 条持久化 | 按 code 聚合计数 |

### 6.5 UI 长任务与卡顿阈值

| 阈值 | 规则 |
|---|---|
| >50ms 主线程任务 | 视为违规。必须在批边界 `await scheduler.yield()`（降级 `MessageChannel`）让出 |
| 单次渲染 | 列表虚拟化（>200 行启用），关系图节点 >300 时切换 Canvas/聚合视图 |
| 进度更新 | 仅 `requestAnimationFrame` 内更新，节流 100ms；进度条不做逐文件动画 |
| 微任务洪泛 | 禁止 `Promise.all` 解析 3000 文件；改为带并发上限的任务池 |
| 输入延迟 | 扫描/解析期间编辑输入必须仍 <16ms 响应；保存按钮禁用但输入框不禁用 |
| 后台节流 | 页面隐藏时暂停轮询与非必要渲染；恢复后触发一次增量检查 |

---

## 7. 安全与边界

### 7.1 权限模型（FSA）

| 点 | 规则 | 为什么 |
|---|---|---|
| 授权时机 | 只在用户点击"选择文件夹/保存"时调用 `requestPermission`，禁止启动即弹 | 非手势调用会直接抛错，且体验上像骚扰 |
| 权限粒度 | 读、写分别声明；只读模式下不申请 `readwrite` | 最小权限；用户对"可写"更谨慎 |
| 会话恢复 | 启动时对持久化句柄 `queryPermission`；非 `granted` 显示"重新授权"按钮，**不静默失败** | 重启后默认不保留写权限，静默失败会让用户以为保存成功 |
| 失效处理 | `NotFoundError`/`NotAllowedError` 统一映射为 `handle_invalid`，引导重新选择根目录 | 文件被移动/删除/权限被撤销都会触发 |
| 多 Tab | 同一库只允许一个"写入者"标签页：使用 `BroadcastChannel` + `Web Locks` 抢占；非持有者进入只读 | IDB 虽是事务安全，但内存索引与写回队列会分叉 |
| 库根校验 | 每次写前确认目标路径在根句柄下（句柄遍历而非字符串前缀） | 句子柄模型下"路径字符串"不可信 |

### 7.2 路径穿越与符号链接

| 风险 | 规则 |
|---|---|
| `..` 穿越 | 所有相对路径先 `path.posix.normalize`，拒绝以 `..` 开头或包含空段的结果；最终以根句柄逐级 `getDirectoryHandle` 解析，不做字符串拼接 |
| 绝对路径注入 | 前端不接受绝对路径作为写回目标；仅接受 `libraryId + 相对路径` |
| 符号链接 | 桌面端默认 **不跟随**（`lstat` 判 `is_symlink`）：不监听、不扫描、不写回；可选开启"跟随"但必须校验 `realpath` 前缀在库根内 | 否则一个指向 `/` 的软链会让扫描遍历整盘，或写回逃逸出库 |
| 大小写/Unicode 归一 | 路径统一 NFC 归一 + 保留原大小写；Windows 下比较用 `toLowerCase` | macOS HFS+ 大小写不敏感、NFC/NFD 差异会导致"同一文件两条索引" |
| 目录深度/数量 | 深度上限 12，文件数上限 20000；超限提示并停止遍历 | 防止误选家目录/盘根造成假死 |
| 隐藏文件 | 默认跳过 `.` 开头目录（`.git`、`.obsidian`），可在配置中显式包含 | 降低噪音，避免监听第三方工具的内部状态 |

### 7.3 写回失败的数据保全

| 失败点 | 保全策略 |
|---|---|
| 备份写入失败 | **中止写回**（没有备份就不允许覆盖） |
| 临时文件写入失败 | 删除 tmp，原文件未动；报 `write_tmp_failed` |
| rename 失败（跨设备/权限） | 保留 tmp 供人工恢复，原文件未动，提示路径 |
| 直接覆盖失败（Web） | 从 journal 立即尝试恢复原文；恢复失败则把原文内容导出下载，并禁止继续编辑该文件 |
| 写入后 hash 不符 | 视为损坏，立即用 journal 恢复并标记文件 `write_corrupted` |
| 磁盘满 / 配额满 | 预检 `storage.estimate()`；写前剩余 <50MB 时拒绝写回并提示 |
| 断电/崩溃 | 启动时扫描 `*.workbench.tmp` 与 journal 未闭合记录，提示恢复或丢弃 |

**硬规则**：任何写回路径都不允许"先删原文件再写新文件"。删除只能发生在写入成功且校验通过之后（且只删 tmp）。

### 7.4 卸载 / 重挂载的库一致性

| 场景 | 检测 | 动作 |
|---|---|---|
| 同一目录重新挂载（授权恢复） | 句柄可用 + 哨兵 `.workbench/library.json` 的 `libraryId` 一致 | 增量对账（hash 判定），不重建 |
| 目录被替换成另一个库 | 哨兵 `libraryId` 不一致 | 不自动接管；提示"检测到不同库"，允许新建独立 `libraryId` 命名空间 |
| 哨兵缺失（用户拷贝了目录） | 无 `.workbench/library.json` | 视为"未初始化库"；初始化时写哨兵，**不覆盖任何 md** |
| 目录整体移动/重命名（桌面） | 旧路径不可达，新路径内容 hash 与旧索引大量吻合 | 提供"迁移库"操作：以内容 hash + 相对路径匹配，保留用户标注；不自动猜测 |
| 文件被批量删除 | 相对索引缺失 >30% 文件 | 弹二次确认后再软删除；防止误挂载空目录导致"全库消失" |
| schema 升级 | `schemaVersion` 不一致 | 迁移前导出快照；迁移失败保留旧库可回退 |

`.workbench/` 目录只存哨兵与缓存配置，**不存用户正文备份**（备份在 IDB）；该目录默认加入忽略规则，不参与扫描。若用户不希望污染库根，可改为"库根同级隐藏目录"，但需要用户在初始化时确认——默认放在根内是为了让库可整体搬迁。

---

## 8. 接口契约

> 以下仅为类型声明，不含实现。所有时间戳为 ISO 8601 字符串，路径为相对库根的 POSIX 路径（`/` 分隔，NFC 归一）。

### 8.1 `FileSystemAdapter`

```ts
export type RuntimeTarget = 'tauri' | 'electron' | 'web-fsa' | 'web-snapshot' | 'mobile';

export interface AdapterCapabilities {
  target: RuntimeTarget;
  /** 文件夹选择能力；移动端为 'unsupported' */
  folderPick: 'native' | 'unsupported';
  recursiveRead: boolean;
  /** 静默监听能力：native（notify/chokidar）/ polling（仅元数据轮询）/ none */
  silentWatch: 'native' | 'polling' | 'none';
  /** 写回能力：native / permission-regrant（每次会话需手势重授权）/ none */
  writeBack: 'native' | 'permission-regrant' | 'none';
  persistentHandle: boolean;
  /** 是否支持 temp+rename 原子替换；Web FSA 为 false */
  atomicReplace: boolean;
  maxFileBytes: number;
}

export interface FileStat {
  size: number;
  mtimeMs: number;
  isSymlink: boolean;
}

export interface DirEntryInfo {
  path: string;                  // 相对路径
  kind: 'file' | 'dir';
  stat?: FileStat;               // kind='file' 时必填
}

export interface LibraryRoot {
  libraryId: string;             // 稳定标识；桌面=rootRealPath 的哈希，Web=哨兵 libraryId
  displayName: string;
  runtime: RuntimeTarget;
  handle?: FileSystemDirectoryHandle; // 仅 web-fsa
  realPath?: string;                  // 仅 tauri/electron
}

export type PermissionState = 'granted' | 'denied' | 'prompt';

export interface ReadTextResult {
  text: string;                  // 已剥离 BOM
  eol: 'lf' | 'crlf' | 'mixed';
  bom: 'none' | 'utf8' | 'utf16le';
  encoding: 'utf-8' | 'unknown'; // unknown 表示解码出现替换字符，禁止写回
  contentHash: string;           // SHA-256（小写十六进制）
  stat: FileStat;
}

export interface WriteOptions {
  expectedHash: string;          // 冲突基线；写前若磁盘 hash 不符必须失败
  preserveEol: boolean;          // 默认 true
  backupFirst: boolean;          // Web 端强制 true
  atomic: boolean;               // 仅 capabilities.atomicReplace=true 时可为 true
}

export type WriteErrorCode =
  | 'permission_denied' | 'permission_regrant_required'
  | 'stale_content'               // 磁盘 hash 与 expectedHash 不符
  | 'encoding_unsupported' | 'readonly'
  | 'disk_full' | 'quota_exceeded'
  | 'tmp_failed' | 'rename_failed' | 'verify_failed'
  | 'handle_invalid' | 'aborted';

export type WriteResult =
  | { ok: true; newHash: string; newStat: FileStat; usedAtomic: boolean; backupId?: string }
  | { ok: false; code: WriteErrorCode; message: string; originalIntact: boolean; backupId?: string };

export type FsEventKind = 'added' | 'changed' | 'removed' | 'renamed';

export interface RawFsEvent {
  path: string;
  kind: FsEventKind;
  oldPath?: string;              // kind='renamed' 时
  atMs: number;
  origin: 'external' | 'self';   // 由适配器回环抑制后标注
}

export interface WatchOptions {
  debounceMs: number;            // L1，默认 300
  maxBatchMs: number;            // L2，默认 1000
  maxBatchEvents: number;        // 默认 2000，超出降级为全量增量扫描
  ignore: string[];              // 已编译的忽略规则
}

export interface WatchHandle {
  id: string;
  close(): Promise<void>;
}

export interface FileSystemAdapter {
  readonly capabilities: AdapterCapabilities;

  /** 选择库根；用户取消返回 null */
  pickRoot(): Promise<LibraryRoot | null>;
  /** 从持久化句柄/路径恢复库根；失效返回 null，不抛异常 */
  restoreRoot(libraryId: string): Promise<LibraryRoot | null>;
  /** 查询权限，不弹窗 */
  queryPermission(root: LibraryRoot, mode: 'read' | 'readwrite'): Promise<PermissionState>;
  /** 申请权限；调用方保证处于用户手势调用栈内 */
  requestPermission(root: LibraryRoot, mode: 'read' | 'readwrite'): Promise<PermissionState>;
  /** 释放句柄引用（不删除任何文件） */
  releaseRoot(root: LibraryRoot): Promise<void>;

  /** 单层目录列举；递归由 Scanner 自行控制（便于分批与中断） */
  list(root: LibraryRoot, dirPath: string, opts?: { includeHidden?: boolean }): Promise<DirEntryInfo[]>;
  stat(root: LibraryRoot, path: string): Promise<FileStat>;
  readText(root: LibraryRoot, path: string): Promise<ReadTextResult>;
  readChunk(root: LibraryRoot, path: string, offset: number, length: number): Promise<ArrayBuffer>;

  writeText(root: LibraryRoot, path: string, content: string, opts: WriteOptions): Promise<WriteResult>;

  /** 仅当 silentWatch='native' 时可用；polling/none 返回 null */
  watch(
    root: LibraryRoot,
    opts: WatchOptions,
    onBatch: (events: RawFsEvent[], batchId: string) => void
  ): Promise<WatchHandle | null>;
  unwatch(handle: WatchHandle): Promise<void>;
}
```

### 8.2 `SyncEvent` 与状态机

```ts
export type SyncPhase =
  | 'idle'          // 无任务
  | 'scanning'      // 遍历目录、取 metadata
  | 'diffing'       // 路径差 + size/mtime + hash 判定
  | 'parsing'       // Parser Pool 执行
  | 'committing'    // IDB 批量提交
  | 'reconciling'   // 与磁盘对账（重挂载/大批量删除/迁移）
  | 'paused'        // 用户暂停或配额不足
  | 'error';        // 需要人工介入（库不可读等）

export type SyncTrigger = 'startup' | 'watch' | 'poll' | 'manual' | 'retry' | 'remount';

export interface SyncProgress {
  scanned: number;
  totalKnown: number | null;   // 扫描中未知则为 null
  changed: number;
  parsed: number;
  committed: number;
  errors: number;
}

export interface SyncState {
  libraryId: string;
  phase: SyncPhase;
  runId: string | null;
  progress: SyncProgress;
  startedAt: string | null;
  lastError?: { code: string; message: string };
}

export type SyncEvent =
  | { type: 'sync/started';   runId: string; trigger: SyncTrigger; at: string }
  | { type: 'sync/phase';     runId: string; phase: SyncPhase; at: string }
  | { type: 'sync/progress';  runId: string; progress: SyncProgress }
  | { type: 'sync/fileSettled'; runId: string; path: string;
      status: 'parsed' | 'skipped' | 'failed' | 'deleted';
      contentHash?: string; errorIds?: string[] }
  | { type: 'sync/committed'; runId: string;
      counts: { entities: number; factions: number; relations: number; errors: number } }
  | { type: 'sync/aborted';   runId: string; reason: 'superseded' | 'user' | 'fatal' }
  | { type: 'sync/failed';    runId: string; error: ParseErrorRecord }
  | { type: 'sync/idle';      libraryId: string; at: string };
```

允许的状态迁移（其余一律视为实现缺陷）：

| 当前 | 允许去往 | 触发 | 约束 |
|---|---|---|---|
| `idle` | `scanning` | startup/watch/poll/manual/remount | 每次进入生成新 `runId` |
| `scanning` | `diffing` / `aborted` | 扫描完成 / 新 run 抢占 | 中断只在批边界 |
| `diffing` | `parsing` / `idle` | 有变更 / 无变更 | 无变更需发 `sync/idle` |
| `parsing` | `committing` / `aborted` / `error` | 批就绪 / 抢占 / 库不可读 | 单文件错误不进入 `error` |
| `committing` | `parsing` / `idle` / `paused` | 还有批次 / 完成 / 配额不足 | 事务失败重试一次 |
| `reconciling` | `idle` / `paused` / `error` | 对账完成 / 需用户确认 / 根失效 | 批量删除必须二次确认 |
| 任意 | `aborted` → `idle` | 用户取消 | 已提交部分不回滚 |
| 任意 | `error` | fatal | 仅库级故障 |

### 8.3 `ParserRequest` / `ParserResponse`（Worker 消息）

```ts
export interface FileRef {
  libraryId: string;
  path: string;
  contentHash: string;      // 扫描阶段已计算；解析阶段复核
  size: number;
}

export interface ParseOptions {
  parseVersion: string;     // 解析器版本，写入索引以触发失效重解析
  includeLowConfidence: boolean; // 是否产出 P3 启发式结果，默认 false
  maxEntitiesPerFile: number;    // 默认 500，超出报 entity_limit
}

export type ParserRequest =
  | { kind: 'parse-file'; requestId: string; runId: string; file: FileRef; options: ParseOptions }
  | { kind: 'parse-text'; requestId: string; runId: string; file: FileRef; text: string; options: ParseOptions }
  | { kind: 'cancel'; runId: string }        // 仅取消未开始的任务
  | { kind: 'ping' };

export interface ParsedEntity {
  id: string;                // frontmatter/JSON 的 id，否则 slug(相对路径)#n
  name: string;
  type: 'character' | 'faction' | 'location' | 'item' | 'unknown';
  source: 'frontmatter' | 'json' | 'heading' | 'heuristic';
  confidence: 'high' | 'medium' | 'low';
  factionId?: string;
  attributes: Record<string, string | number | boolean | string[]>;
  tags: string[];
  anchors: WriteAnchor[];     // 与 5.2 同构，供写回定位
}

export interface ParsedFaction {
  id: string;
  name: string;
  source: ParsedEntity['source'];
  attributes: Record<string, string | number | boolean | string[]>;
  memberRefs: Array<{ entityId?: string; name?: string }>;
  anchors: WriteAnchor[];
}

export interface ParsedRelation {
  fromId: string;
  toId?: string;              // 目标已解析时存在
  targetName?: string;        // 目标未解析时保留名称，入库后二次绑定
  type: 'member_of' | 'ally' | 'enemy' | 'family' | 'link' | 'custom';
  weight?: number;            // 0–1，用于图布局/强弱
  evidence: { nodeKind: WriteAnchor['nodeKind']; line: number; raw: string };
}

export interface ParseStats {
  elapsedMs: number;
  blocksScanned: number;
  entitiesProduced: number;
  relationsProduced: number;
  warnings: number;
}

export type ParserResponse =
  | { kind: 'parsed'; requestId: string; runId: string; file: FileRef;
      contentHash: string; eol: 'lf' | 'crlf' | 'mixed'; encoding: 'utf-8' | 'unknown';
      entities: ParsedEntity[]; factions: ParsedFaction[]; relations: ParsedRelation[];
      errors: ParseErrorRecord[]; stats: ParseStats }
  | { kind: 'failed'; requestId: string; runId: string; file: FileRef; error: ParseErrorRecord }
  | { kind: 'cancelled'; runId: string }
  | { kind: 'pong' };
```

约定：Parser 不读写 IndexedDB、不访问文件系统之外的资源；`parse-text` 仅服务编辑器实时预览，其结果**不入库**，入库只走 `parse-file`（以磁盘内容为准，避免预览态覆盖磁盘真相）。

### 8.4 `WorldRepository`

```ts
export interface EntityRecord extends ParsedEntity {
  libraryId: string;
  filePath: string;
  contentHash: string;
  revision: number;
  createdAt: string;
  updatedAt: string;
  deletedAt?: string;        // 软删除
}

export interface RelationRecord extends ParsedRelation {
  libraryId: string;
  relationId: string;        // 稳定 id：hash(fromId + type + toId/targetName)
  filePath: string;
  contentHash: string;
  deletedAt?: string;
}

export interface FactionRecord extends ParsedFaction {
  libraryId: string;
  filePath: string;
  contentHash: string;
  revision: number;
  deletedAt?: string;
}

export interface FileRecord {
  libraryId: string;
  path: string;
  contentHash: string;
  size: number;
  mtimeMs: number;
  parseVersion: string;
  parsedAt: string;
  status: 'ok' | 'error' | 'skipped' | 'deleted';
}

export interface Page<T> {
  items: T[];
  total: number;
  nextOffset: number | null;
}

export interface EntityQuery {
  libraryId: string;
  text?: string;             // 名称/属性模糊匹配
  type?: ParsedEntity['type'];
  factionId?: string;
  tag?: string;
  includeDeleted?: boolean;
  offset: number;
  limit: number;             // 上限 200
}

export interface RelationQuery {
  libraryId: string;
  fromId?: string;
  toId?: string;
  type?: ParsedRelation['type'];
  includeDeleted?: boolean;
  offset: number;
  limit: number;
}

export interface CommitBatch {
  libraryId: string;
  runId: string;
  files: FileRecord[];
  entities: EntityRecord[];
  factions: FactionRecord[];
  relations: RelationRecord[];
  errors: ParseErrorRecord[];
  /** 本批需移除的旧记录（由文件重解析或删除产生） */
  removeEntityIds?: string[];
  removeRelationIds?: string[];
  removeErrorIds?: string[];
}

export interface CommitResult {
  committed: boolean;
  counts: { files: number; entities: number; factions: number; relations: number; errors: number };
  durationMs: number;
}

export interface WriteJournalEntry {
  journalId: string;
  libraryId: string;
  filePath: string;
  beforeContent: string;
  beforeHash: string;
  afterHash: string;
  createdAt: string;
  restoredAt?: string;
}

export interface WorldRepository {
  open(libraryId: string): Promise<void>;
  close(libraryId: string): Promise<void>;

  /** 单事务提交一个批次；实现必须保证全成功或全失败 */
  commit(batch: CommitBatch): Promise<CommitResult>;

  getEntity(libraryId: string, id: string): Promise<EntityRecord | null>;
  queryEntities(query: EntityQuery): Promise<Page<EntityRecord>>;
  queryRelations(query: RelationQuery): Promise<Page<RelationRecord>>;
  /** 关系图邻居查询；depth ≤ 3，limit ≤ 1000 */
  getNeighbors(libraryId: string, id: string, depth: number, limit: number): Promise<{
    entities: EntityRecord[]; relations: RelationRecord[];
  }>;

  getFile(libraryId: string, path: string): Promise<FileRecord | null>;
  listFiles(libraryId: string, status?: FileRecord['status'], offset?: number, limit?: number): Promise<Page<FileRecord>>;

  queryErrors(libraryId: string, opts: {
    level?: ParseErrorRecord['level']; code?: string; filePath?: string;
    offset: number; limit: number;
  }): Promise<Page<ParseErrorRecord>>;
  dismissError(libraryId: string, errorId: string): Promise<void>;

  /** 写回前备份；返回 backupId，失败则必须抛错以阻止写回 */
  journalWrite(entry: Omit<WriteJournalEntry, 'journalId'>): Promise<string>;
  listJournal(libraryId: string, limit: number): Promise<WriteJournalEntry[]>;
  restoreJournal(libraryId: string, journalId: string): Promise<{ restored: boolean; content?: string }>;

  getMeta<T>(libraryId: string, key: string): Promise<T | null>;
  setMeta<T>(libraryId: string, key: string, value: T): Promise<void>;

  /** schema 迁移；调用前必须先导出快照 */
  migrate(libraryId: string, targetVersion: number): Promise<void>;
  clearLibrary(libraryId: string): Promise<void>;
  exportLibrary(libraryId: string): Promise<Blob>;
  importLibrary(libraryId: string, blob: Blob): Promise<void>;
}
```

补充约定：`commit` 内的 `remove*` 只做软删除；真正的物理清理由后台维护任务在 24h 后执行，且保留关系与错误的级联规则在仓库层集中实现，禁止各调用方自行删边。

---

## 9. 实现期最易坍塌的三个点

| 排名 | 坍塌点 | 典型失败表现 | 约束建议（必须写进代码评审清单） |
|---|---|---|---|
| 1 | **移动端/浏览器端被承诺了写回与监听** | 上线后 iOS 打不开目录、Android 点保存无反应、Web 端"同步中"永远不更新 | 能力矩阵驱动 UI：`capabilities` 为唯一开关；`writeBack !== 'native'` 时不渲染"保存到文件夹"；`silentWatch === 'none'` 时不渲染"监听中"；移动端仅走快照导入/导出，并在 P0 用真机验收 |
| 2 | **写回定位与冲突处理被简化** | 保存到错误字段、覆盖用户在 VSCode 的修改、CRLF 文件被整篇改写、Web 端写到一半断电丢内容 | 写回必须走 `WriteAnchor + baseHash` 双校验；禁止全文 `stringify`；禁止无备份覆盖；diff 超阈值强制确认；对 CRLF/BOM 做往返测试（读→写→逐字节 diff = 0） |
| 3 | **监听回环与增量判定失真** | 自己保存后全库重解析、关系图闪烁；`git checkout` 后旧数据不更新；批量导入卡死 10 分钟 | 四道回环闸门（空写短路/自写指纹/路径锁/事件匹配）必须全上；增量顺序固定为路径差→size/mtime→hash；单批 >2000 事件降级为一次全量增量扫描；所有监听过滤在 Rust/主进程完成 |

补充两个次级风险（不列为前三，但需在排期里预留）：

- **IndexedDB 配额与迁移**：未申请 `persist()` 时浏览器可整库清空；迁移前必须导出快照，禁止无备份升级。
- **大势力文件把主线程拖死**：单文件 >5MB 必须走分块读取 + 实体块切分，且 Parser 侧设 30s 超时。

### 9.1 P0 验收口径（用于判断"是否可进入实现"）

| 项 | 验收标准 |
|---|---|
| 能力矩阵 | 6 端逐项手工验证，与 1.1 表一致；移动端不出现写回/监听入口 |
| 冷启动 | 3000 小文件 + 50 大文件在目标机型达到 6.1 预算区间；主线程无 >50ms 任务（Performance 面板采样 3 次） |
| 增量 | 单文件保存端到端 <1.5s；连续 20 次保存无重复解析、无回环 |
| 写回 | 重复键、多行值、代码块内 `#`、CRLF、BOM、含冒号值 6 类用例逐字节往返一致 |
| 冲突 | 外部改同一字段 → 不写盘 + 三栏冲突；外部改其它字段 → 自动合并且保留双方改动 |
| 容错 | 注入 20 个畸形文件后整库仍可用，错误列表定位到行号，修正后告警自动消失 |
| 恢复 | 写入过程中杀进程，重启后可恢复原文；`.workbench.tmp` 有明确处理路径 |
| 多 Tab | 第二个标签页进入只读并提示，不出现双写 |

