# BACKEND_MAP · 当前后端地图

> 扫描基准：2026-12-21。是否现役以 Flask 注册和 runtime 引用为准，不以“文件仍存在”推断。

## 1. 根文件

| 文件 | 当前职责 |
|---|---|
| `backend/app.py` | Flask 应用工厂、数据库初始化、当前蓝图注册、API 404、`frontend/dist` 静态服务与 SPA 回退 |
| `backend/run.py` | Web 启动入口；当前开发服务不启用热重载 |
| `backend/orchestrator.py` | 兼容重导出层；真实编排已拆到 `backend/runtime/` |
| `backend/config.py` | Flask、数据库等应用配置 |
| `backend/models.py` | SQLAlchemy 用户等认证相关模型，不是 V2 世界状态模型 |
| `backend/migrate_old_data.py` | 历史数据迁移工具，不是服务启动必经步骤 |
| `backend/seed_demo_world.py` | 演示世界工具；新角色常规初始化先看 `config/seed_entities.json` 与 runtime seed |
| `backend/__init__.py` | 包标识 |

## 2. 现役四域

| 目录 | 关键文件 | 职责 |
|---|---|---|
| `entities/` | `models.py`、`repository.py`、`service.py`、`errors.py` | 实体记录、身份核心、公开属性、秘密边界、公开视图和 JSON 持久化 |
| `cognition/` | `models.py`、`repository.py`、`service.py`、`errors.py` | V2 认知记录、快照和认知服务 |
| `events/` | `models.py`、`repository.py`、`service.py`、`scene_rules.py`、`mainline_rules.py` | 事件哈希链、场景状态、场景规则、主线状态和完整性校验 |
| `memory/` | `models.py`、`repository.py`、`service.py`、`knowledge_api.py` | 记忆记录、召回、写入和知识查询接口 |

这里的 `backend/cognition/` 是现役 V2 四域之一。旧认知链位于 `backend/_archived_v1/lengxufan_core/cognition/`，不是同一模块。

## 3. runtime：当前编排核心

| 路径 | 职责 |
|---|---|
| `runtime/factory.py` | 组装四域、关系、规则、矩阵、导入、Markdown 世界档案与分解服务；解析统一数据目录 |
| `runtime/orchestrator.py` | 对外用例门面，处理 chat、char_chat、identity、state 等调用 |
| `runtime/chat_pipeline.py` | 一轮对话主顺序、FeatureStage/FeatureRegistry、角色互动结算 |
| `runtime/stages.py` | 实体/场景、环境、身体、事件、认知、召回、回复、守卫、写回和响应等阶段实现 |
| `runtime/context.py` | 一轮对话上下文对象 |
| `runtime/reply_fallback.py` | 确定性回复兜底 |
| `runtime/hostility.py` | runtime 敌意视图和变化辅助逻辑 |
| `runtime/facades/entity_facade.py` | 实体列表、seed 默认值等用例 |
| `runtime/facades/world_facade.py` | 实体 Markdown、世界目录、同步、树和文件操作用例 |
| `runtime/facades/import_export_facade.py` | 关系、导入、世界导出和分解用例 |
| `runtime/facades/matrix_rules_facade.py` | 矩阵组合/生成、规则求值和规则事件用例 |

依赖方向应保持：`routes → orchestrator/runtime → domain/services/features → persistence`。四域不应反向依赖 Flask 路由。

## 4. 当前注册的 10 个业务蓝图

| 蓝图 | 路由文件 | URL 前缀 | 当前能力 |
|---|---|---|---|
| `auth` | `routes/auth_routes.py` | `/api/auth` | 注册、登录、游客、退出、当前用户 |
| `chat_v2` | `routes/chat_v2_routes.py` | `/api` | `/v2/chat` |
| `char_chat` | `routes/char_chat_routes.py` | `/api` | `/v2/char_chat`，公开/私聊 |
| `state_v2` | `routes/state_v2_routes.py` | `/api` | 状态、身份、实体、关系、Markdown、interpretations |
| `export` | `routes/export_routes.py` | `/api` | 大纲、世界包、对话导出 |
| `import_text` | `routes/import_routes.py` | `/api` | 路径导入、文本解析/导入 |
| `rules` | `routes/rules_routes.py` | `/api` | 规则求值、规则事件读取 |
| `matrix` | `routes/matrix_routes.py` | `/api` | `/world/matrix/compose`、`/world/generate_from_matrix` |
| `world_archive` | `routes/world_routes.py` | `/api` | 世界目录配置、树、同步、文件和实体正文操作 |
| `world_clock` | `routes/world_clock_routes.py` | `/api` | `/v2/world/start|stop|tick|autonomy/run|state` |

合计 **44 个 API**。完整清单见 [API_CONTRACT.md](API_CONTRACT.md)。

### 保留但未注册的路由文件

`achievement_routes.py`、`dev_routes.py`、`chat_routes.py`、`state_routes.py`、`history_routes.py`、`character_routes.py`、`notification_routes.py` 等文件仍在 `routes/`，但其导入/注册在 `routes/__init__.py` 中被注释为 V1 已归档。因此：

- 不能把 `/api/chat`、`/api/state`、`/api/characters`、`/api/conversations` 等写成当前可用接口。
- 新增能力不要重新引用这些文件来绕过 V2 runtime。
- 判断端点是否存在的最终依据是 `register_routes()` 和真实 `app.url_map`。

## 5. features、services 与支撑模块

| 目录 | 当前职责 |
|---|---|
| `features/` | 34 个功能目录；逐项职责见 [05_文件夹构件说明.md](../00_核心指南/05_文件夹构件说明.md)，接入点见 [V2_ARCHITECTURE.md](V2_ARCHITECTURE.md) |
| `services/v2_reply_engine.py` | LLM 回复引擎适配 |
| `services/prompt_builder.py` | 外置 V2 系统提示词和角色片段装配，缺失时回退内置模板 |
| `services/secret_guard.py` | 回复秘密检查与脱敏 |
| `services/entity_markdown.py` | 世界档案服务对外入口/兼容层 |
| `services/world_archive/` | 世界档案路径、frontmatter、错误与服务实现 |
| `services/text_import/` | 文本解析、校验、应用和导入台账 |
| `services/path_import.py` | 白名单路径导入 |
| `services/world_export.py`、`outline_exporter.py` | 世界包和剧情大纲导出 |
| `services/world_decompose.py` | 宏观词汇/设定分解 |
| `api/` | 模型注册、适配和模型路由 |
| `engine/` | 规则引擎 |
| `matrix/` | 当前**仅 `__init__.py`（空占位）**；矩阵组合/生成实现位于 `runtime/facades/matrix_rules_facade.py` 与 `services/world_decompose.py` 等 |
| `relations/` | 当前**仅 `__init__.py`（空占位）**；关系台账实现位于 `runtime/facades/import_export_facade.py` 与 `entities/`、`events/` 服务 |
| `infra/` | 日志、持久化、时间、归因和历史存储辅助 |

逐文件职责见 [FILE_INDEX.md](FILE_INDEX.md)。

认证所需的 UserService 当前内联在 `auth_routes.py`；不要重新指向已归档的 `services.user_service`。

## 6. 配置与运行时

| 路径 | 当前事实 |
|---|---|
| `config/` | 34 份根级 JSON + `character_life/` 10 份 JSON，另有 prompts 等配置内容 |
| `config/character_life/` | default、presets 和 8 个角色生活卡 |
| `config/prompts/characters/` | 当前只有 default、lengxufan、huangjingyun 三份角色片段 |
| `data/runtime/virtual_being_v2/` | 默认 V2 数据树；扫描时有 16 份运行时文件，其他按需创建 |
| `tests/` | 当前后端测试；完整回归 694 passed |

配置细节和运行时文件以 [04_数据文件结构与变动影响.md](../00_核心指南/04_数据文件结构与变动影响.md) 为准。

## 7. V1 归档边界

`backend/_archived_v1/` 保存旧 `lengxufan_core/`、`characters/`、`tools/`、`world_state.py`、`event_bus.py`、旧测试等。当前后端根目录**没有现役 `backend/tools/` 或 `backend/characters/` 模块**。

- 不把 `_archived_v1/tools/` 写成当前 `backend/tools/`。
- 不从 `_archived_v1/lengxufan_core/` 生成当前架构章节。
- 不从根目录执行全树 pytest 误收归档测试。
- 若确需恢复历史模块，先做依赖审计和隔离验证，不能直接移动回现役路径。

## 8. 修改定位速查

| 要改的内容 | 第一入口 |
|---|---|
| 对话主顺序 | `runtime/chat_pipeline.py` |
| 某阶段具体行为 | `runtime/stages.py` 或对应 feature |
| 服务装配和数据目录 | `runtime/factory.py` |
| 对外聊天/状态用例 | `runtime/orchestrator.py` 与 `runtime/facades/` |
| API 方法/参数/HTTP 错误 | 对应 `routes/*_routes.py` |
| 蓝图是否生效 | `routes/__init__.py` |
| 前端静态服务 | `app.py` |
| 实体/事件/认知/记忆存储 | 对应四域 repository/service |
| 新角色 | [ADD_NEW_CHARACTER.md](ADD_NEW_CHARACTER.md) |
| 构建与排错 | `docs/03_工程与报告/` 当前文档 |
