# 工程现状报告（backend/）

- 范围：`backend/` 全部 Python 源码，重点为 `backend/orchestrator.py` 的 v2 流水线。
- 方法：静态阅读 + 关键符号全仓检索；未运行服务、未改动代码。
- 标记：**【事实】** = 代码可直接验证；**【推断】** = 基于代码结构的判断，无运行时证据。
- 日期：2026-11-05

## 0. 结论先行

1. **【事实】后端存在两套并行系统**：v2（`orchestrator.py` + entities/cognition/events/memory，纯 JSON/JSONL 文件）与 v1（`EngineService` + `lengxufan_core` + SQLite + `memory.json` + ChromaDB）。聊天主链路已切到 `POST /api/v2/chat`（`backend/routes/chat_v2_routes.py:25-70`），但前端状态面板仍读 v1（`backend/routes/state_routes.py:6-8`）。两套记忆、认知、事件互不共享，见 `backend/orchestrator.py:481-487` 与 `backend/services/engine_service.py:47-84`。
2. **【事实】v2 四域模块是本仓库质量最高的部分**：有不可变事件哈希链、AI 归属锁、秘密写保护、公开视图隔离，且有对应测试（`backend/tests/test_v2_architecture.py`）。这部分可以称为“可用的叙事内核”。
3. **【事实】但它不是“可演化的世界引擎”**：没有规则引擎、没有场景状态机、没有实体关系/集合建模、没有主线/支线控制、没有查询与导出接口。v2 的四个域仅被 `handle_chat` 一条链路调用，域外无任何读写入口。
4. **【事实】四个概念的落地程度**：场景状态机 = 部分实现（只有场景钟，没有状态转移）；事件主线控制 = 部分实现（字段齐全，无控制逻辑）；能力档位约束 = 完全缺失（HSC 只存在于前端 mock 与设计文档）；常识检索 = 仅有占位（v1 静态模板 + 硬编码，v2 未接线）。
5. **【事实】v2 流水线没有跨存储事务**：事件一旦落盘，后续认知/记忆写入失败会留下半条链；六次写操作分散在四个独立文件（scene/events/cognition/memories），见第 2 节步骤 3/4/5/6/10/11。
6. **【推断】当前最大风险不是“缺功能”，而是“状态源分裂”**：玩家在界面上看到的角色状态（v1 引擎）与 AI 回复实际依据的认知/记忆（v2 流水线）可能长期不一致。

**总体判断：这套后端更像“可用的叙事内核”，而不是“可演化的世界引擎”。** 叙事内核的证据是事件不可变链、归属锁、证据锚定记忆与秘密拦截都已真实闭环；世界引擎缺口的证据是没有时间自主推进、没有规则/状态机、没有集合建模与查询层。

---

## 一、backend/ 已实现的核心模块

### 1.1 模块成熟度表

| 模块 / 路径 | 职责（一句话） | 核心数据结构 | 对外接口（关键入口） | 写入路径与持久化 | 成熟度 |
|---|---|---|---|---|---|
| **entities** `backend/entities/` | 管理世界实体及其公开/秘密分层 | `EntityRecord`（公开属性、identity_core、secrets），`backend/entities/models.py:72-145` | `EntityService.create_entity / public_view / secret_values / update_profile / identity_seal`，`service.py:41-165` | 单文件 `entities.json`，整文件读写；写路径 `JsonEntityRepository.upsert`，`repository.py:67-79` | **可用**（核心链路已接线，`update_profile`/`identity_seal` 仅测试调用） |
| **cognition** `backend/cognition/` | 管理角色对他人/世界的主观信念与私有笔记 | `Belief`（置信度+证据锚点）、`PrivateNote`，`models.py:54-156` | `observe / apply_evidence / add_private_note / reveal_private_note / snapshot / decay`，`service.py:48-176` | 单文件 `cognition.json`，`_save` 整文件覆盖，`service.py:212-217` | **可用**（主链路只用 `observe`；其余方法仅测试调用） |
| **events** `backend/events/` | 维护不可变事件流与场景钟 | `EventRecord`（双时态、哈希链、归属锁），`SceneState`，`models.py:32-168` | `advance_time / append_user_message / append_ai_reply / list_events / mainline / verify_integrity / amend_event / append_correction`，`service.py:25-179` | `events.jsonl` 追加 + fsync，`repository.py:71-92`；`scene.json` 原子替换，`repository.py:128-148` | **可用（写）/ 无读接口**（无 HTTP 查询入口） |
| **memory** `backend/memory/` | 带来源锚点的分层记忆与遗忘降级 | `MemoryItem`（active/archive、importance、anchor），`models.py:61-84` | `remember / recall / degrade / stats / recent`，`service.py:36-179` | 单文件 `memories.json`，`save_all` 整文件覆盖，`repository.py` | **可用**（检索为词面重叠，非语义检索） |
| **characters** `backend/characters/` | 角色配置注册表与角色名册 | `CharacterConfig`（JSON 优先），`registry`，`roster.py` 常量 | `CharacterRegistry.load_all/get`，`__init__.py:113-145` | 只读 `characters/<id>/data/character.json`；当前仅 3 个角色目录 | **可用（限 3 角色）**；旧 `.py` 加载分支未完整实现，`__init__.py:92-110` |
| **场景/世界（v2）** `events.SceneState` | 记录地点/叙事时间/事件计数 | `SceneState` 仅 7 个字段，`models.py:146-168` | `advance_time / move_scene / scene_snapshot` | `scene.json` | **半成品**（只有时钟，无状态机；`move_scene` 未被调用） |
| **世界状态（v1）** `backend/world_state.py` | 提供 v1 的模拟天数、天气、宿舍活动、地点事件 | 进程内单例 `WorldState`，硬编码池，`world_state.py:5-47` | `get_world_summary / get_time_of_day / get_weather / get_location_event` | **无持久化**，重启归零 | **半成品**（硬编码；v2 不读取） |
| **services（v2）** `v2_reply_engine.py` | 将 v2 公开上下文拼成提示词并调用模型 | 无自有模型；`LLMReplyEngine`，`v2_reply_engine.py:14-74` | `get_llm_reply_engine()` | 无持久化 | **可用** |
| **services（v2）** `secret_guard.py` | 在回复落库前做秘密/自报真名硬拦截 | `RedactionResult`，`secret_guard.py:35-42` | `redact_secrets / extract_reported_real_names` | 无持久化 | **可用**（有测试覆盖） |
| **services（v1）** `engine_service.py` + `background_service.py` | 装配 v1 的十余个认知子引擎；后台每 60s 推进 v1 角色状态 | `EngineService` 实例缓存，`engine_service.py:33-87` | `get_engine / get_reply / get_reply_stream / get_state_snapshot` | `data/runtime/save/*.json` 整文件覆盖（`infra/persistence.py:24-33`）+ SQLite + `memory.json` | **可用（遗留）**，仍在 `run.py:27/45` 启动 |
| **infra** `infra/persistence.py`、`infra/memory_store.py`、`backend/event_bus.py` | v1 存档、v1 世界账本、进程内事件总线 | `MemoryStore`（事件/认知/secrets）、`bus` | `save_full_state / load_full_state`；`record_cognition / add_event / get_secrets`；`publish / subscribe` | 存档 JSON（`persistence.py:24-33`）；`memory.json`；`event_bus` 仅内存、上限 50 条（`backend/event_bus.py:4-54`） | **可用（遗留）/ event_bus 半成品** |
| **infra** `attribution_middleware.py` | v1 归属校验中间件 | `AttributionMiddleware` | `wrap` | 无持久化 | **可用（仅 v1 接线）** |
| **routes** `backend/routes/` | HTTP 入口，v2 仅 1 条 | 见各文件 | v2：`chat_v2_routes.py:25-70`；v1：`chat_routes.py:16-172`；其余读 v1 `world_state` / `event_bus` / v1 记忆（`routes/events_routes.py:3-6`） | **v2 仅写不读** | **v2 路由 = 可用（单入口）；其余 = 半成品/占位**（见第 4 节） |
| **api** `router.py / model_registry.py / siliconflow_adapter.py` | 多平台模型故障切换与 SSE 适配 | 平台表 + 失败回退 | `ModelRouter.call / call_stream`，`router.py:28-136` | 无持久化 | **可用** |

### 1.2 总体判断

**【事实】** v2 四域（entities/cognition/events/memory）内部边界清楚、测试覆盖核心不变量，属于“可运行”；**【推断】** 但它缺少世界引擎必备的三件事：可查询的世界状态、可自主推进的时间、可配置的规则/权限。因此整体仍应归类为**叙事内核**。

---

## 二、v2 流水线在 `orchestrator.py` 中的真实执行顺序

入口：`POST /api/v2/chat` → `chat_v2()`（`backend/routes/chat_v2_routes.py:25-70`）→ `get_orchestrator().handle_chat(...)`（`backend/orchestrator.py:93-293`）。

| # | 动作 | 调用模块 | 副作用 | 证据 |
|---|---|---|---|---|
| 1 | 入参校验与默认值；可选初始化 LLM 引擎 | `chat_v2_routes` / `services.v2_reply_engine` | 无持久化；初始化失败仅降级，不影响链路 | `routes/chat_v2_routes.py:27-53` |
| 2 | 实体解析：角色公开视图、用户实体确保存在 | `EntityService` | **首次用户自动建实体 → 写 `entities.json`** | `orchestrator.py:118-125`；建实体 `orchestrator.py:306-331` |
| 3 | 场景钟推进：+1 分钟、`tick+1`、可选 `location` | `EventService` / `SceneState` | **写 `scene.json`** | `orchestrator.py:127-129`；`events/service.py:25-32`；`events/models.py:158-168` |
| 4 | 先写用户事件（作为认知/记忆锚点） | `EventService.append_user_message` | **写 `events.jsonl` + 回写 `scene.json`（event_count/last_event_id）** | `orchestrator.py:131-143`；`events/service.py:86-103, 51-84` |
| 5 | 认知衰减 + 由公开观测更新信念 | `CognitionService.observe` | **写 `cognition.json`** | `orchestrator.py:145-161`；`cognition/service.py:48-84` |
| 6 | 召回活跃记忆（默认不含归档） | `MemoryService.recall` | 读 `memories.json`；命中项会**回写 `access_count/last_accessed`** | `orchestrator.py:163-165`；`memory/service.py:78-131` |
| 7 | 组装纯公开上下文（角色/用户/信念/记忆/场景/用户事件） | 无 | 无持久化 | `orchestrator.py:167-181` |
| 8 | 调用 LLM 生成回复；失败则确定性兜底 | `ReplyEngine` / `api.router` / `default_reply_engine` | 外部网络 I/O；异常写 `trace.reply_error` | `orchestrator.py:182-191`；兜底 `orchestrator.py:43, 188-189` |
| 9 | **secret_guard 硬拦截**：汇总 secrets + 本轮自报真名，命中即替换 | `services.secret_guard` + `EntityService.secret_values` | 无持久化；产出 `secret_blocked / hits` | `orchestrator.py:193-223`；`secret_guard.py:137-165` |
| 10 | 写 AI 事件（`causal_parent=用户事件`） | `EventService.append_ai_reply` | **写 `events.jsonl` + 回写 `scene.json`** | `orchestrator.py:225-238`；`events/service.py:105-122` |
| 11 | 双事件锚定写记忆（用户消息 + AI 回复），再执行遗忘降级 | `MemoryService.remember / degrade` | **写 `memories.json`（两次 remember + 一次 degrade）** | `orchestrator.py:240-267`；`memory/service.py:36-74, 138-163` |
| 12 | 读快照并返回响应（含 trace 分阶段耗时） | `EventService / CognitionService / MemoryService` | 只读 `scene.json / cognition.json / memories.json` | `orchestrator.py:269-293` |

### 2.1 三个必须标出的赋值/分支点

- **事件双时态赋值点**：`event_time = scene.narrative_time`、`record_time = utcnow_iso()`，二者在 `EventRecord` 构造时一次性写入，`events/service.py:66-79`（字段定义 `events/models.py:44-45`）。
- **initiator 归属赋值点**：用户事件在 `orchestrator.py:133-142` 传入 `user_view["name"]`，`append_user_message` 固定 `initiator_kind=user`（`events/service.py:97`）；AI 事件在 `orchestrator.py:226-237` 传入角色名，`append_ai_reply` 固定 `initiator_kind=ai`（`events/service.py:116`）。`ai` 事件在构造阶段即被锁定（`EventRecord.__post_init__`，`events/models.py:58-85`），后续 `amend_event` 会被拒绝（`events/service.py:153-159`）。
- **secret_guard 拦截阶段**：第 9 步，位于**回复生成之后、AI 事件落盘之前**（`orchestrator.py:193-223`）。这保证事件流与记忆里不会出现明文；`secret_blocked` 作为一等字段返回（`orchestrator.py:274`）。
- **LLM 失败兜底分支**：第一层在 `orchestrator.py:183-189`（异常 → 空串 → `default_reply_engine`）；第二层在路由初始化失败时直接不注入引擎（`chat_v2_routes.py:45-53`）；第三层在 `ModelRouter` 全平台失败时返回固定沉默句（`api/router.py:79-81`）。

### 2.2 两个从代码可直接确认的异常点

- **【事实】用户事件与 AI 事件的 `event_time` 必然相同**：第 3 步只推进一次，第 10 步不再推进，因此同一轮对话的两条事件共享叙事时间。
- **【事实】写操作无事务包裹**：第 3/4/5/6/10/11 步分别写四个文件，`orchestrator.py` 对这些存储调用没有 try/except 与回滚；一旦第 5 步失败，第 4 步的用户事件已经落盘，接口返回 500，事件流却已前进。

---

## 三、概念落地盘点

| 概念 | 判定 | 代码证据 | 缺口 |
|---|---|---|---|
| **1. 场景状态机**（SceneState、tick、场景钟） | **部分实现** | `SceneState` 仅 `scene_id/location/narrative_time/tick/event_count/last_event_id/mainline_thread`，无状态枚举或阶段字段，`events/models.py:146-168`；`advance()` 只做分钟加法与 `tick+1`；`advance_time` 每次请求固定 +1 分钟，`orchestrator.py:128`；场景落 `scene.json`，`events/repository.py:128-148` | 无状态转移（进入/离开/阶段/触发条件）；无场景事件；无自主 tick（纯请求驱动）；`move_scene` 有实现但**全仓无调用**；v1 是另一套时间源（昼夜读墙钟 `world_state.py:61-72`、天气按轮数切换 `:76-86`），与 v2 叙事钟不互通 |
| **2. 事件主线控制**（mainline thread、causal_parent 链、主线/支线区分） | **部分实现** | `thread_id`（`events/models.py:42`）、`causal_parent`（`:51`）、`mainline_thread`（`:156`）字段齐全；AI 事件挂父链 `orchestrator.py:230`；`mainline()` 仅按 `mainline_thread` 过滤，`events/service.py:146-148`；补偿事件可继承线程，`events/service.py:161-179` | `mainline_thread` 除默认值与反序列化外**从未被赋值**（全仓检索仅 `models.py:191`）；线程只是客户端传入的字符串（`routes/chat_v2_routes.py:37`），无创建/切换/关闭接口；无“主线节点/支线关系”结构；因果链目前只覆盖 `用户事件→AI 回复` 一层；v1 事件（`infra/memory_store.py:121-139`）没有这些字段 |
| **3. 能力档位约束**（HSC 等级、权限/等级拦截） | **完全缺失** | backend 全部 `.py` 中检索 `HSC / 等级 / 权限 / tier` 无任何等级校验点；实体只有 `public_attributes`，`entities/models.py:72-145`；角色路由无权限过滤，`routes/character_routes.py:12-92`。HSC-12 仅存在于 `data/mock/hscData.js:12-31` 与 `docs/WORLD_ENGINE_ARCHITECTURE.md`（设计文档） | 没有等级/权限字段，没有行为前置校验。**最接近的替代物是 v1 的“信任验证”**：用户自称锚点角色时直接短路回复，不调模型，`lengxufan_core/dialogue_engine.py:114-147`、`trust_suspicion.py:72-85`；这属于身份核验，不是能力档位。**【未验证】** 前端是否自行做档位限制，不在本报告范围 |
| **4. 常识检索**（世界观常识库、地点/规则查询） | **仅有占位（静态模板 + 硬编码）** | v1 `SceneEngine` 读取 `character.json` 的 `scene_templates`（`lengxufan_core/cognition/scene_engine.py:30-31`；数据 `characters/lengxufan/data/character.json:948, 988`），拼成提示词上下文（`scene_engine.py:70-86`）；v1 另有硬编码天气池、宿舍活动、地点事件（`world_state.py:26-47, 100-117`）。v2 提示词只拿到 `location` 与 `narrative_time`，`services/v2_reply_engine.py:29, 55, 69-70` | 没有知识库/索引/检索函数，没有“地点→规则”查询；“常识”实际是写死的模板字符串。`routes/events_routes.py:71-81, 105-115, 149-159` 的 stub 只是 UI 兜底数据，不是检索结果。**【推断】** 若把“常识检索”定义为可维护的世界观条目 + 查询接口，则当前实现为 0 |

---

## 四、半成品清单（按影响面排序）

| 排序 | 项目 | 证据 | 影响 |
|---|---|---|---|
| 1 | **双栈并存**：v1（SQLite + `memory.json` + Chroma + `EngineService`）与 v2（四个 JSON/JSONL 文件）各有一套状态/记忆/事件，互不同步 | `services/engine_service.py:47-84`、`orchestrator.py:481-487`、`infra/memory_store.py`、`lengxufan_core/memory.py` | 前端 `/api/state` 读 v1（`routes/state_routes.py:6-8`），聊天依据来自 v2；玩家所见与 AI 所依据可能不一致。**最高影响** |
| 2 | **v2 世界状态不可查询/导出**：事件、认知、记忆只在一次 `/api/v2/chat` 响应里出现；`/api/events` 仍读 v1 的 `world_state`、`event_bus`、v1 记忆 | `routes/events_routes.py:11-25, 86-159`；v2 仅有 `verify_integrity`，`orchestrator.py:295-296` | 无法复盘、无法做世界观导出，也无法给其它模块提供世界快照 |
| 3 | **无统一事务/回滚**：一轮对话跨 4 个文件 6 次写 | `orchestrator.py:128, 133, 146, 164, 226, 242`；事件追加与场景回写分离，`events/service.py:80-83` | 进程崩溃或中间步骤失败会留下“有事件、无记忆/无认知”的半条链 |
| 4 | **场景推进是请求驱动且粒度固定**：每次 +1 分钟，无后台 tick | `orchestrator.py:128`；`events/models.py:158-168` | 没有“世界自己在走”；离线期间世界静止；同一轮两事件时间相同 |
| 5 | **v1 遗留链路仍在运行但 v2 不走**：`/api/chat`、`/api/chat/stream`、`/api/group_chat`、后台生活线程、Chroma 记忆 | `run.py:27, 45`；`routes/chat_routes.py:16-172`；`services/background_service.py:7-33` | 双份逻辑维护成本；v1 后台写盘与 v2 文件互不感知，存在数据分裂 |
| 6 | **只有测试调用、未接线的 v2 能力**：`entities.update_profile`、`identity_seal`、`cognition.apply_evidence / add_private_note / reveal_private_note`、`events.move_scene / amend_event / append_correction`、`memory.recent` | 全仓检索仅命中 `tests/test_v2_architecture.py`（如 `:102, 169, 192, 222`）与定义处 | 能力存在但无入口，世界引擎无法通过业务链路触发 |
| 7 | **占位数据/桩**：成就列表为空；事件接口返回 `stub_*`；群聊插话队列只存不触发；名册注释标注“临时占位” | `routes/achievement_routes.py:6-12`；`routes/events_routes.py:71-81, 105-115, 149-159`；`lengxufan_core/group_chat.py:13, 54-62`；`characters/roster.py:20-29` | 前端可能展示“假有数据”；群聊主动性没有真实调度 |
| 8 | **角色旧格式加载分支不完整**：无 `character.json` 时只加载 persona，其余字段缺失 | `characters/__init__.py:92-110`（注释明示“此处省略”） | 新增角色若无 JSON，会静默降级为半配置 |
| 9 | **v2 记忆检索退化为词面重叠**：按 token 交集 + 重要度 + 时间衰减排序，无向量/语义检索 | `memory/service.py:94-107`；对比 v1 的 Chroma，`lengxufan_core/memory.py:81-100` | 长线剧情召回质量受限，且与 v1 检索能力不对等 |
| 10 | **两套秘密拦截实现**：v1 在 Prompt 层 fail-closed 扫描；v2 在回复后做替换 | `lengxufan_core/prompt_assembler.py:73-80, 128-129`；`services/secret_guard.py:137-165` | 规则与覆盖范围不一致，新增秘密字段需改两处 |

---

## 五、给下一阶段的三个最关键缺口（按优先级）

1. **统一状态源**：先明确 v2 为唯一事实源，或将 v1 的 `/api/state`、`/api/events` 改为投影 v2；否则任何世界引擎设计都会建立在两套互相矛盾的现实上。
2. **补齐世界读模型与事务边界**：为 events/cognition/memory 增加查询与快照接口，并在 `handle_chat` 外层定义一个“要么全成、要么补偿”的提交策略。
3. **把“世界会自己走”做出来**：场景状态机（阶段/进入离开/触发）+ 独立 tick 调度，替代当前“每次聊天 +1 分钟”的伪时间；能力档位与常识检索应作为规则层挂到该 tick/查询链上，而不是继续散落在提示词模板里。
