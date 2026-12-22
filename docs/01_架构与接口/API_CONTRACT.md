# API_CONTRACT · 当前后端接口契约

> 依据 2026-12-21 `backend/routes/`、蓝图注册和真实 `app.url_map` 复核。当前共 **44 个 API**；`/`、`/<path:filename>`、`/api/<path:subpath>` 是应用/回退规则，不计入 API 数。

## 1. 通用约定

- 除特别说明外，请求和响应使用 UTF-8 JSON；写接口要求 JSON 对象。
- 业务错误通常返回 `{"error":"..."}` 和相应 HTTP 状态；`OrchestrationError` 可附带额外 payload。
- 路径中的 `entity_id` 含冒号时，客户端应正确进行 URL 编码。
- 实体公开视图不包含 `identity_core` / `secrets`。不要通过 API 文档假设可读取秘密。
- `limit` / `offset` 的非数字输入通常在路由层返回 400；具体范围见各端点。
- 当前蓝图由 `backend/routes/__init__.py` 注册。文件中存在但未注册的历史端点不属于本契约。

### 数量核对

| 分组 | 数量 |
|---|---:|
| auth | 5 |
| V2 对话 | 2 |
| V2 状态/实体/关系/解读 | 8 |
| 世界时钟/自主决策 | 5 |
| 导出 | 3 |
| 导入 | 2 |
| 规则 | 2 |
| 矩阵 | 2 |
| 世界档案 | 15 |
| **合计** | **44** |

## 2. 认证 `/api/auth`

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `POST /api/auth/register` | JSON：`username` 至少 2 字符，`password` 至少 3 字符 | `message`、`user_id`、`username`、`role`；写入 Flask session |
| `POST /api/auth/login` | JSON：`username`、`password` | 同上；凭证错误返回 401 |
| `POST /api/auth/guest` | 无必需参数 | 创建游客，返回 `message`、`user_id`、`username`、`role` 并写 session |
| `POST /api/auth/logout` | 无 | `message=已退出`，清空 session |
| `GET /api/auth/me` | 依赖 session | `user_id`、`username`、`role`；未登录返回 401 |

认证用户与 V2 世界实体是两层数据；登录成功不等于已经调用 `/api/v2/identity` 初始化公开人设。

## 3. V2 对话

### 3.1 `POST /api/v2/chat`

用户向角色发起一轮对话。

| JSON 字段 | 必需 | 当前默认/约束 |
|---|---|---|
| `message` | 是 | 去除首尾空白后非空，最多 2000 字；空消息 400，过长 413 |
| `user_id` | 否 | 请求值 → session `user_id` → `demo` |
| `char_id` | 否 | `lengxufan` |
| `session_id` | 否 | 由 pipeline 按角色/用户生成 |
| `thread_id` | 否 | `main` |
| `location` | 否 | 缺省时由消息意图或当前场景决定 |
| `use_llm` | 否 | 缺省读 `VB_V2_USE_LLM`，默认启用；引擎初始化失败可走确定性兜底 |

200 响应要点：`version`、`reply`、`secret_blocked`、`char_id`、`user_id`、`session_id`、`dialog_type`、`character`、`user`、`events.user`、`events.ai`、`cognition`、`recalled_memories`、`memory`、`scene`、`trace`、`elapsed_ms`。

### 3.2 `POST /api/v2/char_chat`

角色 A 向角色 B 发言，共享 V2 pipeline，但 `dialog_type=char_char`。

| JSON 字段 | 必需 | 当前默认/约束 |
|---|---|---|
| `speaker_char_id` | 是 | 非空，角色必须存在 |
| `target_char_id` | 是 | 非空，角色必须存在 |
| `message` | 是 | 非空，最多 2000 字 |
| `session_id` | 否 | 角色轮缺省为 `speaker:target` |
| `thread_id` | 否 | `main` |
| `location` | 否 | 同 chat 场景解析 |
| `channel` | 否 | `public`；契约使用 `public` 或 `private` |
| `use_llm` | 否 | 同 chat |

响应包含 chat 的主要字段，并额外包含 `speaker_char`、`speaker_char_id`；`character` 是目标角色，`user` 槽位在角色轮中承载说话者公开视图。

**渠道边界**：`private` 仍写输入/AI 事件，但跳过公开 co-presence 传播与 char reply 扩散。当前路由没有对其它 channel 字符串单独做枚举 400，pipeline 将非 `public` 值走跳过公开传播分支；调用方只应传 `public` / `private`，不要依赖这种宽容行为。

## 4. V2 状态、实体、关系与内心

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `GET /api/v2/state` | query：`char_id=lengxufan`；可选 `user_id`、`session_id`、`thread_id` | `version`、`char_id`、`user_id`、`session_id`、`character`、`user`、`cognition_snapshot`、`recent_events`、`scene_state` |
| `POST /api/v2/identity` | JSON：必需 `user_id`、`name`；可选 `char_id=lengxufan`、`identity`、`persona`、`tags` | 幂等建立/更新用户公开身份；返回 `version`、`char_id`、`user_id`、`user_entity_id`、`character`、`user`、`created` |
| `GET /api/v2/entities` | query：`type=all\|character\|faction`、`q`、`limit=50`（1–200）、`offset=0`（≥0） | `version`、`type`、`total`、`limit`、`offset`、`items`、`facets`；items 为公开视图 |
| `POST /api/v2/entities` | JSON：`name`、`entity_type`、可选 `public_attributes`；query：`overwrite=false` | 创建实体并同步 Markdown 世界档案，返回世界档案服务的实体/文件结果 |
| `GET /api/v2/relations` | query：可选 `source`、`type`；`limit=50`（1–200）、`offset=0`（≥0） | `version`、`total`、`items`、`facets`；读取关系台账，不等同于 relationship_stages |
| `GET /api/v2/entities/<entity_id>/markdown` | 路径：`entity_id` | `text/markdown; charset=utf-8` 原文；失败为 JSON error |
| `PUT /api/v2/entities/<entity_id>` | JSON：`public_attributes` | 更新公开属性并同步 Markdown，返回实体/文件更新结果 |
| `GET /api/v2/interpretations` | query：可选 `entity_id`；`limit=20`，小于 1 归为 1，最大 200 | `version=v2`、过滤后 `total`、按 `created_at` 降序的 `items`；文件不存在返回空列表 |

补充边界：

- `/identity` 的 `name` 非空且最多 40 字；`identity`、`persona` 各截取最多 80 字。该接口不为身份初始化伪造世界事件或推进时钟。
- `/interpretations` 跳过空行和坏 JSON 行，不读取 secrets。当前实现直接读 `paths.V2_DATA_DIR/interpretations.jsonl`，并非从 orchestrator 的 `data_dir` 参数取路径；使用自定义数据目录做联调时必须注意这一现状。
- `/entities` 列表的 `type` 当前只接受 `character`、`faction`、`all`；不要因为种子里有 item 就自行假设 `type=item` 已被列表 API 接受。

## 5. 世界时钟与自主决策 `/api/v2/world`

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `POST /api/v2/world/start` | 无必需参数 | 保存并返回完整 `scene` 对象，世界进入运行状态 |
| `POST /api/v2/world/stop` | 无必需参数 | 保存并返回完整 `scene` 对象，世界停止运行 |
| `POST /api/v2/world/tick` | JSON：可选 `minutes=5`、`source=manual` | `effective_minutes`、醒睡前后的集合/布尔字段、`woke_up`、`fell_asleep`、`autonomy`、`integrity`、`scene` |
| `POST /api/v2/world/autonomy/run` | 无必需参数 | `autonomy`（触发/跳过/执行结果）和事件链 `integrity` |
| `GET /api/v2/world/state` | 无 | `scene`、`awake_chars`、`sleeping_chars` |

`tick` 的醒睡字段包括 `was_sleeping_before`、`is_sleeping_after`、`awake_after`、`sleeping_after`。tick 后会隔离尝试一次 autonomy；autonomy 失败不覆盖 tick 主结果，而体现在 `autonomy.reason`。

当前 world_clock 路由不启动后台线程。调用方需要推进时显式调用 tick；“start 后服务器自动后台无限 tick”不是当前契约。

## 6. 导出 `/api/export`

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `GET /api/export/novel_outline` | `char_id=lengxufan`、可选 `user_id`、`session_id`、`thread_id=main`、`limit=20`、`format=markdown\|md\|json` | Markdown 时返回内联 `.md`；JSON 时返回大纲 meta 与 `markdown` |
| `GET /api/export/world_bundle` | `format=markdown\|md\|html\|json` | 分别下载 Markdown、自包含 HTML，或返回世界包 JSON；响应带附件文件名 |
| `GET /api/export/conversation` | 可选 `char_id`、`thread_id`、`session_id`、布尔 `include_memories`、`include_cognition`、`out_dir` | `file_path`、`event_count`、`memory_count`、`included_memories`、`included_cognition`、前 500 字 `preview` |

大纲/世界包导出只读世界状态；对话导出会写独立导出文件，但不修改源 events/memories/cognition/entities/scene。`out_dir` 是服务端文件系统参数，公网暴露前必须另做路径权限治理。

## 7. 导入 `/api/import`

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `POST /api/import/from_path` | JSON：至少提供 `path` 或 `paths`；其余选项由路径导入服务解析 | 返回路径导入结果；绝对路径经过白名单校验，越界可返回 403 |
| `POST /api/import/parse_text` | JSON：`files`；可选 `use_llm=true`、`batch_note`、`dry_run=false` | 返回文本解析/导入服务结果；`dry_run=true` 用于预览而不应用写入 |

这是服务端路径/文本处理能力，不是浏览器文件上传接口。`from_path` 的路径是服务器可见路径；公网部署不能把它理解为普通用户可任意读取服务器目录的能力。

## 8. 规则 `/api/rules` 与 `/api/world/events`

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `POST /api/rules/evaluate` | JSON：可选 `char_id`；空对象表示评估全部角色 | `version`、当前 `tick`、`char_id`、`rules_evaluated`、新增 `events`、`duplicates`、`skipped` |
| `GET /api/world/events` | query：可选 `rule_id`；`limit=50`、`offset=0`，范围由规则服务校验 | `version`、`rule_id`、`total`、`limit`、`offset`、`items` |

这里读取的是**规则引擎合成事件** `rules_events.jsonl`，不是主对话事件链 `events.jsonl`。

## 9. 矩阵 `/api/world`

当前没有独立的 `/api/matrix/*` 蓝图前缀，实际端点如下。

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `POST /api/world/matrix/compose` | JSON：`dimensions`，每项按矩阵维度/选项结构 | `cells`、`dimensions_echo`、`cell_count`；每个 cell 含 `cell_id`、`slices`、`title`、`placeholder`、`tension` |
| `POST /api/world/generate_from_matrix` | JSON：`slices`、`entity_type=character\|faction`；可选 `seed`、`use_llm=true`、`dry_run=false`、`tension_key` | `entity`、`archetype`、`relations`、`story`、`seed`、`parse_mode`、`dry_run` |

`seed` 若提供，必须是 0–2147483647 的整数。`dry_run` 与正式生成在持久化上的差异由 MatrixService 执行，调用方应保留响应中的 `dry_run` 标识。

## 10. 世界档案 `/api/world`

### 10.1 配置、扫描与同步

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `GET /api/world/config` | 无 | `world_dir`、`exists`、`writable`、`file_counts`（characters/factions/scenes） |
| `POST /api/world/config` | JSON：`world_dir`，必须是符合校验的绝对路径 | 创建/切换目录并返回同 config 结构 |
| `POST /api/world/rescan` | JSON：可选 `full=false` | 返回 Markdown 反扫实体库的结果统计/问题信息 |
| `POST /api/world/sync` | 无必需参数 | 按 SHA-256 增量同步并返回同步结果；未变更文件不重写 |
| `GET /api/world/tree` | 无 | 返回世界目录树对象 |
| `GET /api/world/changes` | query：可选 `since` | 返回自指定同步点以来的变化结果 |

`POST /world/config` 修改当前世界档案服务对象的目录，不应被理解为已写入持久化环境配置；稳定部署仍应使用 `VB_WORLD_DIR` 并在重启后核对实际目录。

### 10.2 文件与目录操作

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `GET /api/world/file` | query：`path`，别名 `p`；相对 World 路径或白名单内绝对路径 | 返回文件正文及对应元信息对象 |
| `POST /api/world/mkdir` | JSON：`path` | `path`、`created=true` |
| `POST /api/world/move` | JSON：`source`、`target_dir` | 返回移动后的路径及实体/文件联动结果 |
| `POST /api/world/delete` | JSON：`path`、可选 `recursive=false` | `path`、`deleted=true`，以及必要的 `marked_source_missing` |
| `POST /api/world/rename` | JSON：`path`、`new_name` | 返回重命名后的文件/实体结果 |
| `POST /api/world/open_folder` | JSON：可选 `path` | 在服务器桌面环境打开目录并返回操作结果；依赖本机 OS 能力 |

这些端点会修改服务端文件或调用本机桌面能力。公网部署前必须补认证、授权、路径边界与审计，不应原样作为匿名公共写接口暴露。

### 10.3 实体正文与分解

| 方法与路径 | 参数 | 成功响应要点 |
|---|---|---|
| `GET /api/world/entity/<entity_id>` | 路径：`entity_id` | 返回实体、文件、关系、来源等世界档案详情对象 |
| `PUT /api/world/entity/<entity_id>/body` | JSON：`content`；可选 `expected_hash`、`mode=replace`、`base_mtime` | 更新正文并返回实体、文件/hash/同步结果；hash/mtime 用于冲突控制 |
| `POST /api/world/decompose` | JSON：`keyword`；可选 `entity_type=all`、`use_llm=true`、`depth=2`、`limit=6` | 返回世界分解服务生成的结构化结果 |

`/api/v2/entities/<id>` 主要更新公开属性；`/api/world/entity/<id>/body` 主要更新 Markdown 正文。两者不能混为同一个写操作。

## 11. 应用级非 API 规则

| 规则 | 作用 |
|---|---|
| `GET /` | 服务 `frontend/dist/index.html`；dist 缺失时返回构建提示页 |
| `GET /<path:filename>` | 服务 dist 静态资源或无扩展名 SPA 回退；缺失的带扩展名资源返回 404 |
| `/api/<path:subpath>` | 未匹配 API 返回 JSON 404，避免被 SPA 回退吞掉 |

这些规则解释前端/404 行为，不计入 44 个业务 API。

## 12. 已废弃、未注册的 V1 路由

以下路径来自保留的历史路由文件或旧文档，**不是当前可用契约**：

- `/api/chat`、`/api/chat/stream`、`/api/group_chat`
- `/api/state`
- `/api/characters` 及其子路径
- `/api/conversations`、`/api/annotate`
- 旧成就、通知、dev、V1 events 等蓝图端点

若调用返回未知 API 404，先核对 `routes/__init__.py`，不要通过 SPA 页面或旧文档判断端点仍存在。
