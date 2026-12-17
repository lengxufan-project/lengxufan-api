# 世界引擎（World Engine）架构设计

> 范围：以本仓库现有 Flask + v2 微内核为底座的“世界引擎”设计。
> 本文件只做设计，不含实现代码。
> 证据标注：`[证据]` 后为文件路径与行号；`[假设]` 表示无代码事实支撑的规模/部署判断。

---

## 0. 结论先行

| 判断项 | 结论 | 核心理由 |
|---|---|---|
| Flask 单体能否承载 | **能承载 M0/M1，但必须锁定“单写者”模式**；不能多 worker 并行写事件链 | 当前事件链是进程内 RLock + 全局 sequence + 文件哈希链（`backend/events/repository.py:18-92`），多进程会各自持有不同内存副本，sequence 与 prev_hash 必然分叉 |
| Tick 调度 | **现在没有调度器**，只有一个 60 秒 sleep 的后台线程遍历 3 个角色 | `backend/run.py:45`、`backend/services/background_service.py:7-33`；无 tick 表、无幂等、无补跑 |
| 是否上 Neo4j | **不推荐**（M0/M1 明确不引入） | 目标规模下隶属边只有数千级；SQLite/Postgres 邻接表 + 递归 CTE 足够，图库会引入第二套真相 |
| 是否上 Redis | **三种用途都不推荐**（状态缓存 / tick 队列 / 事件总线） | 单世界、单写者、低事件量；DB 行锁 + tick 表 + 进程内调度即可，Redis 只增加运维与一致性成本 |
| 推荐演进 | **M0 SQLite 单进程 → M1 Postgres + 独立 tick worker → M2 才评估 Redis/Neo4j** | 先解决事务边界与幂等，再谈分布式 |
| 并行开发顺序 | **S0 契约冻结（串行）→ A 实体 ∥ B 规则 ∥ D 导出脚手架 → C 推演 ∥ D 正文 → 集成** | 并行的前提是文件所有权不重叠；C 依赖 A/B 的接口契约，不依赖其实现 |
| HSC-12 | 仓库内**只有前端 mock 数据**，无权威定义文档，且 `L0–L12` 实际是 13 档，与“12”不一致 | `data/mock/hscData.js:12-75`；`backend/`、`docs/` 无定义 |

---

## 1. 结构审计（判断的证据基础）

### 1.1 现有分层与依赖方向

当前仓库存在**两套并行架构**，不是一套。

| 层 | 目录 | 真实职责 | 依赖方向 | 问题 |
|---|---|---|---|---|
| 路由层 | `backend/routes/` | HTTP、参数校验、JSON 返回 | 旧链：routes → services → lengxufan_core；新链：routes → orchestrator → v2 域模块 | 路由直接 import 全局单例与业务函数，见 `backend/routes/events_routes.py:4-6`、`backend/routes/chat_routes.py:3-4` |
| 服务层 | `backend/services/` | 旧角色引擎装配、状态快照、后台线程；v2 LLM 回复适配 | 依赖 `lengxufan_core`、全局 `world`/`bus` | `engine_service.py` 一个文件同时做装配、缓存、持久化读取、跨角色事件注册、状态推导，`backend/services/engine_service.py:33-166` |
| 旧核心 | `backend/lengxufan_core/` | 对话、感知、记忆、身份、认知子包、身体/心理状态 | 单向依赖 infra；被 services 使用 | 与 v2 `cognition/`、`memory/` 是两套同名不同实现的系统 |
| v2 微内核 | `backend/cognition/`、`backend/events/`、`backend/entities/`、`backend/memory/` | 认知、事件、实体、记忆四个领域模块 | 模块彼此零 import，由 orchestrator 编排 | 隔离做得好，有测试兜底：`backend/tests/test_v2_architecture.py:74-90` |
| 编排层 | `backend/orchestrator.py` | 唯一 v2 流水线：实体 → 场景 → 事件 → 认知 → 记忆 → 回复 → AI 事件 | orchestrator → 四个域模块 | 只有对话流水线，没有 tick / 规则 / 集合 |
| 角色数据 | `backend/characters/` | 注册中心 + 每角色 JSON 数据 | 被旧引擎加载 | 与 v2 种子实体重复维护同一事实（`orchestrator.py:314-406`） |
| 基础设施 | `backend/infra/`、`backend/api/` | 日志、旧状态持久化、模型路由 | 被上层依赖 | 持久化方式不统一（见 1.3） |

**结论**：[证据] 旧链（`/api/chat`）与新链（`/api/v2/chat`）完全独立，`docs/API_CONTRACT.md:407` 已明确“旧接口不写 v2 事件/认知/记忆”。世界引擎必须以 v2 域模块为地基，旧引擎只能作为“叙事生成适配器”，不能反向成为状态源。

### 1.2 v2 微内核可复用资产

| 资产 | 代码事实 | 可复用方式 |
|---|---|---|
| 事件双时态 | `event_time` 为叙事时间、`record_time` 为 UTC 落库时间，`backend/events/models.py:41-56` | 原样保留；tick 事件用 `event_time` 表达世界内时间，`record_time` 保留审计真实时间 |
| 归属锁 | AI 事件构造即 `sealed=True`、`ownership="ai_locked"`，`backend/events/models.py:78-81`；`assert_writable` 一律拒绝原地修改，`:87-95` | 世界引擎的 NPC 自主行为属于 AI/World 发起，必须复用该锁；只能追加补偿事件 |
| 追加式存储 | `append_only`、无 update/delete，`backend/events/repository.py:71-92` | 事件表沿用只追加语义；修正走补偿事件 |
| 因果父节点 | `causal_parent`，`backend/events/models.py:51`；回复事件指向用户事件，`orchestrator.py:187-198` | tick → 规则触发 → 状态变更必须链式挂 `causal_parent` |
| 哈希链 | SHA-256、`prev_hash`、GENESIS，`backend/events/models.py:17, 55-56, 97-103`；启动/读取逐条校验，`repository.py:35-69` | 事件表保留 `prev_hash`/`record_hash`，回放时可按链校验 |
| 认知置信度 | 钳制在 0.0–0.95，`backend/cognition/models.py:81`；半衰期衰减，`cognition/service.py:314-332` | NPC 对“粮食是否够”“领主是否可信”的主观判断可直接复用 |
| 误解容器 | `is_misconception` / `status` / `superseded_by`，`backend/cognition/models.py:54-83`；证据重排，`cognition/service.py:297-312` | 推演决策应允许 NPC 依据错误认知行动，这是世界引擎的关键戏剧性来源 |
| 记忆分层 | `active` / `archive`，`backend/memory/models.py:18-20`；强制 `SourceAnchor`，`:23-57` | 世界事件写入记忆时继续强制 source_anchor，避免 NPC “凭空知道” |
| 实体身份隔离 | `IdentityCore` 冻结，`backend/entities/models.py:35-43`；`public_view()` 不含秘密，`:104-113`；敏感键黑白名单，`:19-28` | 角色卡表只承载模拟状态；身份与秘密继续留在 v2 实体层，禁止进入规则引擎和导出 |

### 1.3 持久化与并发现状

| 事实 | 证据 | 影响 |
|---|---|---|
| SQLite 仅存用户/会话/标注 | `backend/config.py:12`；`backend/models.py:8-55`；`backend/app.py:32-33` | 世界状态没有任何关系表，`db.create_all()` 无迁移机制 |
| 旧角色状态是整文件 JSON | `backend/infra/persistence.py:21-28` | 每次保存全量覆盖，无事务、无版本号 |
| v2 实体/认知/记忆是整文件 JSON | `orchestrator.py:425-443`；`entities/repository.py:43-55`；`cognition/repository.py:38-48`；`memory/repository.py:41-52` | 读取高频、写入全量重写；数据量增长后写放大明显 |
| v2 事件是 JSONL 追加 + fsync | `backend/events/repository.py:71-92` | 单进程可靠；多进程共享同一文件会分叉 |
| 并发模型 | Flask 同步 + 进程内 `threading.RLock`（`events/service.py:21`、`entities/service.py:33`、`memory/service.py:29`、`cognition/service.py:43`） | 锁只在单进程有效；`gunicorn` 已在依赖中（`backend/requirements.txt:4`），多 worker 部署会破坏事件链 |
| 已有“调度” | `threading.Thread(daemon=True)` + `time.sleep(60)`，`background_service.py:29-33`；`run.py:45` | 不是调度器：无补跑、无 tick 编号、无幂等、无事务、无失败重试 |
| 全局世界时间 | 由真实墙钟推导，`backend/world_state.py:54-59`；`get_weather()` 读取时改变天气，`:76-86` | 时间不可暂停、不可回放；getter 有副作用，与世界引擎的“tick 推进”语义冲突 |
| 进程内事件总线 | `backend/event_bus.py:16-58`，最多 50 条，不持久化 | 只能做情绪联动，不能作为世界事件总线 |

### 1.4 events / entities 现有字段清单

**EventRecord**（`backend/events/models.py:41-56`）

| 字段 | 类型 | 约束/语义 |
|---|---|---|
| `event_id` | str | 必填、唯一，`evt_<uuid16>` |
| `thread_id` | str | 默认 `main`，叙事线 |
| `sequence` | int | 全局严格递增，读取时校验连续性（`repository.py:51-54`） |
| `event_time` | str | 必填，叙事时间 |
| `record_time` | str | 必填，UTC 落库时间 |
| `initiator` | str | 必填，发起者名称/ID |
| `initiator_kind` | str | `user` / `ai` / `system` / `world`（`:24-28`） |
| `action` | str | 必填，行为文本 |
| `action_type` | str | 默认 `speak` |
| `scene_id` | str | 默认 `default` |
| `causal_parent` | str? | 因果父事件 |
| `payload` | Mapping | 深拷贝后冻结 |
| `ownership` | str | `append_only` 或 `ai_locked` |
| `sealed` | bool | AI 事件恒为 true |
| `prev_hash` | str | 链尾哈希，缺省 `GENESIS` |
| `record_hash` | str | 本记录 SHA-256 |

**SceneState**（`backend/events/models.py:146-156`）：`scene_id`、`location`、`narrative_time`、`tick`、`event_count`、`last_event_id`、`mainline_thread`；`advance(minutes)` 单调向前（`:158-168`）。

**EntityRecord**（`backend/entities/models.py:72-86`）

| 字段 | 类型 | 约束/语义 |
|---|---|---|
| `entity_id` | str | 必填，形如 `character:lengxufan` |
| `entity_type` | str | `character` / `user` / `item`（`:16`） |
| `name` / `gender` | str | 公开 |
| `identity_core` | IdentityCore | 冻结，含 `real_name` / `real_identity` / `verified` / `source` / `sealed_at`（`:35-43`） |
| `secrets` | Mapping | 仅持久化使用，`public_view()` 永不返回 |
| `public_attributes` | Mapping | 白名单受限写入（`entities/service.py:109-144`） |
| `metadata` | Mapping | 同上 |
| `revision` | int | 每次 profile 更新 +1 |
| `created_at` / `updated_at` | str | ISO 时间 |

**审计发现的职责重叠/耦合**

1. **两套事件系统**：持久化 JSONL 事件（`events/`）与进程内 `EventBus`（`event_bus.py`）同名不同义，后者还会被 `/api/events` 直接当数据源（`backend/routes/events_routes.py:47-69`）。
2. **两套世界时间**：`WorldState` 墙钟推导（`world_state.py:54-59`）与 `SceneState.advance` tick（`events/models.py:158-168`）互不同步。
3. **两套记忆/认知**：`lengxufan_core/cognition/` 与 `cognition/`；`lengxufan_core/memory.py` 与 `memory/`。
4. **三套持久化**：SQLite 会话、`save_*.json`、v2 JSON/JSONL，均无统一事务。
5. **单一事实重复维护**：角色 JSON（`backend/characters/*/data/character.json`）与 v2 种子实体（`orchestrator.py:314-406`）描述同一角色。
6. **路由越层**：`events_routes.py` 直接聚合 `world_state` 与 `event_bus`，绕过编排层。

---

## 2. 架构评估

### 2.1 现有 Flask 单体逐项判断

| 瓶颈 | 现状证据 | 判断 | 处理 |
|---|---|---|---|
| Tick 调度与定时推进 | 只有 60s sleep 线程，`background_service.py:7-33` | **不能直接承载** | M0 增加 `world_tick` 表 + 进程内单写者调度器（APScheduler 或自建 `threading.Event` 定时器），tick 号落库 |
| 事务边界与一致性 | 事件追加与 scene 保存是两次独立写，`events/service.py:64-84`；实体/记忆各写各的文件 | **不能承载** | 一个 tick = 一个 DB 事务；事件、状态、资源变更同事务提交；失败整体回滚 |
| 关系查询 | 事件/实体读取为整表加载 + Python 线性过滤，`events/repository.py:102-105`、`events/service.py:129-144`、`entities/repository.py:57-65` | **能承载但会退化** | 隶属关系进关系表，禁止 JSON 数组；阈值查询走索引 |
| 并发与长事务 | Flask 同步；LLM 调用在请求链路内，`orchestrator.py:176-184`；多 worker 会破坏哈希链 | **单进程可，多进程不可** | 引擎写路径单写者；LLM 不进入 tick；API 与 tick 可分进程但共享 DB 行锁 |
| 可测试性 | v2 域模块有 8 个不变量测试，`tests/test_v2_architecture.py:74-305` | **好** | tick/规则/推演必须纯函数 + 固定随机种子；新增回放一致性测试 |
| 事件回放/重算 | 事件本身可追溯（哈希链、causal_parent），但没有投影/重放实现 | **基础具备，能力缺失** | 事件表 + `world_meta.current_tick` + 快照；提供 `replay(from_tick,to_tick)` |

**总判断**：现有 Flask 单体可以承载世界引擎的 M0/M1，但前提是把“写”收敛为**单写者 + 单事务**。继续沿用“多文件整表重写 + 多 worker”会把系统变成不可回放、不可校验的状态堆。

### 2.2 是否上 Neo4j

**规模假设**（`[假设]`，依据是当前仓库 3 个角色、HSC mock 15 个角色、文档中的 2 核 2G 部署，`docs/ARCHITECTURE.md:48-55`）：

| 维度 | M0/M1 假设 | 上限压力 |
|---|---|---|
| 角色（微观锚点） | 100–500 | 5,000 |
| 集合（国家/教会/家族/城邦） | 20–100 | 1,000 |
| 隶属边 | 2,000–10,000 | 100 万 |
| 事件量 | 10 万–50 万 | 1,000 万 |
| 每 tick 关系查询 | 10–100 次 | 1,000 次/tick |

**判断**：**不需要 Neo4j**。理由是查询形状，不是数据量本身：

- 需求是“多对多隶属 + 双向成员查询 + 有限层级（家族→教会→国家）”，本质是**邻接表 + JOIN**，不是任意深度路径搜索。
- 现有最复杂查询是“某集合中饥饿>阈值且忠诚<阈值的角色”，这是**属性过滤 + 单跳 JOIN**，图数据库不带来收益。
- 递归 CTE 在 SQLite/Postgres 都能表达祖先/后代；层级假设 ≤ 12（与 HSC 层级一致），深度可控。

替代方案对比：

| 方案 | 可行性 | 代价 | 结论 |
|---|---|---|---|
| SQLite 邻接表 + JOIN | 高；单机、零运维 | 写入串行；递归 CTE 性能一般 | **M0 采用** |
| Postgres 邻接表 + 递归 CTE | 高；事务/并发/索引更强 | 需要服务与运维 | **M1 采用** |
| 闭包表（closure table） | 高；深层祖先查询 O(1) | 每次隶属变更要维护传递闭包 | 仅在层级查询成为热点时加 |
| Neo4j | 中；路径/中心性算法强 | 第二套真相、双写一致性、备份/运维、团队学习成本 | **不采用** |

**何时才该升级 Neo4j**（满足任两条再评估）：

1. 隶属边 > 100 万，且每 tick 有 > 1,000 次多跳查询；
2. 需要变长路径（≥3 跳）、最短路径、社群发现、中心性等图算法作为**核心玩法**，不是报表附属功能；
3. 需要跨世界/跨时间切片做图分析，SQL 递归 CTE 已成为明确瓶颈（有 profiling 数据）；
4. 有独立运维能力，且接受“图库只做读模型、事件表仍是唯一真相”。

### 2.3 是否上 Redis

| 用途 | 当下是否需要 | 判断依据 | 最小可行替代 |
|---|---|---|---|
| 状态缓存 | **不需要** | 500 角色 × 约 20 字段是内存级数据；单进程字典足够；缓存反而制造一致性窗口 | 进程内 LRU/字典 + `version` 乐观锁；跨进程时直接读 DB |
| tick 队列 | **不需要** | 只有一个世界、一个写者；tick 间隔远大于单次 tick 耗时（假设） | `world_tick` 表 + `UNIQUE(world_id, tick_no)` + 单写者事务；定时用 APScheduler |
| 事件总线 | **不需要** | 事件表已经是持久总线；现有 `EventBus` 只服务情绪联动且最多 50 条 | DB outbox 表 + 进程内同步分发；跨进程时轮询 outbox |

**Redis 升级阈值**：多世界/多实例并行 tick；或事件写入 > 1,000 条/秒；或需要跨实例实时推送且 outbox 轮询延迟不可接受。达到任一条，再引入 Redis Streams / 分布式锁，但**事件表仍是唯一真相**。

### 2.4 迁移成本

| 核心文件/目录 | 必须改动 | 风险 | 等级 |
|---|---|---|---|
| `backend/events/models.py`、`repository.py`、`service.py` | 事件增加 `world_id` / `tick_no` / `rule_id` / `event_type` / `dedupe_key`；仓储从 JSONL 换 DB 或双写 | 哈希链字段变化会导致旧记录校验失败；必须先冻结字段顺序 | 高 |
| `backend/entities/models.py` | 不解除 `IdentityCore` 冻结；新增独立“角色模拟状态”模型 | 误把饥饿/忠诚写进 `public_attributes`，破坏身份隔离测试 | 高 |
| `backend/orchestrator.py` | 保留对话流水线，新增世界流水线入口；禁止把 tick 塞进 `handle_chat` | 对话与 tick 共享单例会引入长事务 | 中 |
| `backend/config.py` / `backend/models.py` / `backend/app.py` | DB URI、五张表、初始化/迁移 | `db.create_all()` 不是迁移；SQLite → Postgres 需要 Alembic | 中 |
| `backend/services/background_service.py` | 用调度器替换 `sleep` 线程 | 旧线程仍在跑会造成双 tick | 中 |
| `backend/routes/events_routes.py` | 停止直接从 `world_state`/`event_bus` 拼事件 | 前端事件流会短暂变化 | 低 |
| 新目录 `backend/world_engine/` | schema、store、entities、rules、tick、simulation、export | 与旧 `entities/` 命名冲突，需明确“v2 实体 vs 世界引擎角色” | 中 |

**最大风险不是代码量，而是“真相分裂”**：旧 `save_*.json`、v2 JSON、新 DB 三套状态同时可写。迁移必须定义单一写入口。

### 2.5 技术栈演进表

| 档位 | 引入什么 | 解决什么问题 | 代价 |
|---|---|---|---|
| **M0 最小可行** | 现有 Flask + SQLite + 五张表 + APScheduler（或进程内定时器）+ JSON DSL 规则 + 单写者事件仓储 | tick 可推进、规则可触发、隶属可查询、事件可回放 | 单进程写；SQLite 写串行；无水平扩展；需一次性事件迁移 |
| **M1 稳定** | Postgres + Alembic + 独立 tick worker 进程 + outbox + 快照/回放 + 只读投影 | 事务隔离、并发读写、可恢复、可回放、API 与 tick 解耦 | 运维成本；连接池；迁移脚本；部署复杂度上升 |
| **M2 规模化** | Redis（锁/队列/outbox 加速）+ Neo4j（只读图投影）+ Celery/RQ + 多世界分片 | 多实例、跨世界并行、图算法、实时推送 | 双写/投影一致性、监控、成本；仅在 2.2/2.3 阈值触发后做 |

---

## 3. 数据库 Schema 草图

**表划分**：四张核心表 `characters` / `collectives` / `rules` / `events`；关系承载表 `membership`；`rule_triggers` 是 `rules` 的从属表（为满足“Trigger 与 Rule 分开设计”），不计入四张核心表。

通用约定：

- M0 用 SQLite，JSON 字段以 `TEXT` 存储并做应用层校验；M1 用 Postgres，JSON 字段用 `JSONB`。
- 所有时间统一 ISO-8601 字符串；世界内时间用 `*_tick` 整数，真实时间用 `*_at` UTC。
- 所有表带 `version`（乐观锁）或 `updated_at`（审计）。

### 3.1 characters（角色卡）

**列式 vs attributes JSON 的判断**：**混合，但规则是硬的**——凡是会被规则条件、阈值过滤、排序、索引使用的属性，必须是列；只用于叙事/展示的扩展属性放 `attributes JSON`。原因：

1. 关键查询是“饥饿 > 60 且忠诚 < 30”，JSON 字段在 SQLite 无法有效索引，Postgres 表达式索引也会让 DSL 与 schema 耦合；
2. 列式字段可直接加 `CHECK (0 <= hunger <= 100)`，避免规则引擎遇到越界值；
3. 扩展属性（如“睡眠债”“随身物”）数量不稳定，进 JSON 避免频繁 DDL。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `character_id` | TEXT | PK | 与 v2 `entity_id` 对齐，如 `character:lengxufan` |
| `world_id` | TEXT | NOT NULL, INDEX | 多世界隔离 |
| `name` | TEXT | NOT NULL | 展示名 |
| `status` | TEXT | NOT NULL, CHECK in (`alive`,`injured`,`imprisoned`,`fleeing`,`dead`,`awakened`), INDEX | 状态机当前态 |
| `state_since_tick` | INTEGER | NOT NULL DEFAULT 0 | 进入当前状态的 tick |
| `state_payload` | TEXT(JSON) | NULL | 状态附加数据，如 `{"by":"city:qianlong"}` |
| `hunger` | REAL | NOT NULL DEFAULT 50, CHECK 0–100, INDEX | 饥饿 |
| `loyalty` | REAL | NOT NULL DEFAULT 50, CHECK 0–100, INDEX | 忠诚 |
| `ambition` | REAL | NOT NULL DEFAULT 50, CHECK 0–100 | 野心 |
| `fear` | REAL | NOT NULL DEFAULT 50, CHECK 0–100 | 恐惧 |
| `health` | REAL | NOT NULL DEFAULT 100, CHECK 0–100 | 健康 |
| `location_id` | TEXT | NULL, INDEX | 场景/地点 |
| `attributes` | TEXT(JSON) | NOT NULL DEFAULT `{}` | 非规则字段 |
| `tick_no` | INTEGER | NOT NULL DEFAULT 0 | 最后更新 tick |
| `version` | INTEGER | NOT NULL DEFAULT 0 | 乐观锁 |
| `created_at` / `updated_at` | TEXT | NOT NULL | UTC |

索引：`idx_characters_world_status(world_id,status)`、`idx_characters_hunger(hunger)`、`idx_characters_loyalty(loyalty)`、`idx_characters_location(location_id)`。

```json
{
  "character_id": "character:lengxufan",
  "world_id": "main",
  "name": "冷旭帆",
  "status": "awakened",
  "state_since_tick": 42,
  "state_payload": {"alert": true},
  "hunger": 38.5,
  "loyalty": 62.0,
  "ambition": 71.0,
  "fear": 44.0,
  "health": 88.0,
  "location_id": "scene:307",
  "attributes": {"sleep_debt": 12, "carried_item": "plastic_knife"},
  "tick_no": 42,
  "version": 7
}
```

**边界**：此表不存 `real_name` / `secrets` / `identity_core`。这些继续留在 v2 `entities`；导出与规则引擎只能读公开视图。

### 3.2 collectives（集合卡）

HSC-12 字段落地：`hsc_tier` 独立列（规则会按层级过滤），其余四个分面也做低基数枚举列，避免 JSON 查询；分类体系本身版本化，见第 5 节。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `collective_id` | TEXT | PK | 如 `nation:deepblue`、`church:oldfaith` |
| `world_id` | TEXT | NOT NULL, INDEX | |
| `name` | TEXT | NOT NULL | |
| `collective_type` | TEXT | NOT NULL, CHECK in (`nation`,`church`,`family`,`city`,`guild`,`faction`), INDEX | 宏观类别 |
| `hsc_tier` | TEXT | NULL, CHECK `L0`–`L12`, INDEX | HSC 层级 |
| `hsc_geo` | TEXT | NULL | 地缘分面 |
| `hsc_lineage` | TEXT | NULL | 血缘分面 |
| `hsc_capital` | TEXT | NULL | 资本分面 |
| `hsc_law` | TEXT | NULL | 合法/灰区/非法 |
| `parent_collective_id` | TEXT | NULL, FK self, INDEX | 层级 |
| `stability` | REAL | NOT NULL DEFAULT 50, CHECK 0–100 | 稳定度 |
| `legitimacy` | REAL | NOT NULL DEFAULT 50, CHECK 0–100 | 合法性 |
| `treasury` | REAL | NOT NULL DEFAULT 0, CHECK >= 0 | 财力 |
| `grain` | REAL | NOT NULL DEFAULT 0, CHECK >= 0 | 粮食 |
| `manpower` | INTEGER | NOT NULL DEFAULT 0, CHECK >= 0 | 人力 |
| `rule_set_id` | TEXT | NULL | 规则包引用（版本化） |
| `rule_override_ids` | TEXT(JSON) | NOT NULL DEFAULT `[]` | 只放覆盖项，不复制整包规则 |
| `status` | TEXT | NOT NULL DEFAULT `active`, CHECK in (`active`,`collapsed`,`hidden`) | |
| `attributes` | TEXT(JSON) | NOT NULL DEFAULT `{}` | 描述性扩展 |
| `tick_no` / `version` | INTEGER | NOT NULL | 最后更新 / 乐观锁 |
| `created_at` / `updated_at` | TEXT | NOT NULL | |

索引：`idx_collectives_world_type(world_id,collective_type)`、`idx_collectives_parent(parent_collective_id)`、`idx_collectives_tier(hsc_tier)`、`idx_collectives_status(status)`。

```json
{
  "collective_id": "city:qianlong",
  "world_id": "main",
  "name": "潜龙城",
  "collective_type": "city",
  "hsc_tier": "L6",
  "hsc_geo": "geo:central",
  "hsc_lineage": "lineage:mixed",
  "hsc_capital": "capital:independent",
  "hsc_law": "law:gray",
  "parent_collective_id": "nation:deepblue",
  "stability": 57.0,
  "legitimacy": 61.0,
  "treasury": 1200.0,
  "grain": 340.0,
  "manpower": 880,
  "rule_set_id": "ruleset:city_v1",
  "rule_override_ids": ["rule:grain_riot"],
  "status": "active",
  "attributes": {"faith": "oldfaith", "faction_color": "amber"},
  "tick_no": 42,
  "version": 3
}
```

**资源池判断**：`grain` / `treasury` 必须是列，因为规则每 tick 原子扣减且需要非负约束。审计型账本（谁在何时消耗多少）不放进集合卡，由 `events.payload` 承载；若 M1 需要报表，再加只读 `resource_ledger` 投影表。

### 3.3 rules + rule_triggers（规则与触发器）

**Trigger 与 Rule 分开**：Rule 是“做什么 + 条件 + 效果 + 幂等策略”；Trigger 是“什么时候被唤醒”。一个 Rule 可挂多个 Trigger（如“每 6 tick”和“钟楼每小时”），触发器不应该和效果逻辑混在一条记录里。

**条件表达判断**：**采用受限 JSON DSL，禁止 `eval`**。

- 理由 1：可序列化、可版本化、可回放入库；
- 理由 2：白名单算子，避免规则作者拿到任意代码执行；
- 理由 3：DSL AST 可静态分析出依赖字段，提前建索引/做缓存；
- 理由 4：回放时规则版本固定，不会因 Python 代码变更导致历史重算漂移。
- 字符串表达式只作为 M2 的受沙箱逃生口，不作为 M0/M1 主路径。

**rules**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `rule_id` | TEXT | PK | 如 `rule:grain_riot` |
| `world_id` | TEXT | NOT NULL, INDEX | |
| `name` | TEXT | NOT NULL | |
| `scope_type` | TEXT | NOT NULL, CHECK in (`global`,`collective`,`character`) | |
| `scope_id` | TEXT | NULL, INDEX | 为空表示全局 |
| `priority` | INTEGER | NOT NULL DEFAULT 0 | 同 tick 内高优先级先执行 |
| `enabled` | BOOLEAN | NOT NULL DEFAULT 1 | |
| `condition_json` | TEXT(JSON) | NOT NULL | DSL AST；空 `{"all":[]}` 表示恒真 |
| `effects_json` | TEXT(JSON) | NOT NULL | 效果指令数组，只允许声明式算子 |
| `cooldown_ticks` | INTEGER | NOT NULL DEFAULT 0, CHECK >= 0 | 同一作用域冷却 |
| `once_per_tick` | BOOLEAN | NOT NULL DEFAULT 1 | 同 tick 最多一次 |
| `idempotency_strategy` | TEXT | NOT NULL DEFAULT `occurrence` | `tick` / `occurrence` / `manual` |
| `version` | INTEGER | NOT NULL DEFAULT 1 | 规则版本；事件写入时快照 |
| `created_at` / `updated_at` | TEXT | NOT NULL | |

索引：`idx_rules_scope(world_id,scope_type,scope_id,enabled)`、`idx_rules_priority(priority DESC)`、唯一 `(world_id, rule_id, version)`（若允许保留历史版本）。

**rule_triggers**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `trigger_id` | TEXT | PK | |
| `rule_id` | TEXT | NOT NULL, FK rules, INDEX | |
| `trigger_type` | TEXT | NOT NULL, CHECK in (`interval`,`clock`,`state_change`,`threshold`,`event`) | |
| `schedule_json` | TEXT(JSON) | NULL | 如 `{"every_ticks":6}` 或 `{"hour":6}` |
| `condition_json` | TEXT(JSON) | NULL | 触发层过滤，如“集合仍 active” |
| `enabled` | BOOLEAN | NOT NULL DEFAULT 1 | |
| `last_fired_tick` | INTEGER | NULL | 冷却/补跑依据 |

**幂等键**：`events.dedupe_key` 唯一索引是最后防线；应用层为每 tick 维护 `fired_rules` 集合。`dedupe_key` 生成规则：

```text
dedupe_key = sha1(world_id | rule_id | rule_version | tick_no | scope_key | occurrence_key)
```

- `once_per_tick=true` 时 `occurrence_key` 固定为 `0`；
- 同 tick 同规则同作用域重复评估 → 唯一冲突 → 跳过，不重复扣资源。

```json
{
  "rule_id": "rule:grain_riot",
  "world_id": "main",
  "name": "粮食不足引发叛乱",
  "scope_type": "collective",
  "scope_id": "city:qianlong",
  "priority": 80,
  "enabled": true,
  "condition_json": {
    "all": [
      {"lt": ["$scope.grain", 80]},
      {"gt": [{"count_if": {"from": "members", "where": {"all": [
        {"gt": ["character.hunger", 60]},
        {"lt": ["character.loyalty", 30]}
      ]}}}, 5]}
    ]
  },
  "effects_json": [
    {"op": "adjust_resource", "resource": "stability", "delta": -15},
    {"op": "append_event", "event_type": "rebellion_started", "action": "城中出现叛乱传言"}
  ],
  "cooldown_ticks": 24,
  "once_per_tick": true,
  "idempotency_strategy": "occurrence",
  "version": 1
}
```

```json
{
  "trigger_id": "trg:clock_0600",
  "rule_id": "rule:grain_riot",
  "trigger_type": "clock",
  "schedule_json": {"hour": 6},
  "condition_json": {"eq": ["$scope.status", "active"]},
  "enabled": true,
  "last_fired_tick": 36
}
```

### 3.4 events（事件流）

**与 v2 的兼容/合并策略**：保留 v2 `EventRecord` 全部字段名与语义，新增世界引擎字段。旧 JSONL 作为冷存档导入，不重算哈希。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `event_id` | TEXT | PK | 沿用 `evt_<uuid>` |
| `world_id` | TEXT | NOT NULL, INDEX | 新增 |
| `thread_id` | TEXT | NOT NULL, DEFAULT `main`, INDEX | 沿用 v2 叙事线 |
| `sequence` | BIGINT | NOT NULL | **全局递增，唯一 `(world_id, sequence)`**；沿用 v2 语义，单写者保证 |
| `tick_no` | BIGINT | NOT NULL, INDEX | 新增，0 表示引擎启用前 |
| `event_time` | TEXT | NOT NULL | 叙事时间 |
| `record_time` | TEXT | NOT NULL | UTC 落库 |
| `initiator` | TEXT | NOT NULL | 发起者 |
| `initiator_kind` | TEXT | NOT NULL, CHECK in (`user`,`ai`,`system`,`world`) | 世界自主行为用 `world` |
| `action` | TEXT | NOT NULL | 行为文本 |
| `action_type` | TEXT | NOT NULL DEFAULT `speak` | |
| `event_type` | TEXT | NOT NULL DEFAULT `narrative`, INDEX | `tick` / `rule_fire` / `resource_change` / `state_change` / `rebellion_started` 等 |
| `scene_id` | TEXT | NOT NULL DEFAULT `default` | |
| `collective_id` | TEXT | NULL, INDEX | 新增，集合维度 |
| `rule_id` | TEXT | NULL, INDEX | 新增，规则来源 |
| `causal_parent` | TEXT | NULL, INDEX | 沿用 |
| `payload` | TEXT(JSON) | NOT NULL DEFAULT `{}` | 含变化前后值 |
| `ownership` | TEXT | NOT NULL CHECK in (`append_only`,`ai_locked`) | 沿用 |
| `sealed` | BOOLEAN | NOT NULL DEFAULT 0 | 沿用 |
| `prev_hash` | TEXT | NOT NULL | 世界内全局链 |
| `record_hash` | TEXT | NOT NULL | SHA-256 |
| `dedupe_key` | TEXT | NULL, UNIQUE | 幂等 |
| `schema_version` | INTEGER | NOT NULL DEFAULT 2 | 迁移/回放依据 |

索引：唯一 `(world_id, sequence)`、`idx_events_world_tick(world_id, tick_no, sequence)`、`idx_events_thread(thread_id, sequence)`、`idx_events_causal(causal_parent)`、唯一 `dedupe_key`、`idx_events_type(world_id,event_type,tick_no)`。

```json
{
  "event_id": "evt_9f2c1a7b3d4e5f60",
  "world_id": "main",
  "thread_id": "world:main",
  "sequence": 128,
  "tick_no": 42,
  "event_time": "2026-09-02T06:00:00",
  "record_time": "2026-11-05T03:20:11+00:00",
  "initiator": "world",
  "initiator_kind": "world",
  "action": "钟楼敲响，城中配给降至每日一餐",
  "action_type": "resource_change",
  "event_type": "rule_fire",
  "scene_id": "default",
  "collective_id": "city:qianlong",
  "rule_id": "rule:grain_riot",
  "causal_parent": "evt_7e1a...",
  "payload": {"grain_before": 340, "grain_after": 290, "stability_before": 57, "stability_after": 42},
  "ownership": "append_only",
  "sealed": false,
  "prev_hash": "a1b2c3...",
  "record_hash": "d4e5f6...",
  "dedupe_key": "sha1:main:rule:grain_riot:1:42:city:qianlong:0",
  "schema_version": 2
}
```

### 3.5 membership（隶属关系）

**为什么必须独立成表**：

1. 多对多：一个角色可同时属于家族、教会、城邦，且各关系生命周期不同；
2. 边上有属性：`role`、`weight`、`valid_from_tick`、`valid_to_tick`，塞进角色或集合字段会产生“双方各自存一份、更新不同步”；
3. 历史查询：需要回答“第 42 tick 时他属于谁”，必须有时态区间；
4. 查询方向双向且高频：按集合查成员、按角色查隶属；JSON 数组无法 JOIN/索引；
5. 避免写热点：角色卡和集合卡各自被高频更新，隶属边独立可减少整行锁竞争。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `membership_id` | TEXT | PK | |
| `world_id` | TEXT | NOT NULL, INDEX | |
| `character_id` | TEXT | NOT NULL, FK characters, INDEX | |
| `collective_id` | TEXT | NOT NULL, FK collectives, INDEX | |
| `role` | TEXT | NOT NULL DEFAULT `member`, CHECK in (`member`,`officer`,`leader`,`guest`,`prisoner`) | |
| `weight` | REAL | NOT NULL DEFAULT 1.0, CHECK 0–10 | 多重隶属权重 |
| `status` | TEXT | NOT NULL DEFAULT `active`, CHECK in (`pending`,`active`,`left`,`expelled`) | |
| `valid_from_tick` | INTEGER | NOT NULL | 生效 tick |
| `valid_to_tick` | INTEGER | NULL | 失效 tick；NULL 表示当前有效 |
| `source_event_id` | TEXT | NULL | 变更来源，便于追溯 |
| `created_at` / `updated_at` | TEXT | NOT NULL | |

约束/索引：

- 唯一 `uq_membership_open(character_id, collective_id, role, valid_from_tick)`（防止同 tick 重复加入）；
- `idx_membership_collective(collective_id, status, valid_to_tick)`；
- `idx_membership_character(character_id, status, valid_to_tick)`；
- 历史有效性条件统一为：`valid_from_tick <= :tick AND (valid_to_tick IS NULL OR valid_to_tick > :tick)`。

```json
{
  "membership_id": "mem_1a2b3c4d",
  "world_id": "main",
  "character_id": "character:lengxufan",
  "collective_id": "city:qianlong",
  "role": "member",
  "weight": 1.0,
  "status": "active",
  "valid_from_tick": 0,
  "valid_to_tick": null,
  "source_event_id": "evt_seed_001"
}
```

### 3.6 关键查询

**Q1：某城邦中饥饿 > 阈值且忠诚 < 阈值的角色**

```sql
SELECT c.character_id, c.name, c.hunger, c.loyalty
FROM characters c
JOIN membership m
  ON m.character_id = c.character_id
 AND m.collective_id = :city_id
 AND m.status = 'active'
 AND m.valid_from_tick <= :tick
 AND (m.valid_to_tick IS NULL OR m.valid_to_tick > :tick)
WHERE c.hunger > :hunger_min
  AND c.loyalty < :loyalty_max
ORDER BY c.loyalty ASC, c.hunger DESC;
```

**Q2：集合的祖先链（用于“国家→教会→家族”的规则继承）**

```sql
WITH RECURSIVE ancestors(id, parent, depth) AS (
  SELECT collective_id, parent_collective_id, 0
  FROM collectives WHERE collective_id = :start_id
  UNION ALL
  SELECT c.collective_id, c.parent_collective_id, a.depth + 1
  FROM collectives c JOIN ancestors a ON c.collective_id = a.parent
  WHERE a.depth < 12
)
SELECT id, parent, depth FROM ancestors;
```

**Q3：本 tick 可执行的规则（按优先级）**

```sql
SELECT r.*
FROM rules r
JOIN rule_triggers t ON t.rule_id = r.rule_id AND t.enabled = 1
WHERE r.world_id = :world_id AND r.enabled = 1
  AND (r.scope_id IS NULL OR r.scope_id = :scope_id)
ORDER BY r.priority DESC, r.rule_id ASC;
```

**Q4：事件回放到指定 tick**

```sql
SELECT * FROM events
WHERE world_id = :world_id AND tick_no <= :tick
ORDER BY tick_no ASC, sequence ASC;
```

### 3.7 Schema 迁移策略

| 步骤 | 动作 | 风险控制 |
|---|---|---|
| 1 | 新建 `world_meta`（`world_id` PK、`schema_version`、`current_tick`、`created_at`） | `current_tick` 与 `events.MAX(tick_no)` 必须一致，启动时校验 |
| 2 | 旧 JSONL 导入 `events`：保留 `event_id` / `sequence` / `prev_hash` / `record_hash`，`world_id='legacy'`，`tick_no` 由 `scene.json.narrative_time` 推导（无法推导填 0） | **不重算旧哈希**；新增 `schema_version=1` 表示 v2 原样；导入后跑一次链校验 |
| 3 | 新事件 `schema_version=2`，字段增补但旧字段不删 | 回放按 `schema_version` 分派解析器 |
| 4 | `enable_world_engine=true` 后，旧 JSON 写入路径置只读 | 用配置开关 + 写入口断言，禁止双写 |
| 5 | 事件表成为唯一真相；JSONL 转冷归档（只读） | 备份原 `data/runtime/virtual_being_v2/events.jsonl` |

**是否需要 `schema_version`**：**需要**。事件是长期资产，字段只会增加；没有版本号就无法在回放时判断某条记录是否含 `tick_no`/`dedupe_key`，也无法安全重算投影。`characters` / `collectives` 不需要逐行 `schema_version`，由 `world_meta.schema_version` 全局约束。

---

## 4. 模块依赖与并行开发方案

### 4.1 依赖关系（先看结论）

```text
S0 共享契约（串行，1 个 owner）
   │  schema.py / event_store.py / world_meta / 迁移脚本
   ├──> A 实体与集合（可并行）
   ├──> B 规则与 Tick（可并行，先用 FakeStore 跑）
   └──> D 导出脚手架（可并行，用 S0 事件 fixture）
             │
A + B 契约冻结 ──> C 动态推演（必须等 A/B 接口签名）
             │
C 完成 ──> D 正文/报告（终验）
```

**必须串行**：S0（schema、事件仓储、字段契约）、事件表迁移、`world_meta` tick 号语义。  
**可并行窗口 1**：A ∥ B ∥ D（D 只依赖事件 schema，不依赖 A/B 实现）。  
**可并行窗口 2**：C ∥ D（C 依赖 A/B 的接口契约，不依赖其内部实现）。  
**串行收口**：A+B+C 集成回归、回放一致性、导出验收。

### 4.2 模块边界与接口契约

#### 模块 A：实体与集合建模

| 项 | 内容 |
|---|---|
| 负责 | 角色卡/集合卡 CRUD、隶属边增删、按集合/角色双向查询、时态查询、公开视图裁剪 |
| 不负责 | tick 推进、规则评估、决策、叙事生成、秘密/身份核心读写 |
| 前置依赖 | S0 的 schema 与 DB 连接 |
| 可并行 | 与 B、D 并行 |

```python
# backend/world_engine/entities/contracts.py（设计签名，不是实现）
@dataclass(frozen=True)
class CharacterSpec:
    character_id: str
    world_id: str
    name: str
    hunger: float
    loyalty: float
    ambition: float
    fear: float
    health: float
    attributes: Mapping[str, Any] = field(default_factory=dict)

class CharacterStore(Protocol):
    def upsert(self, spec: CharacterSpec) -> CharacterState: ...
    def get(self, character_id: str) -> CharacterState: ...
    def query(self, *, collective_id: str, tick: int,
              where: Mapping[str, Any], limit: int = 500) -> list[CharacterState]: ...

class MembershipStore(Protocol):
    def join(self, *, character_id: str, collective_id: str, role: str,
             weight: float, tick: int, source_event_id: str | None = None) -> Membership: ...
    def leave(self, *, membership_id: str, tick: int, reason: str) -> Membership: ...
    def members(self, *, collective_id: str, tick: int,
                include_descendants: bool = False) -> list[Membership]: ...
    def affiliations(self, *, character_id: str, tick: int) -> list[Membership]: ...
```

**可测验收标准**：

1. 导入 500 角色 / 100 集合 / 5,000 隶属后，Q1 查询在 SQLite 上 < 20ms（热缓存）；
2. 同一 `(character_id, collective_id, role, valid_from_tick)` 重复 `join` 不产生第二行；
3. 在第 50 tick `leave` 后，查询第 40 tick 仍能查到该成员，查询第 60 tick 查不到；
4. `public_view()` 序列化结果不含 `secrets`、`identity_core`、`real_name` 任一键（断言级测试）；
5. 递归查询祖先链深度上限 12，超过上限返回显式错误而不是静默截断。

#### 模块 B：规则与 Tick 引擎

| 项 | 内容 |
|---|---|
| 负责 | tick 推进、触发器唤醒、规则条件求值、效果应用、事件追加、幂等、事务提交 |
| 不负责 | 角色决策（交给 C）、叙事文本生成、UI/导出 |
| 前置依赖 | S0 的 schema、事件仓储、`world_meta`；A 的只读查询接口可先用 FakeStore |
| 可并行 | 与 A、D 并行 |

```python
# backend/world_engine/tick/contracts.py
@dataclass(frozen=True)
class Effect:
    op: str                    # adjust_resource / append_event / set_state / adjust_attribute
    target_id: str | None
    field: str | None
    delta: float | None
    payload: Mapping[str, Any]

@dataclass(frozen=True)
class TickReport:
    world_id: str
    tick_no: int
    fired_rules: list[str]
    emitted_event_ids: list[str]
    state_hash: str
    duration_ms: float

class TickEngine(Protocol):
    def advance(self, *, world_id: str, ticks: int = 1) -> TickReport: ...
    def replay(self, *, world_id: str, from_tick: int, to_tick: int) -> TickReport: ...

class RuleEvaluator(Protocol):
    def evaluate(self, *, rule: RuleDef, scope: ScopeView, tick: int) -> list[Effect]: ...
```

**可测验收标准**：

1. 从同一 fixture 连续 `advance(ticks=1000)` 两次，`state_hash` 与事件总数完全一致；
2. 模拟事务中途抛错，回滚后 `current_tick`、资源、事件数均等于 tick 前，且无孤儿事件；
3. `once_per_tick=true` 的规则在同一 tick 内重复评估只触发一次（`dedupe_key` 唯一冲突）；
4. 冷却规则在 `cooldown_ticks` 内不重复触发；
5. 条件求值单条 < 5ms（不含查询），1000 tick 总耗时报告可输出；
6. `replay(from_tick, to_tick)` 得到的 `state_hash` 与同区间快照一致。

#### 模块 C：动态推演（决策）

| 项 | 内容 |
|---|---|
| 负责 | 基于角色属性、主观认知、集合状态生成意图/效果（如“饥饿且忠诚低 → 加入叛乱”） |
| 不负责 | 直接写数据库、调度、事件存储、规则定义 |
| 前置依赖 | A 的只读视图契约 + B 的效果/规则契约；不需要等其实现完成 |
| 可并行 | 与 D 并行；依赖 A/B 契约冻结 |

```python
# backend/world_engine/simulation/contracts.py
@dataclass(frozen=True)
class Decision:
    character_id: str
    intent: str                 # stay / flee / join_rebellion / hoard_food / report
    target_collective_id: str | None
    effects: list[Effect]
    confidence: float
    rationale: str

class DecisionEngine(Protocol):
    def decide(self, *, character: CharacterView, world: WorldView,
               tick: int, rng_seed: int) -> Decision: ...
```

**可测验收标准**：

1. golden fixture：`grain < 80` 且成员中 `hunger > 60 && loyalty < 30` 数量 > 5 → 至少一个角色产生 `join_rebellion`；
2. 同 fixture 把 `grain` 改为 200 → 不产生 `join_rebellion`；
3. 同 `rng_seed` + 同输入 → 两次决策 JSON 字节级一致；
4. 决策模块在单元测试中使用 FakeStore，断言零 DB 写入；
5. 决策依赖的认知输入必须带 `source_anchor`/`evidence`，缺失时拒绝决策并记录原因。

#### 模块 D：多端导出与观测

| 项 | 内容 |
|---|---|
| 负责 | 小说大纲 Markdown、Unity/UE JSON、推演报告、指标导出（只读投影） |
| 不负责 | 修改任何世界状态、触发规则、写事件 |
| 前置依赖 | S0 事件 schema + fixture；最终依赖 C 产生的世界状态 |
| 可并行 | 越早越好，用 fixture 先做解析器 |

```python
# backend/world_engine/export/contracts.py
class Exporter(Protocol):
    def novel_outline(self, *, world_id: str, from_tick: int, to_tick: int) -> str: ...
    def engine_bundle(self, *, world_id: str, tick: int) -> dict: ...   # Unity/UE JSON
    def simulation_report(self, *, world_id: str, from_tick: int, to_tick: int) -> str: ...
```

**可测验收标准**：

1. 同一事件区间导出两次，字节级一致（稳定排序，禁止依赖 dict 插入顺序）；
2. `engine_bundle` 通过 JSON Schema 校验，且不含 `secrets`/`identity_core`；
3. 10 万事件区间报告导出 < 2s；
4. 导出过程只读：测试用只读 DB 连接或只读事务。

### 4.3 文件与目录所有权

| 路径 | Owner | 说明 |
|---|---|---|
| `backend/world_engine/schema.py`、`store/event_store.py`、`store/db.py`、`migrations/` | **S0（架构 owner）** | 任何字段变更必须走这里，其他模块不得直接改 schema |
| `backend/world_engine/entities/`、`collectives/`、`membership/` | A | 角色/集合/隶属 |
| `backend/world_engine/rules/`、`tick/` | B | 规则 DSL、触发器、tick 事务 |
| `backend/world_engine/simulation/` | C | 决策与意图 |
| `backend/world_engine/export/` | D | 三种导出 |
| `backend/routes/world_routes.py` | S0 | 只做 HTTP 适配，避免多会话同时改 |
| `backend/tests/world_engine/test_entities_*.py` | A | |
| `backend/tests/world_engine/test_rules_*.py`、`test_tick_*.py` | B | |
| `backend/tests/world_engine/test_simulation_*.py` | C | |
| `backend/tests/world_engine/test_export_*.py` | D | |
| `backend/events/`、`backend/entities/`、`backend/cognition/`、`backend/memory/`、`backend/orchestrator.py` | **只读**（S0 审批后由 S0 改） | v2 微内核是既有资产，禁止并行会话各自改 |

**并行的硬前提**：`schema.py` 与 `contracts.py` 先冻结；每个会话只写自己目录；跨模块变更通过 S0 的 PR/补丁，不允许“顺手改一下”。

### 4.4 并行窗口

| 阶段 | 并行内容 | 前置 | 出口条件 |
|---|---|---|---|
| S0（串行） | schema、事件仓储、迁移脚本、契约签名 | 无 | `schema.py` + `contracts.py` 冻结，fixture 可加载 |
| W1 | A ∥ B ∥ D（脚手架） | S0 | A/B 契约测试通过；D 能用 fixture 导出 |
| W2 | C ∥ D（正文） | W1 的 A/B 契约冻结 | C 决策 golden test 通过；D 三种导出通过 |
| 集成 | A+B+C 全链路 + 回放 + 权限/隔离回归 | W2 | 1000 tick 双跑一致；无秘密泄漏；迁移演练通过 |

---

## 5. HSC-12 分类体系

### 5.1 检索结果

| 检索范围 | 结果 |
|---|---|
| `docs/` | **无 HSC-12 定义** |
| `backend/` | **无 HSC-12 定义**；后端没有集合/分类模型 |
| 桌面素材目录（`C:\Users\25497\Desktop\创世记`，排除项目内文件） | **未发现 HSC-12 定义文档** |
| 项目内实际来源 | `data/mock/hscData.js:12-75`；被 `frontend/src/features/Terminal/TerminalSelectView.jsx` 引用（`:17-19, 833, 964`） |

**结论**：HSC-12 在现有仓库里是**前端 mock 的分类/筛选用数据**，不是后端领域定义，也没有权威说明文档。不能把它当成既有事实直接搬进 schema。

### 5.2 现有 mock 实际包含的分类维度

来源 `data/mock/hscData.js:12-75`：

| 分类 id | code | 名称 | 取值 |
|---|---|---|---|
| `tier` | TIER | 身份层级 | `L0 残响` … `L12 观测`（**实际 13 档**） |
| `geo` | GEO | 地缘 | 中央城 / 边境带 / 深蓝海域 / 外环废墟 |
| `lineage` | BLOOD | 血缘 | 旧贵族 / 平民 / 改造体 / 混血 |
| `capital` | CAPITAL | 资本 | 深蓝财团 / 独立个体 / 离岸资本 |
| `law` | LEGAL | 合法/非法 | 合法 / 灰区 / 非法 |

**发现的定义缺陷（必须记录）**：

1. 名称是 HSC-**12**，但 `tier` 实际提供 13 个值 `L0–L12`（`hscData.js:18-30`），两者不一致；
2. 该体系只覆盖“个体角色”的分面（`hscData.js:137-456` 的角色 tags），**没有国家/教会/家族的集合分类**；
3. 它是 UI 过滤标签，不是可执行业务分类：没有定义准入规则、权力来源、资源控制方式。

### 5.3 提案骨架（明确标注：提案，不是既有事实）

为了承载“宏观国家/教会/家族”，建议在集合卡上使用以下 6 个维度，HSC 现有 5 个分面作为**展示层子集**保留：

| 维度 | 取值建议 | 用途 | 与现有 mock 的关系 |
|---|---|---|---|
| 规模 | 小型 / 中型 / 大型 / 跨域 | 决定资源池上限与规则阈值 | 新增 |
| 权力来源 | 世袭 / 神权 / 资本 / 军事 / 选举 / 篡夺 | 决定合法性衰减与继承规则 | 部分映射 `lineage`、`capital` |
| 成员准入 | 血缘 / 信仰 / 契约 / 雇佣 / 强制 | 决定 `membership.join` 的校验 | 新增 |
| 资源控制 | 粮食 / 财力 / 武力 / 情报 | 决定集合间冲突与依赖 | 映射 `capital`，扩展资源类型 |
| 合法性 | 合法 / 灰区 / 非法 | 影响外部集合态度与镇压规则 | 映射 `law` |
| 地理层级 | 中央 / 边境 / 海域 / 外环 | 影响事件传播与路径 | 映射 `geo` |

**落地建议**：

- 集合卡的权威字段用 `collective_type` + 上表 6 维；HSC 的 `hsc_tier/geo/lineage/capital/law` 作为可空展示分面，供前端终端筛选；
- 不把 `HSC-12` 的 13 档硬编码进规则 DSL；如必须用层级做规则，先修正为明确的 `L0–L12` 定义并版本化（`hsc_taxonomy_version`）；
- 分类体系变更必须走 S0 审核，因为规则条件会引用这些值。

---

## 6. 风险清单

| 排名 | 最容易做错的事 | 后果 | 可执行规避措施 |
|---|---|---|---|
| 1 | **三套状态同时可写（旧 JSON、v2 JSON、新 DB）** | 同一角色在不同接口显示不同属性；回放结果与线上不一致；迁移后无法判断哪份是真 | 迁移第一步就设 `WRITE_PATH=world_db` 开关；旧 `save_full_state` 与 v2 `save_all` 在引擎启用后加写入口断言直接抛错；所有新写只经过 `EventStore` + `WorldStore` |
| 2 | **tick 非幂等 / 事务边界被切成多次提交** | 崩溃重试重复扣粮、重复叛乱、事件重复；哈希链断裂 | 一个 tick 一个事务；`UNIQUE(world_id, tick_no)` 防重入；事件 `dedupe_key` 唯一索引；测试必须覆盖“中途抛错回滚”和“同 tick 重跑两次” |
| 3 | **规则 DSL 变成隐式图灵完备 / 效果可任意写库** | 规则不可静态分析、不可回放，历史重算漂移；规则作者能绕过归属锁与身份隔离 | 条件只允许白名单算子（比较/布尔/`count_if`/字段引用）；效果只允许声明式 `Effect.op` 枚举；规则带 `version` 并写入事件；禁止 `eval`、禁止在规则里访问 `secrets`/`identity_core`；加 golden replay 测试 |

---

## 7. 落地顺序（建议）

1. **S0**：冻结 `world_engine/schema.py`、`contracts.py`、事件迁移脚本；建 `world_meta`。
2. **W1**：A（角色/集合/隶属）+ B（规则/tick 骨架，FakeStore）+ D（导出脚手架，fixture）。
3. **W2**：C（决策引擎，依赖 A/B 契约）+ D 正文。
4. **集成**：1000 tick 双跑一致性、回滚测试、秘密泄漏断言、旧数据迁移演练。
5. **M1 才做**：Postgres + 独立 tick worker + outbox；Neo4j/Redis 按第 2 节阈值再评估。
