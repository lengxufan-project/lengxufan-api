# 聊天主链路修复报告（CHAT_E2E_FIX）

> 夜间无人值守执行。未执行 `git commit` / `git push`，未改动桌面源文件。
> 验证在隔离数据目录 `%TEMP%\nightrun_v2_data`、端口 `5001`、`VB_V2_USE_LLM=0` 下完成，避免污染现有世界数据。

## 一、结论

身份初始化 → 连续 3 轮 chat → `/api/v2/state` 已真实跑通，全部返回 HTTP 200：

- 身份初始化返回真实 `char_id: "lengxufan"`、`user_entity_id: "user:e2e_20261106"`、`created: true`；
- 连续 3 轮 `/api/v2/chat` 全部 200，场景从 `307室` 迁移到 `食堂`；
- `/api/v2/state` 200，`scene.location` = `食堂`、`mainline_goal` = `我想去食堂吃点东西`、`mainline_status` = `active`；
- 同一用户重复初始化返回 `created: false`，没有重复建实体；
- 未知 `char_id` 返回结构化 404（`code: unknown_char_id` + `available_char_ids`），前端可自动纠正；
- 后端全量 `pytest`：`120 passed`；
- 前端最终版本（含 PWA 与自动纠正分支）复跑：`npm run build` 与 `npx eslint src` 均为退出码 0，`dist/sw.js` 已生成。

## 二、根因：`char_id: "system"` 是谁发出来的

真实调用链：

```
IdentitySetupView（身份初始化页提交）
  └─ useIdentityStore.submitIdentity()
       └─ sendV2Chat('我已就绪', { charId: 'system', userId })
            └─ POST /api/v2/chat  { "message": "我已就绪", "char_id": "system", "user_id": "<UID>" }
                 └─ orchestrator.handle_chat()
                      └─ _resolve_char_entity_id('system')  -> 'character:system'
                           └─ EntityService.public_view('character:system')
                                └─ EntityNotFound
                                     └─ 404 { "error": "角色实体不存在: system" }
```

前端随后把**任何失败**都当成“后端不可用”：

```
submitIdentity 失败
  └─ 写 localStorage["lengxufan-identity-fallback"]
  └─ submitStatus = 'ready'，直接进入 Hub
```

后果：

1. 身份初始化阶段**没有创建任何 user 实体**，用户填写的名字、身份、人设、隐藏标签只存在浏览器本地；
2. 后端从未返回过真实 `char_id`，前端也没有持久化 `char_id`；
3. 后续聊天继续硬编码 `charId: 'lengxufan'`，`userId` 来自 AuthView 生成值。聊天本身能跑，但身份档案与后端实体是两套数据；
4. `/api/v2/state` 同样硬编码 `lengxufan`，新 `user_id` 在首轮聊天前不存在，会得到 404；
5. 前端兜底把 404 伪装成成功，导致“看起来进了主流程，实际身份链路没打通”。

补充：`角色实体不存在: system` 不是 `/api/v2/chat` 主流程自身崩溃，而是身份初始化借用了 chat 接口、并传了一个不存在的角色 ID。聊天主流程此前被兜底掩盖，未被真实验证。

## 三、修复方案

采用“幂等身份初始化 + 真实 ID 回传 + 结构化错误”的组合，不伪造实体、不放宽 chat 接口。

### 后端

1. 新增 `POST /api/v2/identity`
   - 幂等创建/更新 `user:<user_id>` 实体；
   - 返回 `char_id`、`user_id`、`user_entity_id`、`created`；
   - 只写实体，不写事件、不推进场景钟、不写认知/记忆；
   - 对 `user:demo` 等权威种子只合并非敏感公开属性，不改公开名；对自动占位用户可更新公开名。
2. `EntityService.apply_user_identity()`
   - 仅允许 `entity_type == "user"`；
   - 只改 `name` / `public_attributes` / `metadata`；
   - `IdentityCore` 与 `secrets` 保持冻结，敏感键继续被拒绝。
3. 未知 `char_id` 结构化错误
   - `/api/v2/chat` 与 `/api/v2/state` 返回：
     ```json
     {
       "error": "未知角色实体: <char_id>",
       "code": "unknown_char_id",
       "char_id": "<char_id>",
       "available_char_ids": ["huangjingyun", "lengxufan", "yeqingci"],
       "hint": "请先调用 POST /api/v2/identity 获取可用的 char_id"
     }
     ```
   - 不再返回无法处理的裸 404 文案。

### 前端

1. 新增 `identityApi.js`，调用 `POST /api/v2/identity`；
2. `useIdentityStore`
   - 持久化 `charId`、`entityId`；
   - 身份初始化成功后直接用后端返回的 `char_id`；
   - 遇到 `unknown_char_id` 时用 `available_char_ids` 自动纠正一次并重新初始化；
   - 本地 localStorage 兜底只保留给真正不可达的网络/服务异常。
3. `useChatSender`
   - 聊天 `charId` 改为读取身份 store，不再硬编码；
   - 用户消息显示名改为身份档案名字。
4. `useV2StateStore`
   - `/api/v2/state` 的 `char_id` / `user_id` 统一读取身份 store。
5. PWA（次要项）
   - 新增 `public/sw.js`：应用外壳离线缓存，`/api` 请求完全不拦截；
   - 仅生产构建注册，开发环境热更新行为不变。

## 四、改动文件

后端：

- `backend/orchestrator.py`
  - 新增 `init_identity()`、`_unknown_character_error()`、`_character_aliases()`、`_normalize_identity_tags()`；
  - `handle_chat` / `state_view` 未知角色改为结构化错误。
- `backend/entities/service.py`
  - 新增 `apply_user_identity()`。
- `backend/routes/state_v2_routes.py`
  - 新增 `POST /api/v2/identity`；错误响应合并 `exc.payload`。
- `backend/routes/chat_v2_routes.py`
  - 错误响应合并 `exc.payload`。

前端：

- `frontend/src/api/identityApi.js`（新增）
- `frontend/src/features/Profile/stores/useIdentityStore.js`
- `frontend/src/features/Chat/utils/useChatSender.js`
- `frontend/src/features/Chat/stores/useV2StateStore.js`
- `frontend/src/main.jsx`（注册 Service Worker）
- `frontend/public/sw.js`（新增）

文档：

- `docs/API_CONTRACT.md`（新增 2.30 身份初始化章节；更新未知角色错误码）
- `docs/CHAT_E2E_FIX.md`（本报告）

## 五、真实验证证据

### 5.1 启动被测服务

```powershell
$env:PORT='5001'
$env:VB_V2_DATA_DIR='C:\Users\25497\AppData\Local\Temp\nightrun_v2_data'
$env:VB_V2_USE_LLM='0'
python run.py
```

### 5.2 身份初始化

```http
POST /api/v2/identity
{"user_id":"e2e_20261106","char_id":"lengxufan","name":"林知夏","identity":"夜间值守员","persona":"冷静、克制，说话很短","tags":{"chaos":2,"law":7,"deception":1}}
```

真实响应片段（HTTP 200）：

```json
{
  "version": "v2",
  "char_id": "lengxufan",
  "user_id": "e2e_20261106",
  "user_entity_id": "user:e2e_20261106",
  "created": true,
  "character": { "entity_id": "character:lengxufan", "name": "冷旭帆", "entity_type": "character" },
  "user": {
    "entity_id": "user:e2e_20261106",
    "name": "林知夏",
    "entity_type": "user",
    "public_attributes": {
      "declared_identity": "夜间值守员",
      "public_persona": "冷静、克制，说话很短",
      "identity_tags": { "chaos": 2, "law": 7, "deception": 1 },
      "note": "尚未建立权威身份档案"
    }
  }
}
```

### 5.3 连续 3 轮 chat

真实响应关键字段（三轮均为 HTTP 200）：

```json
// 第 1 轮：晚上好，307室的走廊今天很安静。
{
  "scene": { "location": "307室", "mainline_goal": "", "mainline_status": "idle", "mainline_turns": 0 }
}

// 第 2 轮：我想去食堂吃点东西，你带我一起吧。
{
  "scene": { "location": "食堂", "mainline_goal": "我想去食堂吃点东西", "mainline_status": "active", "mainline_turns": 0 }
}

// 第 3 轮：食堂今天的菜怎么样？
{
  "scene": { "location": "食堂", "mainline_goal": "我想去食堂吃点东西", "mainline_status": "active", "mainline_turns": 1 }
}
```

> 说明：本轮 `VB_V2_USE_LLM=0`，回复由确定性兜底引擎生成，用于验证链路与状态推进；打开真实模型后回复内容会不同，但请求/状态链路一致。

### 5.4 拉取 state

```http
GET /api/v2/state?char_id=lengxufan&user_id=e2e_20261106
```

真实响应片段（HTTP 200）：

```json
{
  "char_id": "lengxufan",
  "user_id": "e2e_20261106",
  "character.name": "冷旭帆",
  "user.name": "林知夏",
  "scene.location": "食堂",
  "scene.mainline_goal": "我想去食堂吃点东西",
  "scene.mainline_status": "active",
  "scene.narrative_time": "2026-09-01T08:03:00",
  "scene.tick": 3,
  "scene.info_channels": ["食堂有窗口阿姨，可以打听今天的菜和作息"]
}
```

### 5.5 幂等性

同一 `user_id` 再次 `POST /api/v2/identity`：

```json
{ "created": false, "user_entity_id": "user:e2e_20261106", "user.name": "林知夏" }
```

### 5.6 未知 char_id 不再裸 404

```json
HTTP 404
{
  "error": "未知角色实体: system",
  "code": "unknown_char_id",
  "char_id": "system",
  "available_char_ids": ["huangjingyun", "lengxufan", "yeqingci"],
  "hint": "请先调用 POST /api/v2/identity 获取可用的 char_id"
}
```

### 5.7 后端测试

```text
python -m pytest tests -q --disable-warnings --maxfail=1
120 passed
```

### 5.8 前端构建与 Lint

最终版本（加入 `public/sw.js`、`main.jsx` 注册、`useIdentityStore` 自动纠正分支）：

```text
npm run build   -> exit code 0（vite 重新产出 dist，assets/index-P8CFoBhZ.js，dist/sw.js 已生成）
npx eslint src  -> exit code 0（输出为空，日志文件 0 字节）
```

说明：此前一轮复跑曾被终端调度问题阻塞，已记入 `_NightRun_ErrorLog.md`；本次在终端恢复后真实跑通，结果如上。静态检查补充：`node --check frontend/public/sw.js` 已通过。

## 六、未做 / 注意事项

1. **运行中的 5000 端口后端未重启**：夜间未擅自终止用户正在运行的进程。新接口与修复需重启后端后才在 5000 生效；验证使用的是同一份代码在 5001 的新进程。
2. **`data/mock/huangjingyunChat.js` 未接入雷达角色表或聊天主流程**：雷达页当前点击角色后统一进入冷旭帆聊天（`App.jsx` 忽略了所选角色）。真正接入需要“按角色切换 char_id + 动态角色名”的改造，超出本次主链路修复范围。
3. **人名口径未统一**：新用户消息已改为显示身份档案名字；历史 mock 语料仍存在「陆银 ↔ 冷旭帆」写法，统一需要产品确认后再批量替换。
4. **PWA 已补 Service Worker**：仅在 `npm run build` 的生产产物中注册，离线能力限于应用外壳；`/api` 对话与状态请求不缓存，避免返回过期剧情。Service Worker 需要 HTTPS 或 localhost 才能生效。
5. 本次未提交 git，所有改动保留在工作区。

## 七、最终状态记录

| 项目 | 结果 |
|------|------|
| 后端 pytest | `120 passed` |
| 身份初始化 → 3 轮 chat → state | 全部 HTTP 200，真实执行 |
| 前端 build（最终版本，含 PWA） | 退出码 0 |
| 前端 lint（最终版本） | 退出码 0 |
| `frontend/dist/sw.js` | 已生成（随 build 产出） |
