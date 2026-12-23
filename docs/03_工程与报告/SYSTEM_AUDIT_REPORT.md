# SYSTEM_AUDIT_REPORT · 当前只读审计

> 审计基准：2026-12-21 代码与测试；文档整理复核：2026-12-22，收尾复核：2026-12-23（后端回归重跑 **694 passed**）。结论是静态扫描、真实路由枚举和完整后端测试的组合，不是前端/公网/桌面端全栈认证。

## 1. 审计范围与方法

| 范围 | 方法 |
|---|---|
| Flask 注册 | 读取 app.py、routes/__init__.py，并以真实 `app.url_map` 枚举复核 |
| 后端结构 | 扫描 runtime、四域、routes、services、features、config 和 tests |
| 数据 | 只读列出 `backend/data/runtime/virtual_being_v2/` 当前文件名，不改内容 |
| 新角色链路 | 核对 seed、character_life、prompts、co_presence、scenes、qyc_seed 和 world_clock 名单 |
| 测试 | 在 `backend/` 执行 `python -m pytest tests/ -q -p no:cacheprovider` |
| 外部模块 | 只读盘点 tools、sdk、godot、workbench 文件与关键入口 |
| 文档 | 分类当前权威、需重写、重复/过时归档；移动而非删除 |

未执行：前端构建/E2E、SDK 重建安装、Godot 启动、workbench/Tauri 构建、公网部署、性能/并发测试。

## 2. 核心事实

### 2.1 路由

- 真实 URL 规则：**47 条**。
- 其中 **44 个业务 API**，另外 3 条是 `/`、`/<path:filename>` 和 `/api/<path:subpath>`。
- 当前业务蓝图：auth、chat_v2、char_chat、state_v2、export、import_text、rules、matrix、world_archive、world_clock。
- V1 路由导入/注册被注释，旧 `/api/chat`、`/api/state`、`/api/group_chat` 等不属于当前可用接口。
- 矩阵实际为 `/api/world/matrix/compose` 和 `/api/world/generate_from_matrix`，没有 `/api/matrix/*` 当前前缀。

### 2.2 运行时与四域

- `backend/orchestrator.py` 是兼容重导出。
- `runtime/factory.py` 组装四域和支撑服务。
- `runtime/orchestrator.py` 是用例门面。
- `runtime/chat_pipeline.py` 与 `stages.py` 是真实对话链。
- FeatureRegistry 按依赖执行阶段；实际 forward stages 每轮按 user-char/char-char 构造，不只看 `_default_registry`。
- `backend/cognition/` 是现役 V2 认知域；旧认知代码在 `_archived_v1/lengxufan_core/cognition/`。

### 2.3 功能与数据

- `features/` 有 **34 个功能子目录**，顶层 `features/__init__.py` 不另计。
- 配置有 **34 份根级 JSON**，另有 `character_life/` **10 份 JSON**。
- 当前运行时目录实际有 **16 份文件**；其他 JSON/JSONL 由功能按需创建。
- world_clock 状态主要在 `scene.json`；world_autonomy 无独立运行时文件。
- character_life/scenes/world_clock/world_autonomy 的静态输入位于 config，不能与 runtime 状态混写。
- prompts/characters 当前只有 default、lengxufan、huangjingyun 三份，不是 8 份。

### 2.4 角色与场景

- seed 含 8 个 AI、`user:demo`、`item:plastic_knife`。
- 8 人中文名以 seed 为准：冷旭帆、黄景云、叶清辞、陆华望、陆华希、秦狐戏、冉昭然、向云舟。
- co_presence 的 307 室、食堂、图书馆、操场成员均含当前 8 人。
- qyc_seed 初始化 28 个团队 pair + 8 个用户 pair；已有 pair 不覆盖，不写 events。
- world_clock 仍有显式 8 人 ID 列表，新增角色需同步处理。

### 2.5 测试结果

```text
694 passed in 337.34s
```

2026-12-23 复核重跑结果；同日早前一轮曾出现 `693 passed, 1 error`（临时目录 `os.replace` 的 `WinError 5`），重跑恢复，属环境噪声，处理见 TROUBLESHOOTING §13。

执行目录为 `backend/`，目标限定 `tests/`，并禁用 cacheprovider。根目录全树收集可能进入 `_archived_v1`，不属于有效基线。

## 3. 审计发现与当前处置

| 发现 | 严重性或影响 | 当前处置 |
|---|---|---|
| 旧文档仍描述双 runtime、V1 聊天和旧前端 | 误导修改入口 | 已重写权威文档并归档旧稿 |
| API 文档曾含未注册路由 | 调用 404、错误联调 | 已按 44 个真实 API 重写 |
| interpretations 直读 paths.V2_DATA_DIR | 自定义数据目录联调有例外 | 已在 API_CONTRACT/TROUBLESHOOTING 明示；代码待后续处理 |
| world_clock 角色 ID 显式列表 | 新角色接入易漏 | 已在 ADD_NEW_CHARACTER 明示 |
| 无后台 world_clock 线程 | start 不等于自动持续 tick | 已在架构/API/排错文档明示 |
| tools 多数仍指向 V1 | 旧脚本产生假失败或误导 | TOOLS_MAP 标为历史，当前只用 pytest 基线 |
| Godot 仍请求 `/api/chat` | 与当前后端不兼容 | GODOT_MAP 标骨架/未验证 |
| SDK 是独立旧式实现且 README 缺失 | 不能视为 V2 SDK 或保证重建 | SDK_MAP 标骨架/未验证 |
| workbench 是独立 Markdown 工具 | 不能当作 Flask 世界权威 | WORKBENCH_ARCH 明确边界，构建待核实 |
| 多文件状态无单一事务 | 故障恢复需要 SOP | 列入工程债与备份/恢复待办 |
| 多个服务端路径/文件写 API | 公网暴露前需要权限治理 | 标为公网阻塞项，不在文档中宣称生产就绪 |

## 4. 文档处置结果

### 保留并重写

- 根 README、docs/README。
- 00_核心指南 7 份。
- 01_架构与接口 5 份当前权威文档。
- 02_模块地图 4 份状态文档。
- 03_工程与报告 4 份当前文档。
- 新增 04_开发日记/2026-12-21.md。
- 2026-12-23 收尾新增 `01_架构与接口/FILE_INDEX.md`（文件级索引），并在根 README、docs/README、BACKEND_MAP、05_文件夹构件说明、ENGINEERING_STATUS_REPORT 接入导航。

### 归档

11 份旧架构、夜班报告、旧 UX/测试报告、SDK 手册副本和 workbench 原始设计稿移入 `_legacy`。旧开发日记、QYC_暗黑文和 _status 保持原址原内容。

## 5. 未覆盖与待核实

- 前端源码与后端 44 API 的完整端到端咬合。
- 前端、workbench 的 lint/typecheck/build/smoke 当前结果。
- SDK 干净环境构建与安装。
- Godot 编辑器运行和 V2 迁移。
- 多用户权限、公网暴露、并发写、长时自转、性能与容量。
- 真实模型供应商的持续可用性和成本。
- 文档中未来如出现未由代码/命令验证的项目，应标“待核实”，不得由历史报告补齐想象。

## 6. 文档 vs 代码对照复核（2026-12-23）

复核方式：重新扫描实际目录树与路由装饰器，逐条比对文档所述数字/路径，不修改任何代码、配置、测试或运行时数据。

### 6.1 已对齐（文档与代码一致，无需改动）

| 核对项 | 代码实测 | 文档 |
|---|---|---|
| 业务 API 数量 | 10 个已注册蓝图共 44 条路由规则；`app.py` 另有 `/`、`/<path:filename>`、`/api/<path:subpath>` 3 条 | 44 API / 47 条规则，一致 |
| V1 路由 | `routes/__init__.py` 中 7 个蓝图导入与注册均注释 | “保留但未注册”，一致 |
| feature 数量 | `backend/features/` 34 个目录 | 34，一致 |
| 配置数量 | `config/` 34 份根级 JSON + `character_life/` 10 份 | 34 + 10，一致 |
| 角色提示词片段 | `config/prompts/characters/` 仅 default、lengxufan、huangjingyun | 3 份，一致 |
| 运行时可文件数 | `backend/data/runtime/virtual_being_v2/` 16 份 | 16，一致 |
| 测试基线 | `694 passed in 337.34s`（从 `backend/`） | 694 passed，一致 |
| tools | 7 个 Python + 1 个 PowerShell，`deploy/` 为空 | 8 个脚本且标注历史，一致 |
| Godot | `api_client.gd` 仍请求 `/api/chat` | 骨架/未验证，一致 |
| SDK | `sdk/README.md` 不存在 | “README 缺失导致打包受限”，一致 |
| workbench | package.json 脚本 dev/build/typecheck/preview/smoke；`src-tauri/src/` 5 个 .rs | 与 WORKBENCH_ARCH 描述一致 |

### 6.2 已修正（本次改动）

| 原文档说法 | 代码事实 | 处理 |
|---|---|---|
| `backend/matrix/` 是理念矩阵服务、`backend/relations/` 是关系台账服务 | 两个包**只有 `__init__.py`**，实现位于 `services/`、`runtime/facades/` 与四域服务 | 已更正 BACKEND_MAP §5；FILE_INDEX 标为“空占位” |
| 缺少文件级索引，新 AI 需翻多份文档才能定位单个文件 | — | 新增 FILE_INDEX.md，覆盖 backend/frontend/workbench/sdk/godot/tools/docs 全部目录 |
| 排错文档未记录测试偶发 `WinError 5` | `entities/repository.py` 的 `os.replace` 在临时目录偶发 PermissionError | 已在 TROUBLESHOOTING §13 记录现象、原因与处置 |
| 排错文档未说明单文件收集失败 | 多数测试文件自带 `sys.path` 引导，`test_v2_backend_features.py` 未带，单独运行会 `ModuleNotFoundError: paths` | 已在 TROUBLESHOOTING §9 说明判断标准 |

### 6.3 待人工确认（文档已如实记录现状，未擅自改代码）

| 事项 | 现状 | 需要谁决定 |
|---|---|---|
| 是否为 `backend/tests/` 增补统一 `conftest.py` | 当前靠各测试文件自行 `sys.path.insert`，存在单文件不可运行的不一致 | 测试负责人 |
| `/api/v2/interpretations` 直读 `paths.V2_DATA_DIR` | 与自定义 `VB_V2_DATA_DIR` 联调时路径不一致 | 后端负责人 |
| `world_clock_routes.py` 内 8 人显式 ID 列表 | 新增角色需同步改代码而非只改 JSON | 后端负责人 |
| `backend/_tmp_mem_test/`、`_tmp_mem_test2/` | 调试残留目录（前者含 `relationship_stages.json`） | 仓库维护者确认后清理 |
| 整轮测试仍会写入默认 `virtual_being_v2/` | 2026-12-23 复核发现 10 个状态文件 mtime 被刷新，说明部分 store 未注入临时目录 | 后端负责人决定是否补全隔离；在此之前跑测试前先备份 |
| `backend/data/runtime/virtual_being_v2_polluted_20261221/` 与 `backend/data/backup/runtime_polluted_20261221/` | 两处污染快照并存 | 仓库维护者决定保留策略 |
| frontend / workbench 构建与 E2E | 本轮未执行，状态“待核实” | 前端负责人 |

## 7. 边界确认

本次审计后的文档操作只涉及根 README 与 docs 下允许的 Markdown 文件；未修改 backend、frontend、tests、backend/config、backend/data/runtime、QYC_暗黑文或 _status。归档采用移动，不删除原始历史资料。
