# V2 微内核架构

> 权威基准：2026-12-21 当前代码。后端回归 **694 passed**。本文只描述现役 V2；V1 实现位于 `backend/_archived_v1/` 或未注册的历史路由文件中。

## 1. 架构总览

V2 由四个核心域保存世界连续状态，由 runtime 负责装配和编排，由 features 提供可插拔行为，由 Flask 蓝图暴露 HTTP 接口。

```text
HTTP / Flask blueprints
        │
        ▼
backend/orchestrator.py  兼容重导出
        │
        ▼
runtime/orchestrator.py  对外门面
        │
        ├─ runtime/facades/       实体、世界、导入导出、矩阵/规则等用例
        │
        └─ runtime/chat_pipeline.py + stages.py
                       │
                       ▼
       ┌───────────────┼────────────────┐
       │               │                │
   实体域 Entity     事件域 Event      认知域 Cognition     记忆域 Memory
       │               │                │                   │
       └───────────────┴──── FeatureRegistry / features ─────┘
                               │
                               ▼
                 JSON / JSONL / Markdown 持久化
```

核心原则：路由不直接操作四域存储；四域不依赖 Flask；模型生成位于受控 pipeline 内；feature 通过明确阶段或服务调用接入。

## 2. 四域与支撑模块

| 模块 | 职责 | 默认持久化 |
|---|---|---|
| `backend/entities/` | `EntityRecord`、身份核心、公开属性、秘密边界、公开视图和实体服务 | `entities.json` |
| `backend/cognition/` | 认知记录、认知快照和认知服务 | `cognition.json` |
| `backend/events/` | 事件模型、追加式哈希链、场景状态、场景规则和事件完整性 | `events.jsonl`、`scene.json` |
| `backend/memory/` | 记忆模型、召回、写入和记忆服务 | `memories.json` |
| `backend/relations/` | 实体关系台账服务 | `relations.jsonl`（按需） |
| `backend/engine/` | 规则求值和规则事件 | `rules_events.jsonl`（按需） |
| `backend/matrix/` | 理念矩阵组合与生成结果 | `matrix_stories.json`（按需） |
| `backend/services/` | 回复、秘密守卫、Markdown 世界档案、文本/路径导入、世界导出与分解 | 视服务而定 |

四域中的 `backend/cognition/` 是**现役 V2 认知域**；V1 的认知代码位于 `backend/_archived_v1/lengxufan_core/cognition/`，两者不能混淆。

## 3. runtime 装配与调用边界

### 3.1 `runtime/factory.py`

`build_orchestrator()` 负责：

1. 解析 `data_dir` 参数 → `VB_V2_DATA_DIR` → `paths.V2_DATA_DIR` 的默认顺序。
2. 创建实体、事件、认知、记忆服务。
3. 创建关系、规则、Markdown 世界档案、文本导入、矩阵和世界分解服务。
4. 解析 `VB_WORLD_DIR`，缺省为 `<data_dir>/world`。
5. 构造 `VirtualBeingOrchestrator` 并执行 `seed_defaults()`。

`get_orchestrator()` 使用进程内单例和锁；测试可用 `reset_orchestrator()` 丢弃单例后从隔离目录重新加载。

### 3.2 编排器分层

| 层 | 当前职责 |
|---|---|
| `backend/orchestrator.py` | 兼容旧 import 路径的重导出，不应继续堆积实现 |
| `runtime/orchestrator.py` | 对外用例门面，提供 handle_chat、handle_char_chat、state、identity 等入口 |
| `runtime/facades/` | 将实体、世界、矩阵/规则、导入导出等用例拆成独立实现 |
| `runtime/chat_pipeline.py` | 对话主顺序、FeatureStage、FeatureRegistry 和角色互动结算 |
| `runtime/stages.py` | 各固定阶段的详细实现与最终响应组装 |
| `runtime/context.py` | 一轮对话的可变上下文，不作为跨轮持久化权威 |

## 4. 对话主链

```text
实体/场景准备（可显式模拟缺席）
  → environment_sense
  → world_tick
  → body_state + contact_percepts + relationship/behavior
  → 输入事件
  → proactive recent
  → FeatureRegistry forward
  → cognition + subjective_interpretation
  → memory recall + dialogue/context
  → reply
  → secret_guard
  → consistency_gate
  → AI 事件
  → knowledge backward
  → public co_presence char reply（private 跳过）
  → char_interaction（仅 char-char）
  → memory + hostility
  → reflection
  → meta_cognition
  → response
```

- 固定阶段保证一轮对话的主顺序。
- `FeatureStage.depends_on` 声明依赖，FeatureRegistry 按拓扑序执行。
- 单个 Registry stage 异常记录 trace，不直接阻断整轮。
- `_default_registry()` 只是基础/兼容集合；实际 `run_chat_pipeline()` 每轮根据 `dialog_type` 构造 forward stages。
- 用户轮包含 user_lore、preferences、plans、pending_concern；角色轮不执行这些用户侧状态。
- `channel=public` 允许公开共场传播；`private` 保留对话事件和内部处理，但跳过公开共场传播与 char reply 扩散。

## 5. 34 个 feature 的接入方式

| Feature | 当前接入点 |
|---|---|
| `action_schemas` | 独立行为执行服务；按需检查 preconditions 并调用下游公共 API，不是每轮固定 stage |
| `behavior_intent` | 身体/接触阶段后处理消息意图，联动关系、接触和拒绝/边界上下文 |
| `body_state` | 固定身体/接触阶段，随场景时间推进并注入角色自身身体 notes |
| `char_interaction` | 仅 char-char，在 AI 事件和公开共场处理后结算关系与 drives |
| `character_life` | world_tick、prompt 上下文、world_clock 醒睡判断和 world_autonomy 决策读取 |
| `co_presence` | 前向输入传播 + AI 回复后的公开 char reply；private 跳过公开传播 |
| `contact_percepts` | 固定身体/接触阶段推进，behavior_intent 可创建接触，notes 注入双方上下文 |
| `conversation_export` | `GET /api/export/conversation`；只读源状态并写独立导出文件 |
| `dialogue_context` | memory recall/context 阶段收集近期事件并构造近期对话块 |
| `drives` | 实际 forward registry 阶段；同时供自主决策和 char_interaction 结算 |
| `environment_sense` | 场景准备后固定执行，推进环境并注入语义化环境 notes |
| `events_maintenance` | 运维/测试工具入口，校验哈希链、扫描污染、安全重置；不在每轮对话中自动执行 |
| `hostility` | runtime hostility 辅助层和 memory/hostility 写回阶段；词表由该 feature 加载 |
| `item_lifecycle` | forward registry 阶段，按场景和叙事时间推进物品状态 |
| `knowledge_network` | forward 可见知识读取/传播 + AI 事件后的 backward 传播 |
| `memory_cognition` | 回复后的 consistency_gate，以及记忆写入信号/情感调制策略 |
| `meta_cognition` | 一轮末尾固定执行，写 meta trace、检查漂移并同步 goal stack |
| `pending_concern` | 用户轮 forward registry 阶段，处理观察、解决和过期；角色轮不执行 |
| `plans` | 用户轮 forward registry 阶段，并在上下文中读取活跃计划、检查过期 |
| `preferences` | 用户轮 forward registry 阶段，并在 prompt 构造时读取偏好 notes |
| `proactive_behavior` | 内部显式 `simulate_absence_turns > 0` 时在准备阶段模拟，输入事件后读取近期摘要 |
| `qyc_seed` | `seed_defaults()` 在实体种子后调用，幂等初始化关系，不覆盖已有 pair、不写事件 |
| `reflection` | 记忆写回后按条件执行；反思 notes 同时供后续 prompt 使用 |
| `relationship_stages` | 身体/接触阶段读取 pair 语义，behavior_intent 与 char_interaction 推进关系 |
| `scenes` | 场景配置加载和地点数据查询，为场景/环境规则提供静态资料 |
| `seed_entities` | factory 构建时由 `seed_defaults()` 加载 `config/seed_entities.json` |
| `shadow_entities` | social_propagation 在文本出现人名时 upsert，并供可见影子实体查询 |
| `social_identity` | 实体/场景准备后固定解析社会上下文并注入身份与行为边界 |
| `social_propagation` | knowledge forward/backward 的传播实现，联动影子实体、知识边与系统事件 |
| `subjective_interpretation` | cognition 观察阶段按角色 Profile 保存主观解读，并注入后续主观 notes |
| `user_lore` | 用户轮 forward registry 阶段，并在 prompt 构造时读取用户共创 notes |
| `world_autonomy` | 手动 `/world/autonomy/run`，以及 `/world/tick` 后隔离触发一次自主决策 |
| `world_clock` | `/world/start|stop|tick|state` 路由；不启动后台线程，醒睡依据角色生活卡判断 |
| `world_tick` | 对话固定阶段，依据场景和角色生活卡按配置发最小世界事件 |

## 6. 世界时钟与自主运行

- `world_clock` 的 start/stop 修改并保存场景状态；tick 接受分钟数和来源，返回醒睡变化和场景。
- 当前路由明确**不启动后台线程**。所谓“自转”由服务端状态与显式 tick/调用驱动，不应在文档中虚构独立后台调度器。
- tick 主流程完成后尝试 `world_autonomy.run_once`；自主模块异常被隔离并写入响应的 `autonomy.reason`。
- 手动自主端点返回 `autonomy` 和事件链 `integrity`。
- 时钟主要存于 `scene.json`；world_autonomy 没有独立运行时状态文件。

## 7. 数据与安全边界

1. 默认数据根：`backend/data/runtime/virtual_being_v2/`；测试必须注入临时目录。
2. 实体公开视图用于 API 和模型上下文；`identity_core`、`secrets` 不得进入公开列表。
3. secret_guard 在回复定稿前执行，不能代替上游最小化上下文。
4. 事件采用追加式哈希链；修改事件结构必须同时考虑完整性、导出、回放和维护工具。
5. 主观 interpretations 不等于公开事实，也不能自动向其他角色传播。
6. 配置与运行时状态分开；文件当前不存在不代表 feature 未接入，可能只是尚未按需创建。

## 8. 添加新 feature 的最小契约

1. 在 `backend/features/<name>/` 定义配置加载、store、service 和公开入口。
2. 明确它是固定阶段、Registry 阶段、路由服务还是按需工具，不为所有功能强行加 stage。
3. 若进入 Registry，声明依赖和用户轮/角色轮适用性；异常摘要必须可观察。
4. 所有持久化路径显式基于当前 `data_dir`，不得写死开发机正式目录。
5. 增加隔离测试，覆盖状态写入、幂等、公开/私聊或用户/角色边界（按功能适用）。
6. 更新 API_CONTRACT、数据文件说明和本架构表，并运行完整后端测试。
