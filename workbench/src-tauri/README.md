# Tauri 桌面壳 · 准备阶段骨架

> 状态：**未编译**。本机没有 Rust 工具链（见文末探针），本轮只落设计骨架与命令面，不接构建、不改 package.json。
> 目录内文件：`Cargo.toml`、`build.rs`、`tauri.conf.json`、`capabilities/default.json`，以及 `src/main.rs`（装配）、`src/paths.rs`（路径与 scope 边界）、`src/library.rs`（库根与递归扫描）、`src/document.rs`（读取与原子写回）、`src/watch.rs`（notify 监听与攒批）。

## 1. 命令面（前端 → Rust）

| 命令 | 入参 | 出参 | 说明 |
| --- | --- | --- | --- |
| `pick_library_root` | — | `LibraryRef \| null` | 原生选目录，取消返回 null；不能在主线程阻塞，故为 async command |
| `open_library` | `rootPath` | `LibraryRef` | 规范化真实路径并注册；`libraryId = lib-<sha256(rootPath)[0..16]>`，重启后可用同路径复原 |
| `scan_library` | `libraryId` | `FileEntry[]` | 递归遍历（深度 32、不跟随符号链接、跳过隐藏目录与 node_modules/dist/build/coverage），排序后返回 |
| `read_document` | `libraryId, path` | `ReadFileResult` | 剥离 BOM、UTF-8 校验、EOL 检测、`contentHash` = 剥离 BOM 后文本的 SHA-256（与 `textCodec.hashText` 对齐） |
| `write_document` | `libraryId, {path, expectedHash, text, meta}` | `FileEntry` | `expectedHash` 不符直接 `stale_content`；同目录 `.<name>.<uuid>.tmp` → `sync_all` → `rename` 原子替换 |
| `watch_library` | `libraryId` | `watchId` | `notify` 递归监听；每个库根仅一个监听器，`watchId === libraryId` |
| `unwatch_library` | `libraryId` | `void` | 移除即 drop，监听线程收到 `Disconnected` 后退出 |

**作用域模型**：前端永远不传绝对路径。Rust 侧持有 `libraryId → canonical root` 映射，所有路径参数走 `safe_join`（拒绝绝对路径、`..`、`NUL`、越界）。这是比“前端传 root + path”更硬的边界。

**事件**：`fs:batch`，载荷 `{ watchId, events: [{path, kind: 'added'|'changed'|'removed', origin: 'external'|'self', atMs}] }`。
去抖 300 ms、最长攒批 1000 ms、单批上限 2000 条；自写窗口 1.5 s，`write_document` 成功后登记相对路径，事件到达时消费一次并标 `self`。路径统一 POSIX 小写（Windows 不区分大小写）。

## 2. 注入方案：`src/fs/runtime.ts`

当前代码里 `FileSystemAdapter` 只存在于 [contracts.ts](../src/fs/contracts.ts)，**没有任何实现被接线**：`useMountSource` 直接调 `fsa.ts` 的 handle 函数，`detectFsCapabilities` 也没有 tauri 分支。因此 Tauri 不是“换一个实现”，而是先补运行时解析层：

```ts
// src/fs/runtime.ts（下轮新增）
import { detectFsCapabilities } from './capability';
import { createTauriAdapter } from './tauriAdapter';
import { createWebFsaAdapter } from './webFsaAdapter';

export function resolveRuntime() {
  if (isTauriRuntime()) {
    return {
      adapter: createTauriAdapter(),
      caps: {
        target: 'tauri',
        folderPick: 'native',
        recursiveRead: true,
        silentWatch: 'native',
        writeBack: 'native',
        persistentHandle: true,
        atomicReplace: true,
        maxFileBytes: 10 * 1024 * 1024,
      } as const,
      reason: 'Tauri 桌面端：原生目录、原子写回、notify 变更监听',
    };
  }
  return createWebFsaAdapter(); // 包装现有 fsa.ts，保持现有行为
}
```

四个关键能力值的依据：

| 能力 | 值 | 依据 |
| --- | --- | --- |
| `folderPick` | `'native'` | `tauri-plugin-dialog` 原生目录选择，无需手势重授权 |
| `silentWatch` | `'native'` | `notify` 递归监听 + 300 ms 去抖，非轮询 |
| `writeBack` | `'native'` | Rust 进程直接写盘，不受浏览器权限会话约束 |
| `atomicReplace` | `true` | 同目录 temp + `rename`，iOS/移动端不适用故仅在 tauri 置真 |

其余：`target: 'tauri'`、`recursiveRead: true`、`persistentHandle: true`（rootPath 持久化即可复原）、`maxFileBytes` 暂沿用 10 MiB，避免两端行为分叉。

## 3. 契约缺口（需要批准后才能动）

| # | 位置 | 问题 | 最小改法 |
| --- | --- | --- | --- |
| 1 | `contracts.ts` `LibraryRoot.target` | 联合类型只有 `web-fsa \| web-snapshot \| mobile`，装不下 tauri | 改为引用 `RuntimeTarget`（已含 `'tauri'`） |
| 2 | `contracts.ts` `openLibrary` | 只接受 `FileSystemDirectoryHandle \| null`，桌面端只有路径 | 放宽为 `FileSystemDirectoryHandle \| string \| null` |
| 3 | `contracts.ts` `watch` / `WatcherHandle` | 只有 `close()`，没有事件回调，`fs:batch` 无处投递 | 扩为 `watch(root, onBatch: (events) => void)` |
| 4 | `domain/types.ts` `MountRecord.kind` | 只有 `'fsa' \| 'snapshot'`，UI 与写回分支都按 kind 判断 | 增加 `'tauri'` 与可选 `rootPath`；IDB 无需迁移 |
| 5 | `services/writeback.ts` | 硬编码 `getFileHandleByPath` + `writeFileText` | 改走 adapter；journal-first 与回滚逻辑保留在 TS |

契约被标注为 frozen，本轮不动。缺口 1–3 不补，Tauri 适配器只能“绕开契约”另起一套，会直接违背架构文档第 8 章。

## 4. 接通顺序

**S1 工具链（需用户批准）**
1. `winget install Rustlang.Rustup` 或下载 rustup-init.exe；`rustup default stable-x86_64-pc-windows-msvc`。
2. VS Build Tools 2022 + “使用 C++ 的桌面开发”（MSVC v143 + Windows SDK）。WebView2 免装，本机已存在。
3. 验证：`rustc -V`、`cargo -V`、`rustup show`、`cargo install tauri-cli --version "^2"`（或直接用 npm CLI）。

**S2 桌面壳首次跑通（需批准改 package.json + 一次 npm install）**
- devDependencies 增 `"@tauri-apps/cli": "^2"`；scripts 增 `"tauri": "tauri"`、`"desktop:dev": "tauri dev"`、`"desktop:build": "tauri build"`。
- 生成图标：`npm run tauri icon <源图>`（当前 `bundle.icon` 指向 `icons/icon.ico`，该文件尚不存在，缺了必然构建失败）。
- 首次 `cargo check` 重点核对：`tauri-plugin-dialog` 的 `FilePath::into_path()` 返回值、`notify 8` 的 `EventKind` 变体、`Emitter::emit` 事件名 `fs:batch` 是否合法。
- Vite `server.strictPort` 为 `false`，端口 5273 被占用时会漂移，Tauri 的 `devUrl` 会白屏——下一轮建议改 `strictPort: true`（改 vite.config.ts 需另批）。

**S3 适配器落地（需批准改契约 + 写回链路）**
1. `src/fs/tauriBridge.ts`：`isTauriRuntime()`（检测 `window.__TAURI_INTERNALS__`）+ `invoke` 薄封装（避免本轮就引 `@tauri-apps/api`）。
2. `src/fs/tauriAdapter.ts`：实现 `FileSystemAdapter`；`scanFiles` 把 `scan_library` 的全量数组按 500 条切批产出 `AsyncIterable`；`watch` 订阅 `fs:batch` 并转成 `RawFsEvent`。
3. `src/fs/runtime.ts`：按上文注入；`useMountSource` 改为按 `caps.target` 分支，`MountPanel` 的 kind 文案同步。
4. `services/syncFsa.ts` 抽出 `syncLibrary(adapter)`（复用 `buildSyncBundle` / `syncRecords`），handle 版与 tauri 版共用 diff+hash 判定。
5. `services/writeback.ts` 改为 adapter 调用，`WritePayload` 原样传入期望哈希。

**S4 第一个可验证里程碑 M1：外部改文件 1 秒内自动刷新**
1. `npm run desktop:dev`，挂载 `samples/`。
2. 外部制造变更：`Add-Content 'samples\<某文件>.md' "`n<!-- probe -->"`。
3. 断言：≤1 s 内文档列表 mtime/size 与编辑器内容更新；`fs:batch` 该事件 `origin=external`；只触发一次增量解析，无重复 `parse_errors`。
4. 反向断言：在工作台内写回一次，只出现一条 `origin=self`，且不再回环刷新第二次。
5. 失败判定：监听回调静默、路径串大小写不一致、rename 事件被当成 removed。

## 5. 风险点

1. **契约 frozen 与 tauri 不兼容**（缺口 1–3）：这是本轮最大阻塞项，需先批准改 `contracts.ts`。
2. **同一 workbench 目录有并行会话**：`package.json`、`package-lock.json`、`vite.config.ts` 一律未动；下一步任何 npm 操作必须与该会话串行。
3. **Windows 路径**：中文目录名（本仓库路径含“创世记”）走 UTF-8 无问题；但 canonical 路径带 `\\?\` 前缀，UI 展示与持久化要统一处理。junction/符号链接越界目前仅靠 canonicalize + 前缀比较，未覆盖挂载点替换。
4. **notify 在 Windows 的事件噪声**：一次保存常产生多事件，重命名拆成两个路径；本轮 rename 统一按 `changed` 上报，下一轮需做 (oldPath,newPath) 配对。
5. **网络盘 / OneDrive 占位文件**：notify 可能完全失效，必须按设计文档降级为手动刷新，不能假装实时。
6. **回环抑制**：仅靠 1.5 s 自写窗口，外部工具在同一窗口内改同一文件会被误吞；要求叠加内容哈希比对（S3 已在 diff 层保留 hash 校验）。
7. **图标与签名缺失**：无 `icons/icon.ico` 无法 bundle；未做代码签名会在首次运行触发 SmartScreen。

## 6. 本机探针（原始结果）

| 项 | 结果 |
| --- | --- |
| `rustc --version` | 不存在（命令未被识别） |
| `cargo --version` | 不存在 |
| `rustup show` | 不存在；`%USERPROFILE%\.cargo`、`.rustup` 均无 |
| MSVC / VS Build Tools | `vswhere -products *` 返回 `[]`，无 C++ 工具链 |
| WebView2 Runtime | **已安装** `C:\Program Files (x86)\Microsoft\EdgeWebView\Application\156.0.4314.58\msedgewebview2.exe`（ProductVersion 156.0.4314.58） |
| Node / npm | v24.20.0 / 11.19.0 |
| OS | Windows 11 Pro 10.0.26200 |

安装体积预估：rustup-init 约 10 MB 下载；stable-msvc 工具链落盘约 300–400 MB；VS Build Tools“C++ 桌面开发”约 2–3 GB（下载 1–1.5 GB）。WebView2 不需要再装。
