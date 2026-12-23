# FILE_INDEX · 文件级索引

> 扫描基准：2026-12-21 工作区，2026-12-22 文档收尾复核。全部条目来自实际目录扫描，未验证项标「待核实」。
> 用途：新窗口的新 AI 只看本文件 + 1~2 张目录截图，即可定位“某个文件属于哪一层、是否现役、改它会影响谁”。
> 路径一律相对仓库根目录 `lengxufan-flask-mvp/`。

## 0. 标记图例

| 标记 | 含义 |
|---|---|
| 现役 | 当前运行链路会加载或执行 |
| 配置 | 静态输入，不是运行时状态 |
| 测试 |  pytest 收集对象 |
| 历史 | 文件存在但未注册/未引用，不作为当前能力依据 |
| 骨架·未验证 | 独立模块存在，但与当前 V2 后端未完成联调 |
| 空占位 | 目录或包仅保留 `__init__.py` / 空目录，无实现 |

层次代号：**L0** 入口与装配 · **L1** 接口层 · **L2** 编排/用例层 · **L3** 领域与功能层 · **L4** 持久化与基础设施 · **X** 独立模块 · **D** 文档

---

## 1. 仓库根

| 路径 | 层 | 状态 | 一句话职责 |
|---|---|---|---|
| `README.md` | D | 现役 | 项目总入口：阶段、技术栈、目录地图、启动与测试命令、核心接口。 |
| `paths.py` | L4 | 现役 | 根级路径常量；默认数据目录已统一指向 `backend/data/runtime/virtual_being_v2/`。 |
| `.env` | — | 本地 | 环境变量与模型密钥；不得提交真实密钥。 |
| `.gitignore` | — | 现役 | Git 忽略规则。 |
| `package-lock.json` | — | 历史 | 根级锁文件，当前后端与前端均不依赖它构建。 |
| `backend/` | — | 现役 | 后端主工程（见 §2）。 |
| `docs/` | D | 现役 | 分层文档中心（见 §8）。 |
| `frontend/` | X | 可选 | React 19 外壳与构建产物，不是后端测试覆盖对象。 |
| `workbench/` | X | 骨架·未验证 | 独立 Markdown 文档与关系图工作台。 |
| `sdk/` | X | 骨架·未验证 | 旧式 Python SDK 与历史构建产物。 |
| `godot/` | X | 骨架·未验证 | Godot 房间/角色场景骨架，仍指向旧 `/api/chat`。 |
| `tools/` | X | 历史 | 辅助脚本，多数调用未注册的 V1 路由。 |
| `data/` | — | 历史 | 根级旧数据树，**不是**当前默认服务数据目录。 |
| `.frames/`、`.screenshots/`、`.pytest_cache/`、`__pycache__/` | — | 本地产物 | 截图、录屏与测试/字节码缓存，不入库。 |

---

## 2. backend/ · 后端主工程

### 2.1 后端根文件

| 文件 | 层 | 状态 | 一句话职责 |
|---|---|---|---|
| `app.py` | L0 | 现役 | Flask 应用工厂：初始化数据库、调用 `register_routes`、注册 `/api/<path>` JSON 404、`/` 与 `/<path:filename>` 静态与 SPA 回退。 |
| `run.py` | L0 | 现役 | Web 启动入口；`debug=False`，无热重载；`--cli` 仅打印废弃提示。 |
| `__init__.py` | L0 | 现役 | 包标识。 |
| `config.py` | L0 | 现役 | Flask/数据库等应用级配置（密钥、SQLite 路径）。 |
| `config.yaml` | 配置 | 现役 | 应用级 YAML 配置。 |
| `models.py` | L4 | 现役 | SQLAlchemy 用户与认证模型；**不是** V2 世界状态模型。 |
| `orchestrator.py` | L2 | 现役 | 兼容重导出层，真实实现已拆入 `runtime/`。 |
| `requirements.txt` | L0 | 现役 | 后端 Python 依赖清单。 |
| `migrate_old_data.py` | L4 | 历史 | 旧数据迁移工具，非启动必经步骤。 |
| `seed_demo_world.py` | L4 | 历史 | 演示世界生成脚本；常规初始化走 `config/seed_entities.json`。 |

### 2.2 backend/runtime/ · 编排核心

| 文件 | 层 | 状态 | 一句话职责 |
|---|---|---|---|
| `__init__.py` | L2 | 现役 | 统一导出敌意常量、`ChatContext`、`build_orchestrator`、`FeatureRegistry`、编排器等。 |
| `factory.py` | L2 | 现役 | 装配四域、关系、规则、矩阵、导入、世界档案与分解服务；解析 `VB_V2_DATA_DIR` / `VB_WORLD_DIR`。 |
| `orchestrator.py` | L2 | 现役 | `VirtualBeingOrchestrator` 用例门面：chat、char_chat、identity、state 等。 |
| `chat_pipeline.py` | L2 | 现役 | 一轮对话主顺序、`FeatureStage`/`FeatureRegistry`、角色互动结算。 |
| `stages.py` | L2 | 现役 | 实体/场景、环境、身体、事件、认知、召回、回复、秘密守卫、写回与响应各阶段实现。 |
| `context.py` | L2 | 现役 | 单轮对话上下文对象 `ChatContext`。 |
| `reply_fallback.py` | L2 | 现役 | 模型失败时的确定性回复兜底与身份标签规范化。 |
| `hostility.py` | L3 | 现役 | 敌意分档、词表与增减幅度常量，供 pipeline 与社会状态使用。 |
| `facades/entity_facade.py` | L2 | 现役 | 实体列表、seed 默认值等实体用例。 |
| `facades/world_facade.py` | L2 | 现役 | 实体 Markdown、世界目录、树、同步与文件操作用例。 |
| `facades/import_export_facade.py` | L2 | 现役 | 关系台账、文本导入、世界导出与分解用例。 |
| `facades/matrix_rules_facade.py` | L2 | 现役 | 理念矩阵组合/生成、规则求值与规则事件用例。 |

### 2.3 backend/ · 四域

| 目录/文件 | 层 | 状态 | 一句话职责 |
|---|---|---|---|
| `entities/` | L3 | 现役 | 实体域：`models.py` 实体与身份核心、`repository.py` JSON 持久化、`service.py` 公开视图/秘密边界、`errors.py` 领域异常。 |
| `cognition/` | L3 | 现役 | 认知域：`models.py`、`repository.py`、`service.py`、`errors.py`，维护 V2 认知记录；V1 认知在 `_archived_v1/`。 |
| `events/` | L3 | 现役 | 事件域：`models.py`、`repository.py`、`service.py` 事件哈希链；`scene_rules.py` 场景规则；`mainline_rules.py` 主线规则；`errors.py` 异常。 |
| `memory/` | L3 | 现役 | 记忆域：`models.py`、`repository.py`、`service.py` 记忆召回与写入；`knowledge_api.py` 知识查询接口；`errors.py` 异常。 |

### 2.4 backend/features/ · 34 个功能包

每个包内通常有 `config_loader.py`（读取同名配置）、`service.py`（业务）、`store.py`（状态文件读写）。下表只列差异化文件与职责。

| 功能包 | 关键文件 | 一句话职责 |
|---|---|---|
| `action_schemas` | `config_loader.py`、`schemas.py`、`executor.py`、`service.py` | 加载通用行为 schema，检查前置条件并经公共 API 应用效果。 |
| `behavior_intent` | `config_loader.py`、`extractor.py`、`service.py` | 从用户消息抽取行为意图，供身体/互动阶段消费。 |
| `body_state` | `config_loader.py`、`service.py`、`store.py` | 推进角色身体状态、应用事件效果并生成身体说明。 |
| `character_life` | `config_loader.py`、`service.py` | 只读加载角色生活卡，为对话与自主行为提供生活背景。 |
| `char_interaction` | `config_loader.py`、`scorer.py`、`service.py` | 角色间对话评分并结算关系阶段与 drives 满足。 |
| `contact_percepts` | `config_loader.py`、`service.py`、`store.py` | 创建/推进/结束接触，形成带同意边界的接触感知。 |
| `conversation_export` | `config_loader.py`、`markdown_exporter.py` | 只读 V2 状态按事件顺序导出 Markdown 对话。 |
| `co_presence` | `config_loader.py`、`propagate.py` | 按场景同场成员传播公开信息并生成共场上下文。 |
| `dialogue_context` | `config_loader.py`、`recent.py` | 从近期事件构造对话上下文块。 |
| `drives` | `config_loader.py`、`service.py`、`store.py` | 维护驱动压力、衰减、满足与派生情绪标签。 |
| `environment_sense` | `config_loader.py`、`service.py`、`store.py` | 推进并读取天气、温度、时段等环境感知。 |
| `events_maintenance` | `integrity.py`、`pollution_scan.py`、`genesis_reset.py` | 事件链完整性校验、污染扫描与显式路径注入的重置。 |
| `hostility` | `loader.py` | 加载敌意词与阈值常量。 |
| `item_lifecycle` | `config_loader.py`、`advance.py`、`state.py` | 推进物品年龄、耐久与生命周期描述。 |
| `knowledge_network` | `config_loader.py`、`service.py`、`store.py` | 记录/查询角色知识边，判断“谁知道什么”。 |
| `memory_cognition` | `config_loader.py`、`arousal_policy.py`、`write_policy.py`、`consistency_gate.py` | 情感调制记忆信号，并在回复后做一致性校验。 |
| `meta_cognition` | `config_loader.py`、`service.py`、`store.py` | 轮末写元认知 trace、同步目标栈、标记叙事漂移。 |
| `pending_concern` | `config_loader.py`、`service.py`、`store.py` | 记录、到期与处理未解决的关心事项。 |
| `plans` | `config_loader.py`、`extractor.py`、`service.py`、`store.py` | 抽取并保存计划/约定，提供活跃计划与过期检查。 |
| `preferences` | `config_loader.py`、`extractor.py`、`service.py`、`store.py` | 抽取偏好记忆并生成后续上下文说明。 |
| `proactive_behavior` | `config_loader.py`、`service.py`、`store.py` | 模拟角色缺席期行为并读取近期记录。 |
| `qyc_seed` | `config_loader.py`、`relation_init.py` | 幂等应用 QYC 初始关系：不覆盖已有 pair、不写 events。 |
| `reflection` | `config_loader.py`、`service.py`、`store.py` | 按条件生成/保存反思并提供反思上下文。 |
| `relationship_stages` | `config_loader.py`、`service.py`、`store.py` | 维护关系数值与阶段语义，检查行为许可。 |
| `scenes` | `config_loader.py` | 加载场景配置并提供地点查询。 |
| `seed_entities` | `loader.py` | 从外置 `seed_entities.json` 加载初始实体。 |
| `shadow_entities` | `config_loader.py`、`simulation.py`、`service.py`、`store.py` | 为被提及人物建立影子实体、细节记录与升格模拟。 |
| `social_identity` | `config_loader.py`、`service.py`、`store.py` | 解析社会身份上下文、生成身份说明并检查行为边界。 |
| `social_propagation` | `propagation.py` | 从文本提取人名并联动影子实体、知识边与系统事件。 |
| `subjective_interpretation` | `config_loader.py`、`service.py`、`store.py` | 按角色 Profile 生成事件主观解读并落盘。 |
| `user_lore` | `config_loader.py`、`extractor.py`、`service.py`、`store.py` | 处理用户共创设定并生成可复用 lore 上下文。 |
| `world_autonomy` | `config_loader.py`、`service.py` | 决定并执行角色下一次自主互动。 |
| `world_clock` | `config_loader.py`、`service.py` | 推进叙事时间、控制自转、处理醒睡边界。 |
| `world_tick` | `config_loader.py`、`tick.py` | 在对话链中按配置触发最小世界 tick 事件。 |

`features/__init__.py` 为包入口，不单独计为一个功能。

### 2.5 backend/routes/ · 10 个已注册蓝图 + 7 个历史文件

| 文件 | 层 | 状态 | 一句话职责 |
|---|---|---|---|
| `__init__.py` | L1 | 现役 | 唯一注册入口 `register_routes()`；V1 蓝图注册均以注释形式保留。 |
| `auth_routes.py` | L1 | 现役 | `/api/auth/*`：register、login、guest、logout、me；UserService 当前内联在本文件。 |
| `chat_v2_routes.py` | L1 | 现役 | `POST /api/v2/chat` 用户与角色单轮对话。 |
| `char_chat_routes.py` | L1 | 现役 | `POST /api/v2/char_chat` 角色间对话，`channel=public\|private`。 |
| `state_v2_routes.py` | L1 | 现役 | `/api/v2/state`、`identity`、`entities`（GET/POST/PUT）、`entities/<id>/markdown`、`relations`、`interpretations`。 |
| `world_clock_routes.py` | L1 | 现役 | `/api/v2/world/start|stop|tick|autonomy/run|state`，含 8 人显式 ID 列表。 |
| `world_routes.py` | L1 | 现役 | `/api/world/*` 档案侧：config、tree、file、sync、rescan、mkdir、move、rename、delete、decompose、entity 正文。 |
| `export_routes.py` | L1 | 现役 | `/api/export/conversation|novel_outline|world_bundle`。 |
| `import_routes.py` | L1 | 现役 | `/api/import/parse_text|from_path`。 |
| `rules_routes.py` | L1 | 现役 | `/api/rules/evaluate`、`/api/world/events`。 |
| `matrix_routes.py` | L1 | 现役 | `/api/world/matrix/compose`、`/api/world/generate_from_matrix`。 |
| `chat_routes.py` | L1 | 历史 | V1 `/api/chat`、`/chat/stream`、`/group_chat`，未注册。 |
| `state_routes.py` | L1 | 历史 | V1 `/api/state`，未注册。 |
| `character_routes.py` | L1 | 历史 | V1 `/api/characters*`，未注册。 |
| `history_routes.py` | L1 | 历史 | V1 `/api/conversations*`、`/annotate`，未注册。 |
| `notification_routes.py` | L1 | 历史 | V1 `/api/notifications`，未注册。 |
| `achievement_routes.py` | L1 | 历史 | V1 `/api/achievements`，未注册。 |
| `dev_routes.py` | L1 | 历史 | V1 `/api/dev/stats`，未注册。 |

### 2.6 backend/ · 其余支撑目录

| 目录/文件 | 层 | 状态 | 一句话职责 |
|---|---|---|---|
| `services/v2_reply_engine.py` | L3 | 现役 | LLM 回复引擎适配。 |
| `services/prompt_builder.py` | L3 | 现役 | 装配 `config/prompts/v2_system.md` 与角色片段，缺失时回退内置模板。 |
| `services/secret_guard.py` | L3 | 现役 | 回复秘密检查与脱敏。 |
| `services/entity_markdown.py` | L3 | 现役 | 世界档案服务对外入口/兼容层。 |
| `services/world_archive/` | L3 | 现役 | `service.py` 档案服务、`path_utils.py` 路径校验、`frontmatter.py` 解析、`errors.py` 异常。 |
| `services/text_import/` | L3 | 现役 | `parsers.py` 解析、`validators.py` 校验、`applier.py` 应用、`ledger.py` 台账、`service.py` 编排。 |
| `services/path_import.py` | L3 | 现役 | 白名单路径导入。 |
| `services/world_export.py`、`outline_exporter.py` | L3 | 现役 | 世界包导出与剧情大纲导出。 |
| `services/world_decompose.py` | L3 | 现役 | 宏观词汇/设定分解。 |
| `api/model_registry.py`、`router.py`、`siliconflow_adapter.py` | L4 | 现役 | 模型注册、路由与 SiliconFlow 适配。 |
| `engine/rules_engine.py` | L3 | 现役 | 规则求值引擎。 |
| `infra/logger.py`、`persistence.py`、`memory_store.py`、`time_utils.py`、`attribution_middleware.py` | L4 | 现役 | 日志、JSON 持久化、记忆存储、时间工具与归属中间件。 |
| `matrix/` | L3 | 空占位 | 仅 `__init__.py`；矩阵实际实现位于 `services/` 与 `runtime/facades/matrix_rules_facade.py`。 |
| `relations/` | L3 | 空占位 | 仅 `__init__.py`；关系台账实际实现位于 `runtime/facades/import_export_facade.py` 与四域服务。 |
| `_archived_v1/` | — | 历史 | 物理隔离的 V1 代码与旧测试，禁止作为现役依据。 |
| `_tmp_mem_test/`、`_tmp_mem_test2/` | — | 本地 | 调试残留（前者含 `relationship_stages.json`），不参与运行，可人工确认后清理。 |

### 2.7 backend/config/ · 静态配置（34 份根级 JSON）

| 配置 | 对应功能/用途 |
|---|---|
| `seed_entities.json` | 初始实体（8 个 AI + `user:demo` + `item:plastic_knife`）。 |
| `scenes.json`、`co_presence.json` | 场景定义与同场成员传播。 |
| `world_clock.json`、`world_tick.json`、`world_autonomy.json` | 时间、tick 触发与自主决策策略。 |
| `character_life/`（`default.json`、`_presets.json` + 8 份角色卡） | 角色生活卡，供 world_clock 与对话背景使用。 |
| `prompts/v2_system.md`、`prompts/characters/{default,lengxufan,huangjingyun}.md` | 系统提示与**仅 3 份**角色片段，不是 8 份。 |
| `qyc_initial_relations.json`、`qyc_mirror_relations.json` | QYC 初始/镜像关系。 |
| `body_presets.json`、`environment_sense.json`、`contact_percepts.json`、`item_lifecycle.json` | 身体、环境、接触、物品预设。 |
| `action_schemas.json`、`behavior_intent.json`、`event_action_types.json` | 行为 schema、意图抽取与事件动作类型。 |
| `drives.json`、`plans.json`、`preferences.json`、`pending_concern.json`、`reflection.json` | 动机、计划、偏好、关心事项与反思规则。 |
| `knowledge_network.json`、`user_lore.json`、`shadow_entities.json`、`social_propagation.json` | 知识、共创、影子实体与社交传播。 |
| `memory_cognition.json`、`meta_cognition.json`、`subjective_interpretation.json`、`interpretation_profiles.json` | 记忆调制、元认知、主观解读画像。 |
| `relationship_stages.json`、`char_interaction.json`、`social_identity.json`、`hostility_words.json` | 关系阶段、互动评分、社会身份与敌意词。 |
| `dialogue_context.json`、`conversation_export.json` | 对话上下文窗口与导出格式。 |

### 2.8 backend/data/ · 运行时与备份

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `runtime/virtual_being_v2/` | 现役 | 唯一默认 V2 数据树，扫描时 **16 份文件**：`body_state.json`、`cognition.json`、`drives.json`、`entities.json`、`environment_sense.json`、`events.jsonl`、`interpretations.jsonl`、`knowledge_edges.jsonl`、`memories.json`、`meta_traces.jsonl`、`plans.json`、`reflections.json`、`relationship_stages.json`、`scene.json`、`social_identity.json`、`user_lore.json`。注意：整轮 pytest 会刷新其中多数文件的 mtime，跑测试前先备份。 |
| `runtime/virtual_being_v2_polluted_20261221/` | 历史 | 2026-12-21 污染数据完整快照（含 `world/` Markdown 树）；仅供对照排查，不参与运行。 |
| `backup/runtime_polluted_20261221/` | 历史 | 同源备份，保留原数据用于回溯。 |

### 2.9 backend/tests/ · 后端回归

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `tests/*.py`（49 个） | 测试 | 按功能拆分的后端测试；完整回归 **694 passed**（从 `backend/` 执行 `python -m pytest tests/ -q -p no:cacheprovider`）。 |
| `tests/fixtures/hostility_cases.json`、`memory_cognition_cases.json` | 测试 | 敌意与记忆认知的固定用例数据。 |
| `tests/data/` | 空占位 | 当前无文件，测试统一使用临时目录。 |

---

## 3. frontend/ · 可选 React 外壳

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `package.json`、`vite.config.js`、`tailwind.config.js`、`postcss.config.js`、`eslint.config.js`、`index.html` | 现役 | Vite + Tailwind + ESLint 前端工程配置。 |
| `src/main.jsx`、`src/App.jsx`、`src/index.css` | 现役 | 前端入口、路由/视图切换与全局样式。 |
| `src/api/`（13 个文件） | 现役 | 后端调用层：`v2ChatApi`/`v2ChatContract`/`v2ChatNormalizers`/`v2ChatUtils`（对话与契约）、`v2StateApi`、`codexApi`、`graphApi`、`identityApi`、`importApi`、`matrixApi`、`worldConfigApi`、`worldConsoleApi`、`worldTreeApi`。 |
| `src/features/Auth/` | 现役 | 登录/注册/游客视图。 |
| `src/features/Hub/` | 现役 | 入口大厅与轨道模块导航（3D 组件 + `config/orbitModules.js`）。 |
| `src/features/Chat/` | 现役 | 核心对话界面：`views/`（Chat/History/Trace/Annotation）、`components/{chat,battle,insight,profile,trace}`、`stores/useV2ChatStore`、`stores/useV2StateStore`、`utils/` 解析与推导。 |
| `src/features/Codex/` | 现役 | 世界百科/实体向导/世界配置与事件面板。 |
| `src/features/Console/` | 现役 | 创作者控制台：目录树、批量分解、注入、规则面板。 |
| `src/features/Graph/`、`src/features/Tree/` | 现役 | 关系图与世界目录树视图。 |
| `src/features/Import/` | 现役 | 文本导入与批次结果。 |
| `src/features/Matrix/` | 现役 | 理念矩阵工作台（维度编辑、标签组合、生成结果）。 |
| `src/features/Profile/`、`src/features/Intro/`、`src/features/Terminal/` | 现役 | 用户身份设置、开场动画与终端选择视图。 |
| `src/components/`、`src/store/` | 现役 | 通用组件（HoloDialog、RoleToggle）与全局 store（chat/system/user）。 |
| `src/utils/README.md` | 空占位 | 目录说明；无实际工具模块。 |
| `public/`、`dist/` | 现役 | 静态资源与既有构建产物；Flask 仅服务 `dist/`。 |
| `docs/` | 空占位 | 当前无文件。 |

前端不属于 694 项后端测试覆盖范围；其后端咬合以 `src/api/` 实际调用与 API_CONTRACT 对照为准。

---

## 4. workbench/ · 独立 Markdown 工作台

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `package.json`、`vite.config.ts`、`tsconfig.json`、`index.html` | 现役·未验证 | React 19 + TS + Vite 8；脚本为 `dev`/`build`/`typecheck`/`preview`/`smoke`。 |
| `src/App.tsx`、`src/main.tsx` | 现役·未验证 | 工作台界面入口。 |
| `src/fs/` | 现役·未验证 | 浏览器文件系统访问、能力检测、回退与文本编码。 |
| `src/parser/` | 现役·未验证 | Markdown/frontmatter/扩展块/锚点解析、worker 与渲染。 |
| `src/storage/` | 现役·未验证 | IndexedDB、同步应用、repository 与关系解析。 |
| `src/services/` | 现役·未验证 | 挂载、FSA/快照同步、写回、记录与关系构建。 |
| `src/domain/` | 现役·未验证 | 领域类型、同步契约与能力定义。 |
| `src/hooks/` | 现役·未验证 | workspace、mount source 与工作台状态组织。 |
| `src/ui/editor/`、`src/ui/graph/` | 现役·未验证 | 阅读/源码/数据/扩展编辑与 diff；图布局、节点、冲突信号与检查器。 |
| `src/styles/` | 现役·未验证 | 分主题 CSS。 |
| `scripts/smoke.ts` 等 6 个脚本 | 现役·未验证 | smoke 与 fixture 生成脚本。 |
| `samples/{characters,factions,broken}` | 现役·未验证 | 示例 Markdown 数据。 |
| `src-tauri/src/{main,document,library,paths,watch}.rs` | 骨架·未验证 | 桌面壳的文档、库、路径与监听模块；未构建验证。 |

与 Flask V2 的边界：IndexedDB 是工作台本地缓存，不构成世界权威状态。

---

## 5. sdk/ · Python SDK 骨架

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `lengxufan_engine/engine.py` | 骨架·未验证 | 从旧 `character.json` 构造提示、保存短期历史、提供单次/流式聊天。 |
| `lengxufan_engine/adapter.py` | 骨架·未验证 | OpenAI 兼容 HTTP 模型调用适配。 |
| `world_state.py`、`event_bus.py` | 骨架·未验证 | SDK 自带轻量世界状态与发布订阅，**不是**当前 `scene.json` 或事件哈希链。 |
| `setup.py`、`setup.py.bak`、`LICENSE` | 骨架·未验证 | 包元数据；`setup.py` 读取的 `sdk/README.md` 当前缺失。 |
| `dist/lengxufan_engine-0.1.0-py3-none-any.whl`、`.tar.gz` | 历史产物 | 既有构建产物，不代表可重建或已含 V2。 |
| `lengxufan_engine.egg-info/` | 历史产物 | 打包元数据残留。 |

---

## 6. godot/ · Godot 骨架

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `project.godot` | 骨架·未验证 | Godot 项目定义。 |
| `scenes/Room.tscn` | 骨架·未验证 | 307 室单场景；`.bak`、`*.tmp` 为编辑器备份/临时文件。 |
| `scripts/room.gd`、`character.gd` | 骨架·未验证 | 房间交互与角色/表情显示。 |
| `scripts/api_client.gd` | 骨架·未验证 | HTTPRequest 客户端，仍请求 `POST http://127.0.0.1:5000/api/chat`（V1，未注册）。 |
| `assets/scenes/307_room_night.png`、`assets/characters/lengxufan_01..06.jpg` | 素材 | 背景与 6 张立绘；`.import`、`.uid` 为 Godot 生成文件。 |

---

## 7. tools/ · 辅助脚本（全部历史）

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `backend-scripts/final_check.py` | 历史 | 检查 `/api/state` 与 `/api/group_chat`，两者均非当前契约。 |
| `backend-scripts/verify_chat_history.py` | 历史 | 游客登录后查 `/api/conversations`（未注册）。 |
| `backend-scripts/verify_new_endpoints.py` | 历史 | 检查 `/api/achievements`、`/api/dev/stats`（未注册）。 |
| `backend-scripts/view_memory.py` | 历史 | 读取 V1 ChromaDB `episodic_memories`，不是 `memories.json` 读取器。 |
| `backend-scripts/api_group_chat_verify.py`、`test_group_chat.py`、`verify_group_chat_live.py` | 历史 | 旧群聊请求脚本。 |
| `checks/check_project.ps1` | 历史 | 全树 py_compile + 旧测试 + 旧 `/api/state` 冒烟，已过时。 |
| `deploy/` | 空占位 | 当前无部署脚本。 |

---

## 8. docs/ · 文档分层

| 路径 | 状态 | 一句话职责 |
|---|---|---|
| `README.md` | 现役权威 | 分层文档总索引与阅读顺序。 |
| `00_核心指南/`（7 份） | 现役权威 | 总览与修改入口、用途目标、前端咬合、后端推演逻辑、数据文件、构件说明、开发方向。 |
| `01_架构与接口/`（6 份） | 现役权威 | `V2_ARCHITECTURE.md`、`BACKEND_MAP.md`、`API_CONTRACT.md`、`ADD_NEW_CHARACTER.md`、`PROJECT_GUIDE.md`、本文件 `FILE_INDEX.md`。 |
| `02_模块地图/`（4 份） | 现役状态 | `TOOLS_MAP.md`、`GODOT_MAP.md`、`SDK_MAP.md`、`WORKBENCH_ARCH.md`。 |
| `03_工程与报告/`（4 份） | 现役状态 | `BUILD.md`、`TROUBLESHOOTING.md`、`ENGINEERING_STATUS_REPORT.md`、`SYSTEM_AUDIT_REPORT.md`。 |
| `04_开发日记/` | 历史+最新 | 逐日开发事实，历史文件只增不改；最新为 `2026-12-21.md`，`_facts/facts_v1.md` 为 V1 事实。 |
| `_legacy/`（11 份） | 历史归档 | 旧架构、旧前端、旧报告与原始设计稿；新开发不得据此改代码。 |
| `QYC_暗黑文/` | 原始素材 | 小说、人物、世界观与游戏化资料，不是代码事实来源。 |
| `_status/` | 受保护 | 历史状态快照，不修改。 |

---

## 9. 一眼定位：改什么先看哪个文件

| 需求 | 第一入口 | 必查联动 |
|---|---|---|
| 一轮对话顺序 | `backend/runtime/chat_pipeline.py`、`stages.py` | FeatureRegistry 依赖、事件写入、响应契约、测试 |
| 单个行为细节 | `backend/features/<name>/service.py` | 同名 `config/*.json`、`store.py`、阶段接入 |
| 新增 API | `backend/routes/*_routes.py` + `routes/__init__.py` + `app.py` | API_CONTRACT、错误码、真实 `url_map` |
| 服务装配/数据目录 | `backend/runtime/factory.py`、根 `paths.py` | `VB_V2_DATA_DIR` / `VB_WORLD_DIR`、测试隔离 |
| 世界时间与醒睡 | `backend/features/world_clock/`、`routes/world_clock_routes.py` | `config/world_clock.json`、`scene.json`、8 人 ID 列表 |
| 角色生活卡 | `backend/config/character_life/` | `features/character_life/`、提示词装配 |
| 提示词 | `backend/config/prompts/` | `services/prompt_builder.py`、内置回退模板 |
| 世界 Markdown 档案 | `backend/services/world_archive/`、`runtime/facades/world_facade.py` | `/api/world/*` 路由、frontmatter、路径校验 |
| 可选前端 | `frontend/src/api/`、`frontend/src/features/` | API_CONTRACT，不依赖旧 V1 字段 |
| 排错 | `docs/03_工程与报告/TROUBLESHOOTING.md` | 编码、污染、重启、前缀、断言范围 |

---

## 10. 与旧文档的差异更正

| 旧描述 | 当前事实 |
|---|---|
| `backend/matrix/`、`backend/relations/` 是矩阵/关系服务实现 | 二者当前**只有 `__init__.py`**，实现分别位于 `services/`、`runtime/facades/` 与四域服务。 |
| `backend/config/prompts/characters/` 有 8 份角色片段 | 当前**只有 3 份**：default、lengxufan、huangjingyun。 |
| `tools/` 有 18 个工具 | 当前 7 个 Python + 1 个 PowerShell，且均有历史指向。 |
| 根目录 `data/runtime/virtual_being_v2/` 是默认数据树 | 默认已统一为 `backend/data/runtime/virtual_being_v2/`。 |
| V1 `/api/chat`、`/api/state`、`/api/group_chat` 可用 | 均未注册，当前为 `/api/v2/*`。 |

如后续代码变更使上述任一条不再成立，请同步更新本文件与 [BACKEND_MAP.md](BACKEND_MAP.md)。
