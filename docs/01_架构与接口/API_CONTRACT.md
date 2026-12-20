# 冷旭帆 API 契约

> 生成时间：2026-09-02
> 最近更新：2026-11-05（新增 v2 实体列表/实体写接口、规则引擎、关系存储、极简导入与理念矩阵生成器，补充 faction 实体）
> 状态：LIVE（已对接）/ STUB（待实测）
> 说明：本文档列出所有后端 API 接口，前端修改 API 时必须同步更新此文档。

---

## 一、接口总览

| # | 方法 | 路径 | 作用 | 状态 |
|---|------|------|------|------|
| 1 | POST | `/api/auth/register` | 用户注册 | LIVE |
| 2 | POST | `/api/auth/login` | 用户登录 | LIVE |
| 3 | POST | `/api/auth/guest` | 游客登录 | LIVE |
| 4 | POST | `/api/auth/logout` | 登出 | LIVE |
| 5 | GET | `/api/auth/me` | 获取当前用户 | LIVE |
| 6 | GET | `/api/state` | 世界状态 + 角色快照 | LIVE |
| 7 | GET | `/api/characters` | 角色列表 | LIVE |
| 8 | GET | `/api/characters/status` | 所有角色状态摘要 | LIVE |
| 9 | GET | `/api/characters/<char_id>` | 角色详细信息 | LIVE |
| 10 | GET | `/api/characters/<char_id>/memories` | 角色记忆列表 | LIVE |
| 11 | GET | `/api/characters/<char_id>/debug-trust` | 调试信任值 | DEV |
| 12 | POST | `/api/chat` | 单角色对话（另有 `/api/chat/stream` 提供 SSE 流式） | LIVE |
| 13 | POST | `/api/group_chat` | 群聊 | LIVE |
| 14 | GET | `/api/conversations` | 对话历史 | LIVE |
| 15 | PUT | `/api/conversations/<id>/annotate` | 标注消息 | LIVE |
| 16 | GET | `/api/notifications` | 通知和活动 | LIVE |
| 17 | GET | `/api/achievements` | 成就列表 | STUB |
| 18 | GET | `/api/dev/stats` | 开发者统计 | DEV |
| 19 | POST | `/api/v2/chat` | v2 单角色对话（事件溯源 + 认知隔离 + 记忆流水） | LIVE |
| 20 | GET | `/api/v2/state` | v2 只读状态快照（认知 / 最近事件 / 场景） | LIVE |
| 21 | GET | `/api/export/novel_outline` | 只读剧情大纲导出（Markdown / JSON 元数据） | LIVE |
| 22 | GET | `/api/v2/entities` | v2 实体列表（公开视图 / 分页 / 搜索） | LIVE |
| 23 | POST | `/api/v2/entities` | 创建实体并生成 Markdown 档案 | LIVE |
| 24 | GET | `/api/v2/entities/<entity_id>/markdown` | 读取实体 Markdown 原文 | LIVE |
| 25 | PUT | `/api/v2/entities/<entity_id>` | 更新公开属性并局部同步 Markdown | LIVE |
| 26 | POST | `/api/rules/evaluate` | 规则交叉推演（只读世界状态） | LIVE |
| 27 | GET | `/api/world/events` | 读取规则事件（独立于事件哈希链） | LIVE |
| 28 | GET | `/api/v2/relations` | 实体关系列表（读时解析 target_name） | LIVE |
| 29 | POST | `/api/import/parse_text` | 极简文本导入（LLM / 规则双路径） | LIVE |
| 30 | POST | `/api/world/matrix/compose` | 理念矩阵网格合成（纯计算，不写库） | LIVE |
| 31 | POST | `/api/world/generate_from_matrix` | 从矩阵切片生成单个实体 + 冲突边 + 故事 | LIVE |
| 32 | GET | `/api/world/tree` | 世界目录文件树（文件系统实时投影） | LIVE |
| 33 | POST | `/api/world/mkdir` | 新建世界目录分类 | LIVE |
| 34 | POST | `/api/world/move` | 移动 md / 目录（同步 faction_path） | LIVE |
| 35 | POST | `/api/world/delete` | 删除文件/目录（仅标记 source_missing） | LIVE |
| 36 | GET | `/api/world/entity/<entity_id>` | 实体详情 + 视觉切片 + 文件状态 + 关系 | LIVE |
| 37 | GET | `/api/world/changes` | 自 `since` 后 mtime 变化的文件（轮询用） | LIVE |
| 38 | POST | `/api/world/decompose` | 宏观关键词解构（规则池兜底，纯推导不落库） | LIVE |
| 39 | POST | `/api/world/open_folder` | 在系统资源管理器中打开 world_dir 内目录 | LIVE |
| 40 | PUT | `/api/world/entity/<entity_id>/body` | 正文写回（stale 前置校验 + 原子写） | LIVE |
| 41 | POST | `/api/world/rename` | 同目录重命名 .md（entity_id 不变） | LIVE |
| 42 | POST | `/api/v2/identity` | 幂等建立玩家身份，返回真实 char_id 与 user_entity_id | LIVE |

---

## 二、接口详情

### 2.1 `POST /api/auth/register` — 用户注册

**请求参数**（JSON body）：
```json
{
  "username": "用户名（至少2字符）",
  "password": "密码（至少3字符）"
}
```

**成功响应**（200）：
```json
{
  "message": "注册成功",
  "user_id": 1,
  "username": "用户名",
  "role": "user"
}
```

**错误响应**（400）：
```json
{
  "error": "用户名已存在"
}
```
或
```json
{
  "error": "用户名至少2个字符"
}
```

**注意**：特殊用户名 `yingying` 注册时角色为 `developer`。

---

### 2.2 `POST /api/auth/login` — 用户登录

**请求参数**（JSON body）：
```json
{
  "username": "用户名",
  "password": "密码"
}
```

**成功响应**（200）：
```json
{
  "message": "登录成功",
  "user_id": 1,
  "username": "用户名",
  "role": "user"
}
```

**错误响应**（401）：
```json
{
  "error": "用户名或密码错误"
}
```

---

### 2.3 `POST /api/auth/guest` — 游客登录

**请求参数**：无

**成功响应**（200）：
```json
{
  "message": "游客登录成功",
  "user_id": 2,
  "username": "游客_a1b2c3",
  "role": "user"
}
```

**说明**：自动生成 UUID 用户名，格式为 `游客_` + 6 位十六进制。

---

### 2.4 `POST /api/auth/logout` — 登出

**请求参数**：无

**成功响应**（200）：
```json
{
  "message": "已退出"
}
```

---

### 2.5 `GET /api/auth/me` — 获取当前用户

**请求参数**：无（依赖 session）

**成功响应**（200）：
```json
{
  "user_id": 1,
  "username": "用户名",
  "role": "user"
}
```

**错误响应**（401）：
```json
{
  "error": "未登录"
}
```

---

### 2.6 `GET /api/state` — 世界状态 + 角色快照

**请求参数**：无

**成功响应**（200）：
```json
{
  "emotion": 65,
  "emotion_label": "稍好",
  "body": "身体状态摘要",
  "mind": "心理状态摘要",
  "relationship": "关系阶段",
  "wang_claim": false,
  "wang_trust": 0,
  "verified_evidence": [],
  "last_thought": "刚才那句话……",
  "pending_question": null,
  "user_state": "用户状态摘要",
  "world": {
    "day": 2,
    "time_of_day": "下午",
    "weather": "晴",
    "weather_desc": "阳光从训练场的铁丝网漏进来，在地上划出整齐的格子。"
  },
  "recent_events": [
    "system.weather_change",
    "lengxufan.action"
  ],
  "dorm_activities": {
    "向云舟": "蹲在地上修一盏台灯，镊子尖正对着一颗松动的螺丝",
    "冉昭然": "坐在他旁边，手里拿着一张对折了三次的纸条",
    "黄景云": "趴在床上打电话，用粤语说了一句什么",
    "叶清辞": "坐在书桌前发呆，手表摘下来放在桌面上，秒针一下一下地走",
    "陆华望": "坐在窗台上，一条腿屈着，另一条腿垂下来",
    "秦狐戏": "在上铺嚼口香糖，齿间碾了一下",
    "陆华希": "靠在床头，书翻到一半"
  },
  "last_milestone": null
}
```

**注意**：当前返回的是 `get_engine("lengxufan").get_state_snapshot()`，即冷旭帆角色的状态快照。

---

### 2.7 `GET /api/characters` — 角色列表

**请求参数**：无

**成功响应**（200）：
```json
[
  {
    "id": "lengxufan",
    "name": "冷旭帆"
  },
  {
    "id": "huangjingyun",
    "name": "黄景云"
  },
  {
    "id": "yeqingci",
    "name": "叶清辞"
  }
]
```

---

### 2.8 `GET /api/characters/status` — 所有角色状态摘要

**请求参数**：无

**成功响应**（200）：
```json
{
  "characters": [
    {
      "id": "lengxufan",
      "name": "冷旭帆",
      "emotion_label": "稍好",
      "relationship_stage": "朋友"
    },
    {
      "id": "huangjingyun",
      "name": "黄景云",
      "emotion_label": "平静",
      "relationship_stage": "--"
    },
    {
      "id": "yeqingci",
      "name": "叶清辞",
      "emotion_label": "--",
      "relationship_stage": "--"
    }
  ]
}
```

**说明**：`emotion_label` 取值：`低落`（<30）、`平静`（30-49）、`稍好`（50-69）、`高涨`（>=70）。`relationship_stage` 取值取决于角色配置的 `relationship_stages`，无数据时显示 `--`。

---

### 2.9 `GET /api/characters/<char_id>` — 角色详细信息

**请求参数**：路径参数 `char_id`（如 `lengxufan`、`huangjingyun`、`yeqingci`）

**成功响应**（200）：
```json
{
  "id": "lengxufan",
  "name": "冷旭帆",
  "persona": {
    "name": "冷旭帆",
    "code": "冰刃",
    "age": 17,
    "academy": "潜龙学院",
    "room": "307室",
    "trait": "沉默寡言，防御性强，但内心敏感"
  },
  "autobiographical": [
    "我叫冷旭帆，代号冰刃，是潜龙学院的学生。",
    "我住在307室，宿舍里有七个人。"
  ],
  "milestones": [
    { "trigger": "first_meet", "description": "初次见面", "threshold": 0, "emotion": 50 }
  ],
  "current_state": {
    "emotion": 65,
    "emotion_label": "稍好",
    "relationship_stage": "朋友"
  }
}
```

**注意**：`persona`、`autobiographical`、`milestones` 字段来自 `character.json` 的实际数据，`current_state` 来自引擎实时快照。

**错误响应**（404）：
```json
{
  "error": "角色不存在: unknown_char"
}
```

---

### 2.10 `GET /api/characters/<char_id>/memories` — 角色记忆列表

**请求参数**：路径参数 `char_id`

**成功响应**（200）：
```json
{
  "memories": [
    {
      "id": "ep_1234567890",
      "type": "episodic",
      "summary": "冷旭帆记得今天早上在食堂遇到了黄景云，他正在用粤语打电话。",
      "created_at": 1234567890.0
    }
  ]
}
```

**说明**：记忆数据来自引擎的 `memory.episodic` 列表。无记忆时返回空数组 `{"memories": []}`。

---

### 2.11 `GET /api/characters/<char_id>/debug-trust` — 调试信任值（开发者）

**请求参数**：路径参数 `char_id`

**成功响应**（200）：
```json
{
  "char_id": "lengxufan",
  "trust_level": 30,
  "derived_stage": "陌生人",
  "identity_state": {
    "wang_claim": false,
    "wang_belief": 0,
    "known_name": null,
    "trust_level": 30
  }
}
```

**错误响应**（200）：
```json
{
  "error": "no save found"
}
```

---

### 2.12 `POST /api/chat` — 单角色对话

**请求参数**（JSON body）：
```json
{
  "message": "你好",
  "char_id": "lengxufan",
  "group_context": ""
}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `message` | 是 | 用户消息内容 |
| `char_id` | 否 | 角色 ID，默认 `lengxufan` |
| `group_context` | 否 | 群聊上下文（单聊时留空） |

**成功响应**（200）：
```json
{
  "reply": "（他抬起头看了你一眼，握刀的手放松了一些）\n……嗯。",
  "state": {
    "emotion": 65,
    "emotion_label": "稍好",
    "body": "身体状态",
    "mind": "心理状态",
    "relationship": "朋友",
    "wang_claim": false,
    "wang_trust": 0,
    "verified_evidence": [],
    "last_thought": "",
    "pending_question": null,
    "user_state": "用户状态",
    "world": {
      "day": 2,
      "time_of_day": "下午",
      "weather": "晴",
      "weather_desc": "天气描述"
    },
    "recent_events": [],
    "dorm_activities": {},
    "last_milestone": null
  }
}
```

**错误响应**（400）：
```json
{
  "reply": "……（他沉默着，没有回答）"
}
```

**补充说明**：
- 本接口走旧引擎（`services/engine_service` + 旧状态机），与 `POST /api/v2/chat` 完全独立，不写 v2 事件/认知/记忆。
- 旧链路另有 `POST /api/chat/stream`（`routes/chat_routes.py`），返回 `text/event-stream`，chunk 形如 `data: {"delta": "文本块"}`，结束帧为 `data: {"done": true, "reply": "...", "state": {...}}`。
- 本接口 400 返回的是 `{"reply": ...}` 而非 `{"error": ...}`，与通用错误约定不同，前端需按此处理。

---

### 2.13 `POST /api/group_chat` — 群聊

**请求参数**（JSON body）：
```json
{
  "message": "大家今天都干什么了？"
}
```

**成功响应**（200）：
```json
{
  "replies": [
    {
      "char_id": "lengxufan",
      "name": "冷旭帆",
      "reply": "（他靠在窗边，没有抬头）\n没什么。",
      "type": "normal"
    },
    {
      "char_id": "huangjingyun",
      "name": "黄景云",
      "reply": "我刚刚在研究一种新的方言！",
      "type": "normal"
    },
    {
      "char_id": "yeqingci",
      "name": "叶清辞",
      "reply": "（发呆）",
      "type": "normal"
    },
    {
      "char_id": "huangjingyun",
      "name": "黄景云",
      "reply": "对了对了，阿辞你刚才说的那个……",
      "type": "interrupt"
    }
  ]
}
```

**说明**：
- `type: "normal"` 为正常回复，`type: "interrupt"` 为主动插话
- 插话基于 `interrupt_probability` 和 `GroupChatManager.select_interrupt_candidate()`

**错误响应**（400）：
```json
{
  "error": "消息不能为空"
}
```

---

### 2.14 `GET /api/conversations` — 对话历史

**请求参数**：无（依赖 session）

**成功响应**（200）：
```json
[
  {
    "id": 1,
    "role": "user",
    "content": "你好",
    "annotation": null,
    "state_snapshot": null,
    "created_at": "2026-09-02T12:00:00"
  },
  {
    "id": 2,
    "role": "lxf",
    "content": "（他抬起头看了你一眼）\n……嗯。",
    "annotation": null,
    "state_snapshot": {
      "emotion": 65,
      "emotion_label": "稍好"
    },
    "created_at": "2026-09-02T12:00:01"
  }
]
```

**说明**：`role` 取值：`user`（用户消息）、`lxf`（角色回复）。`state_snapshot` 在角色回复时附带。

**错误响应**（401）：
```json
{
  "error": "未登录"
}
```

---

### 2.15 `PUT /api/conversations/<id>/annotate` — 标注消息

**请求参数**（路径参数 `id` + JSON body）：
```json
{
  "annotation": "这条消息很有趣"
}
```

**成功响应**（200）：
```json
{
  "message": "标注已保存"
}
```

**错误响应**（404）：
```json
{
  "error": "消息不存在"
}
```

---

### 2.16 `GET /api/notifications` — 通知和活动

**请求参数**：无

**成功响应**（200）：
```json
{
  "system": [
    {
      "type": "system.weather_change",
      "data": {},
      "timestamp": ""
    }
  ],
  "activities": [
    {
      "name": "向云舟",
      "activity": "蹲在地上修一盏台灯，镊子尖正对着一颗松动的螺丝"
    },
    {
      "name": "冉昭然",
      "activity": "坐在他旁边，手里拿着一张对折了三次的纸条"
    },
    {
      "name": "黄景云",
      "activity": "趴在床上打电话，用粤语说了一句什么"
    },
    {
      "name": "叶清辞",
      "activity": "坐在书桌前发呆，手表摘下来放在桌面上，秒针一下一下地走"
    },
    {
      "name": "陆华望",
      "activity": "坐在窗台上，一条腿屈着，另一条腿垂下来"
    },
    {
      "name": "秦狐戏",
      "activity": "在上铺嚼口香糖，齿间碾了一下"
    },
    {
      "name": "陆华希",
      "activity": "靠在床头，书翻到一半"
    }
  ]
}
```

**说明**：
- `system`：从 `event_bus` 筛选的事件（类型以 `system.` 开头或包含 `system`）
- `activities`：从 `world_state.dorm_activities` 获取的室友活动 + 角色动作事件
- 无数据时 `system` 和 `activities` 返回空数组

---

### 2.17 `GET /api/achievements` — 成就列表

**请求参数**：无

**成功响应**（200）：
```json
{
  "achievements": []
}
```

**说明**：当前为 STUB，返回空列表。后续可扩展真实成就系统。

---

### 2.18 `GET /api/dev/stats` — 开发者统计

**请求参数**：无

**成功响应**（200）：
```json
{
  "model_router": {
    "current_model": "qwen-plus",
    "verified_model": "qwen-plus",
    "call_count": {
      "qwen-plus": 42,
      "glm-free": 0
    },
    "failover_log": []
  },
  "event_bus": {
    "recent_events": [
      {"type": "system.weather_change", "data": {}, "timestamp": ""}
    ]
  },
  "world": {
    "day": 2,
    "time_of_day": "下午",
    "weather": "晴"
  }
}
```

---

### 2.19 `POST /api/v2/chat` — v2 单角色对话（事件溯源流水线）

> 与旧 `/api/chat` 独立：不复用旧状态机/信任值；每次调用写入 `user` + `ai` 两条不可变事件，并更新认知与记忆。
> AI 回复在写入事件之前会经过 `secret_guard` 秘密硬拦截，命中时响应 `secret_blocked=true`。
> 事实来源：`routes/chat_v2_routes.py`、`orchestrator.py`、`services/secret_guard.py`、`events/models.py`、`cognition/models.py`、`memory/service.py`。
> **实现核对**：响应中的 `events` 是对象 `{user, ai}`，不是数组；本文按实际代码记录。

**方法与路径**：`POST /api/v2/chat`

**鉴权/请求头**：
- 无强制登录，无 Bearer / API-Key / 特殊鉴权头。
- 请求头需要 `Content-Type: application/json`。
- 可携带 Flask session Cookie；请求体省略 `user_id` 时取 `session.user_id`，再缺省为 `demo`。

**流式支持**：不支持 SSE、chunked 或分块返回；成功时一次性返回完整 JSON。

#### 请求体字段

| 字段 | 类型 | 必填 | 默认值 | 含义 |
|------|------|------|--------|------|
| `message` | string | 是 | — | 用户消息；去除首尾空白后不能为空，最长 2000 字符 |
| `char_id` | string | 否 | `lengxufan` | 角色 ID；支持 `lengxufan` 或 `character:lengxufan`。实体不存在返回 404 |
| `user_id` | string | 否 | session 的 `user_id`，否则 `demo` | 用户 ID；支持 `demo` 或 `user:demo`。不存在的用户会自动创建已封印身份的占位实体 |
| `session_id` | string | 否 | `{char_id}:{user_id}` | 会话标识，写入事件 payload 并回显；不决定事件线程 |
| `thread_id` | string | 否 | `main` | 事件主线线程 ID，写入两条事件的 `thread_id` |
| `location` | string | 否 | 当前场景地点 | 非空时覆盖场景状态中的 `location` |
| `use_llm` | boolean/string | 否 | 环境变量 `VB_V2_USE_LLM`（默认开启） | `false` 时使用确定性兜底回复；LLM 调用失败会自动回退，仍返回 200 |

**请求示例**：

```bash
curl -X POST http://127.0.0.1:5000/api/v2/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "我是陆华望，你还记得我吗？",
    "char_id": "lengxufan",
    "user_id": "demo",
    "session_id": "lengxufan:demo",
    "thread_id": "main",
    "use_llm": false
  }'
```

#### 响应字段

| 字段 | 类型 | 含义 |
|------|------|------|
| `version` | string | 固定为 `"v2"` |
| `reply` | string | AI 回复，最长 2000 字符；已通过秘密硬拦截并替换后再返回/落库 |
| `secret_blocked` | boolean | 本轮 AI 回复是否命中秘密值并被拦截；`true` 表示发生了替换，`false` 表示原文未变 |
| `char_id` | string | 回显请求中的角色 ID（原始值） |
| `user_id` | string | 回显请求中的用户 ID（原始值） |
| `session_id` | string | 实际生效的会话 ID（请求值或默认值） |
| `character` | object | 角色实体的公开视图，不含秘密 |
| `user` | object | 用户实体的公开视图，不含秘密 |
| `events` | object | 本次写入的两条事件：`{user: EventRecord, ai: EventRecord}` |
| `cognition` | object | 用户当前的主观认知快照 |
| `recalled_memories` | array | 本次召回的记忆；默认仅活跃记忆 |
| `memory` | object | `{stats, degraded}` 记忆统计与本次降级数量 |
| `scene` | object | 场景状态与叙事时间 |
| `trace` | array | 流水线阶段耗时与摘要 |
| `elapsed_ms` | number | 本次请求总耗时（毫秒，浮点数） |

#### `character` / `user`（实体公开视图）

| 字段 | 类型 | 含义 |
|------|------|------|
| `entity_id` | string | 实体 ID，例如 `character:lengxufan`、`user:demo` |
| `entity_type` | string | `character` / `user` / `item` |
| `name` | string | 公开显示名 |
| `gender` | string | 公开性别 |
| `has_secrets` | boolean | 是否存在隐藏秘密；**仅标记存在性，不返回秘密内容** |
| `public_attributes` | object | 公开属性键值对；可选 `capability_tier`（能力档位，见 2.19「能力档位与常识检索占位」），缺失时按默认档处理 |

#### `events.user` / `events.ai`（事件记录）

| 字段 | 类型 | 含义 |
|------|------|------|
| `event_id` | string | 事件唯一 ID，例如 `evt_...` |
| `thread_id` | string | 事件主线线程 ID |
| `sequence` | integer | 全局追加序号，从 1 开始递增 |
| `event_time` | string | **叙事时间**：来自场景时间推进器，ISO 8601，无时区 |
| `record_time` | string | **真实落库时间**：UTC ISO 8601，带 `+00:00` |
| `initiator` | string | 发起者名称，例如 `来访者` / `冷旭帆` |
| `initiator_kind` | string | 发起者类型：`user` / `ai` / `system` / `world` |
| `action` | string | 行为文本：用户原话或 AI 回复 |
| `action_type` | string | 行为类型：用户事件为 `say`，AI 事件为 `reply` |
| `scene_id` | string | 事件所属场景 ID |
| `causal_parent` | string \| null | 因果父事件 ID；AI 回复指向对应的 user 事件 |
| `payload` | object | 附加数据，字段见下表 |
| `ownership` | string | `append_only`（普通追加）或 `ai_locked`（AI 归属锁） |
| `sealed` | boolean | `true` 表示事件已锁定，任何模块不得改写 |
| `prev_hash` | string | 上一条事件的哈希；首条为 `GENESIS` |
| `record_hash` | string | 本条事件的 SHA-256 哈希链值 |

**`payload` 字段**：

| 事件 | 字段 | 含义 |
|------|------|------|
| `user` | `session_id` | 会话 ID |
| `user` | `user_entity_id` | 规范化用户实体 ID，例如 `user:demo` |
| `user` | `char_entity_id` | 规范化角色实体 ID，例如 `character:lengxufan` |
| `ai` | `session_id` | 会话 ID |
| `ai` | `user_event_id` | 对应的用户事件 ID |
| `ai` | `belief_ids` | 本次参与回复的活跃认知 ID 数组 |
| `ai` | `memory_ids` | 本次参与回复的记忆 ID 数组 |

**归属标识与红线**：

- `events.ai.initiator_kind="ai"` 与 `events.ai.ownership="ai_locked"`、`sealed=true` 同时出现，表示该事件由 AI 发起且不可篡改。
- 修正只能追加新事件，不能修改原事件；`events.user` 也是 `append_only`。
- AI 事件的 `event_time` 与同轮 user 事件相同；`record_time` 可能不同。

#### `cognition`（认知快照）

| 字段 | 类型 | 含义 |
|------|------|------|
| `subject_id` | string | 认知对象，通常是用户实体 ID |
| `active_beliefs` | array | 当前生效的主观认知 |
| `misconceptions` | array | 被更强证据压制的误解认知 |
| `private_note_count` | integer | 秘密容器中的私有认知数量；**只返回数量，不返回内容** |
| `generated_at` | string | 快照生成时间（UTC） |

`active_beliefs[]` / `misconceptions[]` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `belief_id` | string | 认知 ID |
| `subject_id` | string | 认知对象 ID |
| `predicate` | string | 认知维度；当前实现可产生 `identity_claim`、`attitude` |
| `value` | string | 认知值，例如自称的名字或态度标签 |
| `confidence` | number | 主观置信度，范围 `0.0–0.95`，保留 4 位小数；越高越相信，但不是客观事实 |
| `status` | string | `active` 或 `misconception` |
| `is_misconception` | boolean | 是否为误解容器中的条目 |
| `superseded_by` | string \| null | 被哪条更强认知取代 |
| `half_life_hours` | number | 置信度半衰期（小时）；随时间衰减 |
| `created_at` / `updated_at` / `last_decayed_at` | string | 创建、更新、上次衰减时间（UTC） |
| `evidence` | array | 证据锚点数组，结构见下表 |

`confidence` 取值说明：

- 取值范围 `0.0–0.95`（代码强制夹取），保留 4 位小数；上限 `0.95` 表示“高度相信但没有绝对事实”。
- 初始值：`predicate="identity_claim"` 时，自称名字与实体公开名一致记 `0.55`，不一致记 `0.32`；`predicate="attitude"`（亲近/疏远）记 `0.35`。
- 半衰期：`identity_claim` 为 `72` 小时，`attitude` 为 `8` 小时；每轮对话按半衰期指数衰减。
- 同一认知获得新证据会按 `1-(1-old)*(1-new)` 合并提升；同一 `predicate` 下冲突时，置信度低的一条被标为 `misconception`，`superseded_by` 指向胜出条目。
- 衰减与被压制都不会删除记录。

`evidence[]` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `anchor_id` | string | 证据锚 ID，例如 `anchor:evt_...` |
| `event_id` | string | 来源事件 ID |
| `quote` | string | 来源原话（最长 120 字符） |
| `speaker` | string | 来源说话者 |
| `origin` | string | 来源类型，例如 `user_message` |
| `recorded_at` | string | 证据记录时间（UTC） |

#### `recalled_memories`（记忆召回）

| 字段 | 类型 | 含义 |
|------|------|------|
| `memory_id` | string | 记忆 ID |
| `content` | string | 记忆内容 |
| `tier` | string | `active`（临时箱）或 `archive`（历史归纳盒） |
| `kind` | string | 记忆类型，例如 `episodic`、`dialogue` |
| `importance` | number | 重要度 `0.0–1.0` |
| `score` | number | 本次召回相关度分数 |
| `tags` | array | 标签数组 |
| `source_anchor` | object | 来源锚，字段见下表 |

`source_anchor` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `event_id` | string | 来源事件 ID |
| `quote` | string | 来源原话 |
| `speaker` | string | 来源说话者 |
| `origin` | string | 来源类型，例如 `user_message`、`ai_reply` |
| `recorded_at` | string | 锚点记录时间（UTC） |

#### `memory` / `scene` / `trace`

`memory.stats` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `total` | integer | 记忆总数 |
| `active` | integer | 活跃记忆数 |
| `archive` | integer | 归档记忆数 |
| `anchored` | integer | 带来源锚的记忆数 |
| `active_ttl_hours` | number | 活跃记忆 TTL（小时） |
| `importance_threshold` | number | 降级重要度阈值 |

| 字段 | 类型 | 含义 |
|------|------|------|
| `memory.degraded` | integer | 本次从 active 降级到 archive 的数量 |
| `scene.scene_id` | string | 场景 ID |
| `scene.location` | string | 当前地点 |
| `scene.narrative_time` | string | 叙事时间 |
| `scene.tick` | integer | 时间推进次数 |
| `scene.event_count` | integer | 已写入事件总数 |
| `scene.last_event_id` | string \| null | 最近事件 ID |
| `scene.mainline_thread` | string | 主线线程 ID；无活跃主线时为 `main` |
| `scene.mainline_goal` | string | 当前主线目标描述（由用户开新任务时提取） |
| `scene.mainline_status` | string | `idle`（无主线）/ `active`（进行中）/ `completed`（已完成） |
| `scene.mainline_turns` | integer | 当前主线已进行的轮数 |
| `scene.present_entities` | array | 在场者列表，元素为实体公开视图（只含 `entity_id` / `name` / `entity_type` / `gender` / `has_secrets` / `public_attributes`） |
| `scene.info_channels` | array | 当前地点可获取的信息渠道（字符串数组，如 `"医务室有校医和病历"`） |
| `trace[].stage` | string | 流水线阶段：`entities`、`scene`、`user_event`、`cognition`、`memory_recall`、`reply`、`secret_guard`、`ai_event`、`memory_write`；模型异常时额外出现 `reply_error` |
| `trace[].elapsed_ms` | number | 该阶段耗时（毫秒） |

**场景迁移规则（任务 2）**：

- `handle_chat` 已真正调用 `EventService.move_scene`；迁移依据是请求体 `location` 或用户消息中的明确地点关键词（如「去吃饭」「去车里」「去医务室」）。
- 关键词表位于 `events/scene_rules.py`；没有明确意图时保持原地点，**不会每轮乱跳**。
- 每次对话会同步当前所在地的 `present_entities`（本轮角色 + 用户公开视图）与 `info_channels`（地点预设渠道）。
- 两者随 `scene.json` 持久化；旧 `scene.json` 缺少字段时按空数组反序列化，不报错。
- Prompt 由 `services/prompt_builder.py` 统一渲染，会自动加入 `【场景】`、`【在场者】`、`【可获取信息】` 段；orchestrator 不拼接字符串。
- 模型意图识别尚未接入（仅规则）；`events/scene_rules.py` 留 TODO，不产生额外模型调用成本。

**主线控制规则（任务 3）**：

- 命中开新任务关键词（如「我们去」「我要去」「去吃饭」「去办事」「帮我」）时，生成新的 `thread_id`（`thread_<12位十六进制>`），写入 `scene.mainline_thread`，并置 `mainline_status="active"`、`mainline_turns=0`、`mainline_goal=<任务片段>`。
- 该轮 `events.user` / `events.ai` 的 `thread_id` 使用新主线 ID；后续轮次沿用同一主线，保证事件可串成一条线。
- 完成判据（规则）：用户消息出现「到了 / 办完了 / 办好了 / 结束了 / 吃完了 / 完成 / 搞定 / 算了 / 不去了 / 回去吧 / 回宿舍」，或同一主线累计达到 `MAX_MAINLINE_TURNS = 8` 轮，即视为完成。
- 完成轮的事件仍写入原主线；完成后 `mainline_status="completed"`、`mainline_thread="main"`，下一轮恢复普通线程。
- **防永久锁死**：① 达到 8 轮自动完成；② 用户开启新任务时新主线直接顶替旧主线；③ 完成关键词可提前结束。不存在只能进不能出的主线。
- Prompt 注入：主线进行中时，`services/prompt_builder.py` 会追加「【当前主线】目标（线程 / 已进行轮数）」与「【主线完成判据】」，约束模型不要跳到无关线。
- 成本：当前只用规则 + 关键词，**不额外调用模型**，零额外延迟；模型意图识别留作 TODO。

#### 能力档位与常识检索占位（任务 4）

**能力档位**：实体 `public_attributes.capability_tier` 为可选字段，支持中英文别名；缺失或未知值回落到默认档 `ordinary`，**不报错**。

| 取值示例 | 标准档位 | Prompt 追加的约束语 |
|----------|----------|----------------------|
| `天才` / `学霸` / `genius` | `genius` | `[系统约束：你是天才，回答专业问题可以给出准确结论，但仍要克制。]` |
| `普通人` / `普通` / `ordinary` / 缺失 / 未知 | `ordinary` | `[系统约束：你是普通人，专业问题只能给出常识性判断，不确定就说不确定。]` |
| `学渣` / `差生` / `struggling` | `struggling` | `[系统约束：你是学渣，对医学等专业问题只能表达不确定，禁止给出诊断或结论。]` |

- 约束语集中在 `services/prompt_builder.py::CAPABILITY_CONSTRAINTS` 配置表，不散落在 orchestrator。
- 档位随实体公开视图返回：`character.public_attributes.capability_tier`（原始值）。

**常识检索占位（未接外部检索）**：

- 实现：`memory/knowledge_api.py` + 本地数据 `memory/knowledge_samples.json`。
- 接口：`query_knowledge(query: str, category: Optional[str] = None) -> dict | None`。
  - 命中返回 `{"id": ..., "category": ..., "fact": ...}`。
  - 未命中返回 `None`，由模型自由发挥。
- 当前样例覆盖：宿舍作息、食堂供餐时间、感冒/发烧病假时长、正常体温、医务室位置。
- 接入点：`orchestrator.handle_chat` 组装上下文时调用，命中事实放入 `context["knowledge_fact"]`；
  `services/prompt_builder.py` 只在命中时追加 `【可核实事实】...` 段落，未命中不产生段落。
- **明确标注**：这是占位实现，不连接任何外部检索服务，也不保证事实时效性；`knowledge_fact` 仅用于 Prompt，不进入 `/api/v2/chat` 或 `/api/v2/state` 响应字段。

#### Secrets 拦截 / 红线提示

- 正常响应**不包含** `secrets`、`identity_core`、`real_name`、`real_identity` 字段。
- 可观测到的敏感相关字段：
  - `secret_blocked`：布尔标识，表示本轮 AI 回复是否命中秘密值并发生替换；
  - `has_secrets`：表示实体存在秘密，不返回内容；
  - `private_note_count`：表示秘密容器条目数量，不返回内容。
- 拦截时机：在 `handle_chat` 中，模型返回之后、构造并写入 `events.ai` **之前**完成替换，因此事件流、AI 记忆和响应里的文本都是替换后的版本；不会出现“先落明文再展示层遮蔽”。
- 秘密来源：本轮角色实体与用户实体的 `secrets` 全部取值、`identity_core.real_identity`，以及 `identity_core.real_name`（仅当其与实体公开名不同；相同则已属公开信息，不参与拦截）。
- 本轮自报真名：额外从用户消息中提取「真实姓名：X」「真实姓名是 X」「真名叫 X」「本名叫 X」的取值加入**本轮**拦截词表；该取值不写入实体 `secrets`、不写认知、不写记忆，仅当轮生效。
- 示例：输入「你好我叫陆银儿（真实姓名：陆银）」时，`陆银` 进入本轮词表；即使实体 `secrets` 中没有该姓名，AI 回复中的 `陆银` 也会被替换，并返回 `secret_blocked=true`。
- 匹配规则：NFKC（全角转半角）+ 小写 + 去空白；仅对归一化后长度 `>= 2` 的秘密值匹配，避免单字误伤。
- 替换规则：
  - 普通命中：替换为 `【该信息已加密】`，可多处替换；
  - 可见文本中命中片段字符数占比 `>= 0.5`：整段替换为 `（他皱了皱眉，没有说话）`。
- 日志：命中时打印 `[SecretGuard]` 日志，包含 `char_id`、命中的 secret 字段名、命中次数、原文长度、替换后长度与秘密值的 8 位 SHA-256 前缀；**不打印明文**。
- 认知隔离拦截仍在内部生效；一旦触发 `CognitionIsolationViolation` 或事件完整性异常，路由统一返回 500 `{"error": "内部流水线异常"}`，不返回被拦截的数据。
- 已知绕过风险：谐音、拆字、拼音或首字母缩写、跨轮记忆复述、模型改写同义表述均可能绕过字面匹配；本轮自报姓名只在当前消息中生效，下一轮不会自动复用。本层只保证“已收录 secret 原文不落库/不出响应”。

#### 错误码

| HTTP | 场景 | 响应 |
|------|------|------|
| 400 | `message` 为空或缺失（包括非法 JSON 解析为空） | `{"error": "message 不能为空"}` |
| 413 | `message` 去除首尾空白后超过 2000 字符 | `{"error": "message 过长（最多 2000 字）"}` |
| 404 | `char_id` 对应角色实体不存在 | `{"error": "未知角色实体: <char_id>", "code": "unknown_char_id", "char_id": "<char_id>", "available_char_ids": [...], "hint": "请先调用 POST /api/v2/identity 获取可用的 char_id"}` |
| 500 | 内部流水线异常、实体/事件/记忆存储损坏、认知隔离触发等 | `{"error": "内部流水线异常"}` |

> LLM 不可用不是错误：接口会使用确定性兜底回复，仍返回 200。

#### 真实响应示例

```json
{
  "version": "v2",
  "reply": "【冷旭帆没有立刻接话】……你说你是陆华望。我听见了，但这不等于我信。",
  "secret_blocked": false,
  "char_id": "lengxufan",
  "user_id": "demo",
  "session_id": "lengxufan:demo",
  "character": {
    "entity_id": "character:lengxufan",
    "entity_type": "character",
    "name": "冷旭帆",
    "gender": "男",
    "has_secrets": true,
    "public_attributes": {
      "academy": "潜龙学院",
      "code": "冰刃",
      "room": "307室",
      "speech_style": "短句、克制，用动作代替解释"
    }
  },
  "user": {
    "entity_id": "user:demo",
    "entity_type": "user",
    "name": "来访者",
    "gender": "未知",
    "has_secrets": true,
    "public_attributes": {
      "note": "以访客身份出现，真实身份未公开"
    }
  },
  "events": {
    "user": {
      "event_id": "evt_56db710bf1254b2f",
      "thread_id": "main",
      "sequence": 1,
      "event_time": "2026-09-01T08:01:00",
      "record_time": "2026-11-04T19:13:17+00:00",
      "initiator": "来访者",
      "initiator_kind": "user",
      "action": "我是陆华望，你还记得我吗？",
      "action_type": "say",
      "scene_id": "default",
      "causal_parent": null,
      "payload": {
        "session_id": "lengxufan:demo",
        "user_entity_id": "user:demo",
        "char_entity_id": "character:lengxufan"
      },
      "ownership": "append_only",
      "sealed": false,
      "prev_hash": "GENESIS",
      "record_hash": "8c3fe98b1329e9d04ccf20a5a7200060083b58be34dfbc58c568fa83929858db"
    },
    "ai": {
      "event_id": "evt_33098173e5454923",
      "thread_id": "main",
      "sequence": 2,
      "event_time": "2026-09-01T08:01:00",
      "record_time": "2026-11-04T19:13:18+00:00",
      "initiator": "冷旭帆",
      "initiator_kind": "ai",
      "action": "【冷旭帆没有立刻接话】……你说你是陆华望。我听见了，但这不等于我信。",
      "action_type": "reply",
      "scene_id": "default",
      "causal_parent": "evt_56db710bf1254b2f",
      "payload": {
        "session_id": "lengxufan:demo",
        "user_event_id": "evt_56db710bf1254b2f",
        "belief_ids": ["belief_1517250f2cd1"],
        "memory_ids": []
      },
      "ownership": "ai_locked",
      "sealed": true,
      "prev_hash": "8c3fe98b1329e9d04ccf20a5a7200060083b58be34dfbc58c568fa83929858db",
      "record_hash": "83fe8ca6c162bac70239e5267c7f4e610edd4aa15682f3293335bfc60f235380"
    }
  },
  "cognition": {
    "subject_id": "user:demo",
    "active_beliefs": [
      {
        "belief_id": "belief_1517250f2cd1",
        "subject_id": "user:demo",
        "predicate": "identity_claim",
        "value": "陆华望",
        "confidence": 0.32,
        "status": "active",
        "is_misconception": false,
        "superseded_by": null,
        "half_life_hours": 72.0,
        "created_at": "2026-11-04T19:13:18+00:00",
        "updated_at": "2026-11-04T19:13:18+00:00",
        "last_decayed_at": "2026-11-04T19:13:18+00:00",
        "evidence": [
          {
            "anchor_id": "anchor:evt_56db710bf1254b2f",
            "event_id": "evt_56db710bf1254b2f",
            "quote": "我是陆华望，你还记得我吗？",
            "speaker": "来访者",
            "origin": "user_message",
            "recorded_at": "2026-11-04T19:13:18+00:00"
          }
        ]
      }
    ],
    "misconceptions": [],
    "private_note_count": 0,
    "generated_at": "2026-11-04T19:13:21+00:00"
  },
  "recalled_memories": [],
  "memory": {
    "stats": {
      "total": 2,
      "active": 2,
      "archive": 0,
      "anchored": 2,
      "active_ttl_hours": 24.0,
      "importance_threshold": 0.35
    },
    "degraded": 0
  },
  "scene": {
    "scene_id": "default",
    "location": "307室",
    "narrative_time": "2026-09-01T08:01:00",
    "tick": 1,
    "event_count": 2,
    "last_event_id": "evt_33098173e5454923",
    "mainline_thread": "main",
    "mainline_goal": "",
    "mainline_status": "idle",
    "mainline_turns": 0,
    "present_entities": [
      {"entity_id": "character:lengxufan", "entity_type": "character", "name": "冷旭帆", "gender": "男", "has_secrets": true, "public_attributes": {"academy": "潜龙学院", "code": "冰刃", "room": "307室", "speech_style": "短句、克制，用动作代替解释"}},
      {"entity_id": "user:demo", "entity_type": "user", "name": "来访者", "gender": "未知", "has_secrets": true, "public_attributes": {"note": "以访客身份出现，真实身份未公开"}}
    ],
    "info_channels": ["307室室友在场，可以询问室友", "宿舍走廊有公告栏"]
  },
  "trace": [
    {"stage": "entities", "elapsed_ms": 0.2, "character": "冷旭帆", "user": "来访者"},
    {"stage": "scene", "elapsed_ms": 163.8, "scene": {"scene_id": "default", "location": "307室", "narrative_time": "2026-09-01T08:01:00", "tick": 1, "event_count": 0, "last_event_id": null, "mainline_thread": "main", "mainline_goal": "", "mainline_status": "idle", "mainline_turns": 0, "present_entities": [{"entity_id": "character:lengxufan", "name": "冷旭帆"}, {"entity_id": "user:demo", "name": "来访者"}], "info_channels": ["307室室友在场，可以询问室友", "宿舍走廊有公告栏"]}, "moved": false, "mainline_thread": "main", "mainline_status": "idle", "mainline_goal": ""},
    {"stage": "user_event", "elapsed_ms": 1136.23, "event_id": "evt_56db710bf1254b2f", "event_time": "2026-09-01T08:01:00"},
    {"stage": "cognition", "elapsed_ms": 1404.41, "active_beliefs": 1, "misconceptions": 0},
    {"stage": "memory_recall", "elapsed_ms": 1416.54, "recalled": 0},
    {"stage": "reply", "elapsed_ms": 1416.62, "engine": "default_reply_engine"},
    {"stage": "ai_event", "elapsed_ms": 2688.48, "event_id": "evt_33098173e5454923", "sealed": true},
    {"stage": "memory_write", "elapsed_ms": 3740.77, "degraded": 0}
  ],
  "elapsed_ms": 4041.95
}
```

---

### 2.20 `GET /api/v2/state` — v2 只读状态快照

> 事实来源：`routes/state_v2_routes.py`、`orchestrator.py::state_view`、`events/models.py`。
> **只读**：不写事件/记忆/认知，不推进场景钟（`tick`、`narrative_time` 保持不变）。
> 实体一律走 `public_view` 白名单：响应对象中**不存在** `secrets`、`identity_core`、`real_name`、`real_identity` 字段。

**方法与路径**：`GET /api/v2/state`

**鉴权/请求头**：
- 无强制登录，无 Bearer / API-Key / 特殊鉴权头。
- 不需要请求体；参数放在 Query String。

#### 查询参数

| 参数 | 类型 | 必填 | 默认值 | 含义 |
|------|------|------|--------|------|
| `char_id` | string | 否 | `lengxufan` | 角色 ID；支持 `lengxufan` 或 `character:lengxufan`。不存在返回 404 |
| `user_id` | string | 否 | 无 | 用户 ID；支持 `demo` 或 `user:demo`。**只读，不会自动创建实体**；不存在返回 404。省略时不返回用户认知（`cognition_snapshot` 为全局认知） |
| `session_id` | string | 否 | 无 | 仅回显，用于前端对齐会话；不参与查询 |
| `thread_id` | string | 否 | 无 | 最近事件按该线程过滤；省略时跨线程取最近 5 条 |

**请求示例**：

```bash
curl "http://127.0.0.1:5000/api/v2/state?char_id=lengxufan&user_id=demo&session_id=lengxufan:demo&thread_id=main"
```

#### 响应字段

| 字段 | 类型 | 含义 |
|------|------|------|
| `version` | string | 固定 `"v2"` |
| `char_id` | string | 回显请求的 `char_id` |
| `user_id` | string \| null | 回显请求的 `user_id` |
| `session_id` | string \| null | 回显请求的 `session_id` |
| `character` | object | 角色实体公开视图（字段同 2.19 `character`） |
| `user` | object \| null | 用户实体公开视图；未传 `user_id` 时为 `null` |
| `cognition_snapshot` | object | 认知快照，字段见下表 |
| `recent_events` | array | 最近事件，**最多 5 条，最新在前**；每条为完整事件记录 |
| `scene_state` | object | 场景状态，字段见下表 |

`cognition_snapshot` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `subject_id` | string \| null | 认知对象；传 `user_id` 时为该用户实体 ID，否则 `null`（全局） |
| `active_beliefs` | array | 当前生效认知，含 `predicate` / `value` / `confidence` / `status` / `evidence` 证据锚 |
| `misconceptions` | array | 被压制的误解认知，结构同 `active_beliefs` |
| `private_note_count` | integer | 私有认知数量；**只返回数量，不返回内容** |
| `generated_at` | string | 快照生成时间（UTC） |

`active_beliefs[]` / `misconceptions[]` 字段与 2.19 `cognition` 完全一致，此处不重复。

`recent_events[]` 字段与 2.19 `events.user` / `events.ai` 完全一致，至少包含：
`event_id`、`thread_id`、`sequence`、`event_time`（叙事钟）、`record_time`（UTC 落库时间）、
`initiator`、`initiator_kind`（`user` / `ai` / `system` / `world`）、`action`、`action_type`、
`ownership`（`append_only` / `ai_locked`）、`sealed`、`payload`、`prev_hash`、`record_hash`。

`scene_state` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `scene_id` | string | 场景 ID |
| `location` | string | 当前地点 |
| `narrative_time` | string | 叙事时间（无时区 ISO 8601） |
| `tick` | integer | 时间推进次数；只读接口不会改变它 |
| `event_count` | integer | 已写入事件总数 |
| `last_event_id` | string \| null | 最近事件 ID |
| `mainline_thread` | string | 当前主线线程 ID；无活跃主线时为 `main` |
| `mainline_goal` | string | 当前主线目标 |
| `mainline_status` | string | `idle` / `active` / `completed` |
| `mainline_turns` | integer | 当前主线已进行轮数 |
| `present_entities` | array | 在场者列表，元素为实体公开视图（`entity_id` / `name` / `entity_type` / `gender` / `has_secrets` / `public_attributes`） |
| `info_channels` | array | 当前地点可用的信息渠道，元素为字符串，如 `"医院有护士/病历"` |

> **敏感说明**：`character` / `user` 使用公开视图白名单，不含任何秘密字段。
> `cognition_snapshot` 的 `value` 与 `evidence.quote` 来自用户自述与观测锚点，按既有策略保留；
> `recent_events` 中 `initiator_kind="user"` 的 `action` 是用户原话，既有策略同样保留明文（作为证据锚）。
> 这些文本不是从实体 `secrets` / `identity_core` 读取的，但可能与用户自报内容重合。

#### 错误码

| HTTP | 场景 | 响应 |
|------|------|------|
| 404 | `char_id` 对应角色实体不存在 | `{"error": "未知角色实体: <char_id>", "code": "unknown_char_id", "char_id": "<char_id>", "available_char_ids": [...]}` |
| 404 | 传了 `user_id` 但用户实体不存在（只读接口不自动创建） | `{"error": "用户实体不存在: <user_id>"}` |
| 500 | 存储损坏、快照读取异常 | `{"error": "内部快照读取异常"}` |

#### 真实响应示例

```json
{
  "version": "v2",
  "char_id": "lengxufan",
  "user_id": "demo",
  "session_id": "lengxufan:demo",
  "character": {
    "entity_id": "character:lengxufan",
    "entity_type": "character",
    "name": "冷旭帆",
    "gender": "男",
    "has_secrets": true,
    "public_attributes": {
      "academy": "潜龙学院",
      "code": "冰刃",
      "room": "307室",
      "speech_style": "短句、克制，用动作代替解释"
    }
  },
  "user": {
    "entity_id": "user:demo",
    "entity_type": "user",
    "name": "来访者",
    "gender": "未知",
    "has_secrets": true,
    "public_attributes": {"note": "以访客身份出现，真实身份未公开"}
  },
  "cognition_snapshot": {
    "subject_id": "user:demo",
    "active_beliefs": [
      {
        "belief_id": "belief_54acbaa51377",
        "subject_id": "user:demo",
        "predicate": "identity_claim",
        "value": "陆华望",
        "confidence": 0.32,
        "status": "active",
        "is_misconception": false,
        "superseded_by": null,
        "half_life_hours": 72.0,
        "created_at": "2026-11-05T00:56:33+00:00",
        "updated_at": "2026-11-05T00:56:33+00:00",
        "last_decayed_at": "2026-11-05T00:56:33+00:00",
        "evidence": [
          {
            "anchor_id": "anchor:evt_3baf99cf4740426a",
            "event_id": "evt_3baf99cf4740426a",
            "quote": "我是陆华望，你还记得我吗？",
            "speaker": "来访者",
            "origin": "user_message",
            "recorded_at": "2026-11-05T00:56:33+00:00"
          }
        ]
      }
    ],
    "misconceptions": [],
    "private_note_count": 0,
    "generated_at": "2026-11-05T00:56:33+00:00"
  },
  "recent_events": [
    {
      "event_id": "evt_37523bbdffc845f0",
      "thread_id": "main",
      "sequence": 2,
      "event_time": "2026-09-01T08:01:00",
      "record_time": "2026-11-05T00:56:33+00:00",
      "initiator": "冷旭帆",
      "initiator_kind": "ai",
      "action": "【冷旭帆没有立刻接话】……你说你是【该信息已加密】。我听见了，但这不等于我信。",
      "action_type": "reply",
      "scene_id": "default",
      "causal_parent": "evt_3baf99cf4740426a",
      "payload": {
        "session_id": "lengxufan:demo",
        "user_event_id": "evt_3baf99cf4740426a",
        "belief_ids": ["belief_54acbaa51377"],
        "memory_ids": []
      },
      "ownership": "ai_locked",
      "sealed": true,
      "prev_hash": "c53c872bf3d81b7e04ca720fc4cef19385310f7a10a4b739ae0d3e6b64f89694",
      "record_hash": "39787c96b9086c46fd14551e8e3f5cc3a81ab12150e66a847385f0dce0e11b1c"
    },
    {
      "event_id": "evt_3baf99cf4740426a",
      "thread_id": "main",
      "sequence": 1,
      "event_time": "2026-09-01T08:01:00",
      "record_time": "2026-11-05T00:56:32+00:00",
      "initiator": "来访者",
      "initiator_kind": "user",
      "action": "我是陆华望，你还记得我吗？",
      "action_type": "say",
      "scene_id": "default",
      "causal_parent": null,
      "payload": {
        "session_id": "lengxufan:demo",
        "user_entity_id": "user:demo",
        "char_entity_id": "character:lengxufan"
      },
      "ownership": "append_only",
      "sealed": false,
      "prev_hash": "GENESIS",
      "record_hash": "c53c872bf3d81b7e04ca720fc4cef19385310f7a10a4b739ae0d3e6b64f89694"
    }
  ],
  "scene_state": {
    "scene_id": "default",
    "location": "307室",
    "narrative_time": "2026-09-01T08:01:00",
    "tick": 1,
    "event_count": 2,
    "last_event_id": "evt_37523bbdffc845f0",
    "mainline_thread": "main",
    "mainline_goal": "",
    "mainline_status": "idle",
    "mainline_turns": 0,
    "present_entities": [
      {
        "entity_id": "character:lengxufan",
        "entity_type": "character",
        "name": "冷旭帆",
        "gender": "男",
        "has_secrets": true,
        "public_attributes": {
          "academy": "潜龙学院",
          "code": "冰刃",
          "room": "307室",
          "speech_style": "短句、克制，用动作代替解释"
        }
      },
      {
        "entity_id": "user:demo",
        "entity_type": "user",
        "name": "来访者",
        "gender": "未知",
        "has_secrets": true,
        "public_attributes": {"note": "以访客身份出现，真实身份未公开"}
      }
    ],
    "info_channels": [
      "307室室友在场，可以询问室友",
      "宿舍走廊有公告栏"
    ]
  }
}
```

---

### 2.21 `GET /api/export/novel_outline` — 剧情大纲导出

> 事实来源：`routes/export_routes.py`、`orchestrator.py::novel_outline`、`services/outline_exporter.py`。
> **纯只读**：不推进场景钟，不写事件/记忆/认知；测试会断言 `tick` 与事件总数不变。
> 数据只使用 `public_view` 与认知/场景快照，不额外拼接 `secrets` / `identity_core` / `real_name`。

**方法与路径**：`GET /api/export/novel_outline`

**鉴权/请求头**：
- 无强制登录，无 Bearer / API-Key / 特殊鉴权头。
- 不需要请求体；参数放在 Query String。

#### 查询参数

| 参数 | 类型 | 必填 | 默认值 | 含义 |
|------|------|------|--------|------|
| `char_id` | string | 否 | `lengxufan` | 角色 ID；支持 `lengxufan` 或 `character:lengxufan`。不存在返回 404 |
| `user_id` | string | 否 | 无 | 用户 ID；支持 `demo` 或 `user:demo`。**只读，不会自动创建**；不存在返回 404 |
| `thread_id` | string | 否 | `main` | 事件线程过滤；只导出该线程的最近事件 |
| `session_id` | string | 否 | 无 | 仅回显到 JSON 元数据，不参与查询 |
| `limit` | integer | 否 | `20` | 事件条数，范围 **1-100**；超出或非整数返回 400 |
| `format` | string | 否 | `markdown` | `markdown` / `md` 返回 Markdown；`json` 返回 Markdown + 结构化元数据 |

> **tick 区间**：当前事件记录不保存所属 `tick`，无法精确按 `from_tick` / `to_tick` 过滤，因此本版只支持 `limit`；未实现 tick 区间过滤。

#### 响应（默认 Markdown）

- `Content-Type: text/markdown; charset=utf-8`
- `Content-Disposition: inline; filename="novel_outline_<char_id>.md"`
- `Cache-Control: no-store`
- 理由：`inline` 允许浏览器直接预览，前端仍可用 `fetch` 读取内容并自行触发下载；同时保留 `filename`，用户“另存为”时有默认文件名。

Markdown 结构：

| 段落 | 内容 |
|------|------|
| 标题 | `# <角色名>（<char_id>） · 剧情大纲（<起始 event_time> ~ <结束 event_time>）` |
| `## 当前场景` | 地点、叙事时间、Tick、主线目标/状态、在场者、信息渠道 |
| `## 人物近况` | 角色公开属性（含 `capability_tier` 原值与解析档位）、`active_beliefs` 摘要（confidence 保留一位小数） |
| `## 最近事件` | 按 `event_time` 正序，每条带 `[User]` / `[AI]`、叙事时间戳与 `action` |
| `## 推进中的线索` | `mainline_goal`、`mainline_status`、线程与未完成事项 |
| 缺失数据 | 明确写 `暂无记录`，不编造 |

#### 响应（`?format=json`）

返回 JSON 对象：

| 字段 | 类型 | 含义 |
|------|------|------|
| `version` | string | 固定 `"v2"` |
| `char_id` / `user_id` / `session_id` / `thread_id` | string \| null | 回显请求参数 |
| `limit` | integer | 实际请求的事件上限 |
| `tick` | integer | 当前场景 tick（只读） |
| `narrative_time` | string | 当前叙事时间 |
| `event_count` | integer | 本次导出的事件条数 |
| `generated_at` | string | 生成时间（UTC） |
| `char_count` | integer | Markdown 字符数（`len(markdown)`） |
| `markdown` | string | 完整 Markdown 正文 |

#### 请求示例

```bash
# 先产生一条主线事件（示例使用 use_llm=false，避免依赖模型）
curl -X POST "http://127.0.0.1:5000/api/v2/chat" \
  -H "Content-Type: application/json" \
  -d '{"message":"我是陆华望，我们去医务室。","char_id":"lengxufan","user_id":"demo","use_llm":false}'

# 导出 Markdown
curl "http://127.0.0.1:5000/api/export/novel_outline?char_id=lengxufan&user_id=demo&thread_id=thread_135906a7f595&limit=20"

# 导出 JSON 元数据 + Markdown
curl "http://127.0.0.1:5000/api/export/novel_outline?char_id=lengxufan&user_id=demo&thread_id=thread_135906a7f595&limit=20&format=json"
```

#### 真实响应示例（实际后端运行所得，Markdown 前 30 行）

```markdown
# 冷旭帆（lengxufan） · 剧情大纲（2026-09-01T08:01:00 ~ 2026-09-01T08:01:00）

## 当前场景
- 地点：医务室
- 叙事时间：2026-09-01T08:01:00
- Tick：1
- 主线目标：我们去医务室
- 主线状态：active
- 在场者：冷旭帆（character:lengxufan）、来访者（user:demo）
- 信息渠道：医务室有校医和病历，可以询问病情与病假时长

## 人物近况
- 角色：冷旭帆（character:lengxufan）
- 能力档位：未设置（默认 ordinary）（标准档 ordinary）
- 公开属性：
  - academy：潜龙学院
  - code：冰刃
  - room：307室
  - speech_style：短句、克制，用动作代替解释
- 认知摘要（以对话对象为主体）：
  - identity_claim：陆华望（confidence=0.3，status=active，证据=evt_14e13d5b299047f0）

## 最近事件
1. [User] 2026-09-01T08:01:00 — 我是陆华望，我们去医务室。
2. [AI] 2026-09-01T08:01:00 — 【冷旭帆没有立刻接话】……你说你是【该信息已加密】。我听见了，但这不等于我信。

## 推进中的线索
- 当前主线：我们去医务室
- 线程：thread_135906a7f595
- 状态：进行中（已进行 0 轮）
```

> 说明：`active_beliefs.value` 与用户事件 `action` 按既有“用户原话保留明文”策略输出；AI 事件文本已经过 `secret_guard` 脱敏（示例中的 `【该信息已加密】`）。

#### 错误码

| HTTP | 场景 | 响应 |
|------|------|------|
| 400 | `limit` 非整数或不在 1-100 | `{"error": "limit 必须是整数"}` / `{"error": "limit 必须在 1-100 之间"}` |
| 400 | `format` 不是 markdown/md/json | `{"error": "format 只支持 markdown 或 json"}` |
| 404 | `char_id` 对应角色实体不存在 | `{"error": "角色实体不存在: <char_id>"}` |
| 404 | 传了 `user_id` 但用户实体不存在 | `{"error": "用户实体不存在: <user_id>"}` |
| 500 | 生成或读取异常 | `{"error": "内部大纲导出异常"}` |

---

### 2.22 `GET /api/v2/entities` — v2 实体列表

> 事实来源：`routes/state_v2_routes.py::entities_v2`、`orchestrator.py::list_entities`、`entities/service.py::public_views`。
> **纯只读**：不创建实体、不推进场景钟、不写事件/记忆/认知。
> `items` 逐条走现有 `public_view`，不含 `secrets` / `identity_core` / `real_name`。

**方法与路径**：`GET /api/v2/entities`

**鉴权/请求头**：
- 无强制登录，无 Bearer / API-Key / 特殊鉴权头。
- 参数放在 Query String，无请求体。

#### 查询参数

| 参数 | 类型 | 必填 | 默认值 | 含义 |
|------|------|------|--------|------|
| `type` | string | 否 | `all` | `character` / `faction` / `all`；其他值返回 400 |
| `q` | string | 否 | 空 | 大小写不敏感子串匹配：`name` + `public_attributes` 的字符串值 |
| `limit` | integer | 否 | `50` | 每页条数，范围 **1-200** |
| `offset` | integer | 否 | `0` | 偏移量，必须 ≥ 0 |

> **势力实体已入库**：实体类型现为 `ENTITY_TYPES={character,user,item,faction}`。`type=faction` 会在实体列表中如实返回已创建的势力实体；没有势力实体时返回空列表与 `total: 0`。

#### 响应字段

| 字段 | 类型 | 含义 |
|------|------|------|
| `version` | string | 固定 `"v2"` |
| `type` | string | 实际过滤类型（`character` / `faction` / `all`） |
| `total` | integer | 过滤 + 搜索后的总条数（分页前） |
| `limit` | integer | 本次请求的每页条数 |
| `offset` | integer | 本次请求的偏移量 |
| `items` | array | 当前页实体公开视图，最多 `limit` 条 |

`items[]` 字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `entity_id` | string | 实体 ID，如 `character:lengxufan` |
| `entity_type` | string | `character` / `faction` / `user` / `item` |
| `name` | string | 公开名称 |
| `gender` | string | 公开性别 |
| `has_secrets` | boolean | 是否存在秘密字段；**不返回秘密内容** |
| `public_attributes` | object | 公开属性；可能含 `capability_tier` |

**稳定排序**：先按 `entity_type`，再按 `name` 的 UTF-8 字典序（Python 字符串序与 UTF-8 字典序一致），保证同一查询条件下分页可复现。

#### 请求示例

```bash
curl "http://127.0.0.1:5000/api/v2/entities?type=character&limit=50&offset=0"
curl "http://127.0.0.1:5000/api/v2/entities?type=all&q=学院&limit=20&offset=0"
curl "http://127.0.0.1:5000/api/v2/entities?type=faction"
```

#### 真实响应示例（实际后端运行所得）

```json
{
  "items": [
    {
      "entity_id": "character:lengxufan",
      "entity_type": "character",
      "gender": "男",
      "has_secrets": true,
      "name": "冷旭帆",
      "public_attributes": {
        "academy": "潜龙学院",
        "code": "冰刃",
        "room": "307室",
        "speech_style": "短句、克制，用动作代替解释"
      }
    },
    {
      "entity_id": "character:yeqingci",
      "entity_type": "character",
      "gender": "男",
      "has_secrets": true,
      "name": "叶清辞",
      "public_attributes": {
        "academy": "潜龙学院",
        "room": "307室",
        "speech_style": "安静、慢半拍"
      }
    },
    {
      "entity_id": "character:huangjingyun",
      "entity_type": "character",
      "gender": "男",
      "has_secrets": true,
      "name": "黄景云",
      "public_attributes": {
        "academy": "潜龙学院",
        "room": "307室",
        "speech_style": "松弛、爱用方言"
      }
    }
  ],
  "limit": 50,
  "offset": 0,
  "total": 3,
  "type": "character",
  "version": "v2"
}
```

#### 错误码

| HTTP | 场景 | 响应 |
|------|------|------|
| 400 | `type` 不是 character/faction/all | `{"error": "type 只支持 character、faction、all"}` |
| 400 | `limit` 非整数或不在 1-200 | `{"error": "limit 必须是整数"}` / `{"error": "limit 必须在 1-200 之间"}` |
| 400 | `offset` 非整数或 < 0 | `{"error": "offset 必须是整数"}` / `{"error": "offset 必须 >= 0"}` |
| 500 | 实体存储读取异常 | `{"error": "内部实体列表读取异常"}` |

---

### 2.23 `POST /api/rules/evaluate`、`GET /api/world/events` — 规则交叉推演

> 事实来源：`engine/rules_engine.py`、`engine/rules_config.json`、`routes/rules_routes.py`。
> **只读世界状态**：不推进场景钟，不写认知/记忆，不写 `events.jsonl` 哈希链。
> 规则事件单独写入 `rules_events.jsonl`，用于与“真实对话事件”严格隔离。

#### 数据模型：Rule

| 字段 | 类型 | 必填 | 含义 |
|------|------|------|------|
| `rule_id` | string | 是 | 规则唯一 ID |
| `name` | string | 是 | 规则名称 |
| `kind` | string | 是 | `moral_conflict` / `resource_competition` / `belief_clash` |
| `condition_a` | object | 是 | 参与者 A 的受限字段条件 |
| `condition_b` | object | 是 | 参与者 B 的受限字段条件 |
| `same_scope` | object | 是 | `{"field": "resource_point"}`，双方该字段必须相等 |
| `causes` | string[] | 是 | 冲突原因，至少一条 |
| `severity` | string | 是 | `low` / `medium` / `high` |
| `enabled` | boolean | 是 | 是否启用 |

条件只支持受限比较，**禁止 eval**：

```json
{"field": "moral_spectrum", "op": "eq", "value": "守序"}
```

允许的 `op`：`eq`、`ne`、`gt`、`gte`、`lt`、`lte`、`contains`、`in`。条件也可以用 `{"all":[...]}` 或 `{"any":[...]}` 组合。

#### 数据模型：ConflictEvent

| 字段 | 类型 | 含义 |
|------|------|------|
| `event_id` | string | 规则事件 ID，前缀 `rule_evt_` |
| `rule_id` | string | 命中的规则 ID |
| `participants` | object[] | `[{entity_id, name}]`，按 entity_id 排序 |
| `causes` | string[] | 规则配置中的冲突原因 |
| `narrative` | string | 确定性生成的冲突叙述 |
| `tick` | integer | evaluate 时的场景 tick（只读） |
| `created_at` | string | UTC 时间 |
| `evidence` | object[] | `{entity_id, field, value, source}`，只来自 `public_attributes` |
| `kind` / `rule_name` / `severity` | string | 规则元信息 |
| `idempotency_key` | string | `rule_id + 参与者 + scope` 幂等键 |
| `source` | string | 固定 `"rules_engine"` |

#### `POST /api/rules/evaluate`

可选请求体：

```json
{"char_id": "lengxufan"}
```

`char_id` 只限制“生成哪些参与者对”，不改变规则本身。响应：

```json
{
  "version": "v2",
  "tick": 0,
  "char_id": null,
  "rules_evaluated": 3,
  "events": [ConflictEvent],
  "duplicates": [ConflictEvent],
  "skipped": [{"rule_id": "...", "name": "...", "reason": "字段缺失，跳过规则：..."}]
}
```

- **字段缺失就跳过该规则**并写入 `skipped.reason`，绝不默认填充、绝不编造冲突。
- 同一对参与者 + 同一规则 + 同一 scope 使用幂等键；重复 evaluate 返回 `events: []`，已存在事件进入 `duplicates`。
- 只评估 `entity_type=character` 的公开视图。

#### 真实响应示例（2026-11-05 实测，5 个角色、tick=0）

首次 `POST /api/rules/evaluate`（`{}`）：

```json
{
  "version": "v2",
  "tick": 0,
  "char_id": null,
  "rules_evaluated": 3,
  "events": [
    {
      "event_id": "rule_evt_735c4d0fa3eb478d",
      "rule_id": "rule_moral_clash",
      "participants": [
        {"entity_id": "character:huangjingyun", "name": "黄景云"},
        {"entity_id": "character:lengxufan", "name": "冷旭帆"}
      ],
      "causes": ["道德底线互斥", "对同一资源点的处置立场相反"],
      "narrative": "黄景云与冷旭帆在resource_point=307物资上因道德立场相斥，触发「道义光谱对立」。",
      "tick": 0,
      "created_at": "2026-11-05T04:05:12+00:00",
      "evidence": [
        {"entity_id": "character:huangjingyun", "field": "moral_spectrum", "value": "混沌", "source": "public_attributes"},
        {"entity_id": "character:huangjingyun", "field": "resource_point", "value": "307物资", "source": "public_attributes"},
        {"entity_id": "character:lengxufan", "field": "moral_spectrum", "value": "守序", "source": "public_attributes"},
        {"entity_id": "character:lengxufan", "field": "resource_point", "value": "307物资", "source": "public_attributes"}
      ],
      "kind": "moral_conflict",
      "rule_name": "道义光谱对立",
      "severity": "high",
      "idempotency_key": "rule_moral_clash|character:huangjingyun|character:lengxufan|resource_point=307物资",
      "source": "rules_engine"
    }
  ],
  "duplicates": [],
  "skipped": [
    {"rule_id": "rule_belief_clash", "name": "核心信念冲突",
     "reason": "字段缺失，跳过规则：character:韩若水 缺少 academy"}
  ]
}
```

本轮实际生成 **4 条** 事件（`items` 这里只展示第 1 条）；第二次同参数 evaluate 真实返回：

```json
{"events": 0, "duplicates": 4, "skipped": 1}
```

`GET /api/world/events?limit=2&offset=0` 真实返回：

```json
{"version": "v2", "total": 4, "limit": 2, "items": [
  {"event_id": "rule_evt_735c4d0fa3eb478d", "rule_id": "rule_moral_clash"},
  {"event_id": "rule_evt_ebf1276bb56c448d", "rule_id": "rule_moral_clash"}
]}
```

同一临时数据目录下只有 `entities.json` / `relations.jsonl` / `rules_events.jsonl` / `import_ledger.jsonl`，**`events.jsonl` 不存在**：规则推演确实没有写入真实事件链。

#### `GET /api/world/events`

| 参数 | 类型 | 默认 | 含义 |
|------|------|------|------|
| `limit` | integer | 50 | 1-200 |
| `offset` | integer | 0 | ≥ 0 |
| `rule_id` | string | 空 | 按规则 ID 过滤 |

响应 `{version:"v2", rule_id, total, limit, offset, items: ConflictEvent[]}`，按写入顺序稳定分页。

#### 边界（铁律）

| 文件 | 内容 | 原因 |
|------|------|------|
| `events.jsonl` | 真实用户/AI 对话事件，哈希链 | 作为证据锚，任何合成内容都不得进入 |
| `rules_events.jsonl` | 规则推演生成的 ConflictEvent | 合成事件不能污染真实证据链 |

> 规则事件即使 narrative 看起来像剧情，也不具备 `prev_hash` / `record_hash`，不会被大纲导出、认知或记忆当作真实事件读取。

```bash
curl -X POST "http://127.0.0.1:5000/api/rules/evaluate" \
  -H "Content-Type: application/json" \
  -d "{}"
curl "http://127.0.0.1:5000/api/world/events?limit=10&offset=0"
```

---

### 2.24 `POST /api/v2/entities`、`PUT /api/v2/entities/<entity_id>`、`GET /api/v2/entities/<entity_id>/markdown` — 实体写接口与 Markdown 双模绑定

> 事实来源：`services/entity_markdown.py`、`routes/state_v2_routes.py`。
> 一个实体同时存在两份表示：`entities.json`（结构化数据）与 `world/*.md`（可读档案）。
> 实体类型：`character` / `faction`（本接口只开放这两种；`user` / `item` 仍由系统引导维护）。

#### `POST /api/v2/entities`

请求体：

| 字段 | 类型 | 必填 | 含义 |
|------|------|------|------|
| `name` | string | 是 | 实体名称 |
| `entity_type` | string | 是 | `character` / `faction` |
| `public_attributes` | object | 否 | 公开属性；禁止 `secrets` / `identity_core` / `real_name` |

- 成功返回 `{version:"v2", entity: public_view, markdown_path:"characters/character_<slug>.md"}`。
- 实体已存在 → `409`；同一实体档案已存在 → `409`，除非 `?overwrite=true`。
- 同名但属于其它实体的既有文件**不覆盖**，自动加 `_2`、`_3` 后缀。
- 写入顺序：先原子写 Markdown 临时文件并替换，再创建实体；创建失败会清理本次新文件。
- `secrets` 不通过本接口传入，创建时 `secrets={}`。

#### `GET /api/v2/entities/<entity_id>/markdown`

- 返回 `text/markdown; charset=utf-8` 原文。
- 实体不存在或档案不存在 → `404`。
- `entity_id` 只允许 `character|faction|user|item:<安全字符>`；`..`、`/`、`\`、绝对路径一律 `400`。

#### `PUT /api/v2/entities/<entity_id>`

请求体：

```json
{"public_attributes": {"moral_spectrum": "守序", "faction": "青云宗"}}
```

- 只更新传入的公开属性，不覆盖未传入字段。
- Markdown **只重写 YAML frontmatter**；`---` 之后的正文逐字节保留（含用户手写内容、换行与空行）。
- 文件不存在时会按当前实体补建模板，返回 `markdown_created: true`。
- 属性值禁止换行/控制字符；`tags` 必须是数组、`moral_spectrum` 必须是字符串或数字，非法值 `400`。
- 写入使用临时文件 + `os.replace`，失败不会留下半截文件。

#### Markdown 模板（YAML frontmatter，固定可回归）

````markdown
---
entity_id: character_lengxufan
entity_type: character
name: 冷旭帆
race: 人类
moral_spectrum: 20
faction: 潜龙学院
faction_path: 势力/学院/潜龙学院
tags: [妖族, 部落]
capability_tier: 学渣
scenery_description: 阴暗潮湿的地下室
clothing_description: 带血渍的白大褂
item_description: 一把生锈的制式匕首
updated_at: 2026-11-05T10:00:00+08:00
---

# 冷旭帆

（正文，人类可读的自然语言描述；系统永不覆盖）
````

- 上半 YAML 是机器属性，下半正文从第一个 `#` 标题开始，整段原样保留。
- `entity_id` 在文件中使用下划线格式（`character_lengxufan`），数据库内仍为冒号格式（`character:lengxufan`）。
- `race` / `moral_spectrum` / `faction` / `faction_path` / `tags` 顺序固定，其余属性按插入顺序追加，`updated_at` 永远在最后。

#### 世界目录与文件名

- 环境变量 `VB_WORLD_DIR` 指定世界目录；缺省为 v2 数据目录下 `world/`。
- 文件名：`<db_entity_id 的冒号替换为下划线>.md`，如 `character:冷旭帆` → `characters/character_冷旭帆.md`。
- 目录：有 `faction_path` 时写到 `world/<faction_path>/`；否则按类型落到 `characters/`、`factions/`、`scenes/`。
- 所有实体派生路径都做 canonicalize + 前缀校验，拒绝 `..`、分隔符、绝对路径与符号链接越界。

#### 边界

- 势力实体 `faction` 已真正加入 `ENTITY_TYPES`，可创建、可被 `GET /api/v2/entities?type=faction` 查询。
- `public_view` 永远不返回 `secrets` / `identity_core` / `real_name`。
- 本接口不会推进场景钟、不写聊天事件链、不写认知/记忆。
- 文件树、目录操作与外部变更检测见 2.28。

```bash
curl -X POST "http://127.0.0.1:5000/api/v2/entities" \
  -H "Content-Type: application/json" \
  -d '{"name":"青云宗","entity_type":"faction","public_attributes":{"faction":"潜龙学院后山"}}'
curl "http://127.0.0.1:5000/api/v2/entities/faction:青云宗/markdown"
curl -X PUT "http://127.0.0.1:5000/api/v2/entities/faction:青云宗" \
  -H "Content-Type: application/json" \
  -d '{"public_attributes":{"moral_spectrum":"守序"}}'
```

---

### 2.25 `GET /api/v2/relations` — 实体关系读取

> 事实来源：`relations/__init__.py`、`routes/state_v2_routes.py`。
> 关系单独持久化在 `relations.jsonl`，**不进入聊天事件哈希链**。

#### 数据模型：RelationRecord

| 字段 | 类型 | 含义 |
|------|------|------|
| `relation_id` | string | 确定性 ID，前缀 `rel_` |
| `source_entity_id` | string | 源实体 ID |
| `target_entity_id` | string \| null | 导入时无法解析则为 null |
| `target_name` | string | 目标公开名称，**永不丢失** |
| `type` | string | 关系类型，如 `同窗` / `敌对` |
| `reason` | string | 关系原因 |
| `source_type` | string | 源实体类型 |
| `target_type` | string \| null | 目标实体类型 |
| `source_anchor` | object | `{file, heading, quote}` 复核锚点 |
| `confidence` | number | 0-1，模型给值或规则固定 0.5 |
| `created_at` | string | UTC 时间 |

#### 查询参数

| 参数 | 类型 | 默认 | 含义 |
|------|------|------|------|
| `source` | string | 空 | 源实体 ID；也可传名称，读时解析为实体 ID |
| `type` | string | 空 | 关系类型精确匹配 |
| `limit` | integer | 50 | 1-200 |
| `offset` | integer | 0 | ≥ 0 |

响应：

```json
{"version": "v2", "total": 2, "items": [RelationRecord]}
```

- 当 `target_entity_id` 为 null 时，读接口按 `target_name` 在实体公开视图里解析；解析到就填充 `target_entity_id` / `target_type` 并标记 `target_resolved: true`。
- 解析不到时保留 null 与 `target_name`，**不丢边**。
- 按 `(created_at, relation_id)` 稳定分页。

```bash
curl "http://127.0.0.1:5000/api/v2/relations?source=character:lengxufan&type=同窗&limit=50&offset=0"
```

---

### 2.26 `POST /api/import/parse_text` — 极简文本导入

> 事实来源：`services/text_import.py`、`routes/import_routes.py`。
> 写入实体存储、关系存储和导入台账；**不写 `events.jsonl`、不推进场景钟、不写认知/记忆**。

#### 请求

| 字段 | 类型 | 必填 | 含义 |
|------|------|------|------|
| `files` | array | 是 | `[{name, content}]`，1-10 个 |
| `use_llm` | boolean | 否 | 默认 `true`；`false` 强制规则解析 |
| `batch_note` | string | 否 | 批次备注，写入实体元数据 |

限额（超出返回 `413`）：

| 限制 | 值 |
|------|-----|
| 单请求文件数 | ≤ 10 |
| 单文件字符数 | ≤ 20000 |
| 单请求总字符数 | ≤ 200000 |

#### 幂等键

- 文件级：`(name, sha256(content))`。
- 已导入的同一 `(name, hash)` 直接进入 `skipped`，不重复解析、不重复写实体/关系。
- 实体级：`(entity_type, name)` 合并；关系级：`relation_id` 确定性去重。
- 实体合并只填补缺失或空值，**不覆盖已有非空属性**。

#### 降级策略

| 路径 | 条件 | 结果 |
|------|------|------|
| LLM | `use_llm=true` 且返回严格 JSON | `parse_mode:"llm"` |
| LLM 重试 | JSON 解析失败 | 自动再调用一次 |
| 规则 | 两次都失败 / 无 Key / `use_llm=false` | `parse_mode:"rule"`，导入继续，不会整体失败 |

固定系统 Prompt：

> 你是世界设定解析器，从文本提取实体（角色/势力）、种族、属性、关系，返回严格 JSON。

模型输出 schema：

```json
{
  "entities": [
    {"name": "", "type": "character|faction", "race": "", "moral_spectrum": "",
     "faction": "", "attributes": {}, "confidence": 0.0}
  ],
  "relations": [
    {"source": "", "target": "", "type": "", "reason": "", "confidence": 0.0}
  ]
}
```

规则解析支持的 Markdown 结构：

````markdown
# 冷旭帆

## 类型
角色

## 种族
人类

## 道德光谱
守序

## 隶属势力
潜龙学院

## 属性
- room: 999室
- 学号: A-01

## 关系
- 黄景云 | 同窗 | 307室同住
- 青云宗 | 敌对 | 争夺307物资
````

- 标题 `# 名称` 定义实体；`## 类型` 为 `角色` 或 `势力`；`## 种族` / `## 道德光谱` / `## 隶属势力` 为固定字段；`## 属性` 支持 `key: value`；`## 关系` 支持 `目标 | 类型 | 原因`。
- 每个实体与关系都带 `source_anchor:{file, heading, quote}`。
- 规则解析 `confidence=0.5`；LLM 提供的 confidence 截断到 0-1。

#### 响应

```json
{
  "imported": {"entities": 2, "relations": 2},
  "skipped": [{"name": "leng.md", "reason": "同 name+hash 已导入，跳过（幂等）"}],
  "issues": [{"code": "relation_target_unresolved", "file": "leng.md", "message": "..."}],
  "items": {"entities": [EntityView + source_anchor/confidence/import_action], "relations": [RelationRecord]},
  "parse_mode": "rule"
}
```

- `parse_mode`：所有成功解析文件都走 LLM 时为 `"llm"`；只要有一个降级或 `use_llm=false` 则为 `"rule"`。
- `items.entities` 只含公开视图 + 导入锚点/置信度/动作，不含秘密字段。
- `items.relations` 保留未解析目标的 null，不丢边。

#### 边界声明

> **导入不写回 MD，Markdown 仍是真源。** 导入只写 `entities.json` / `relations.jsonl` / `import_ledger.jsonl`；不会创建或覆盖 `world/*.md`。若需要可读档案，由实体写接口或人工维护 Markdown。导入也不会写聊天事件链、不推进场景钟、不写认知/记忆。

```bash
curl -X POST "http://127.0.0.1:5000/api/import/parse_text" \
  -H "Content-Type: application/json" \
  -d '{"use_llm":false,"files":[{"name":"leng.md","content":"# 冷旭帆\n\n## 种族\n人类\n\n## 关系\n- 黄景云 | 同窗 | 307室同住\n"}]}'
```

#### 真实调用记录（2026-11-05，临时数据目录，3 个样例 MD）

样例文件：`rule_1_shen_guhong.md`（角色）、`rule_2_tianji_ge.md`（势力）、`rule_3_han_ruoshui.md`（角色，含一条未解析目标 `玄冥老祖`）。

**规则模式** `use_llm=false`，真实响应摘要：

```json
{
  "imported": {"entities": 3, "relations": 4},
  "skipped": [],
  "issues": [
    {"code": "relation_target_unresolved", "file": "rule_1_shen_guhong.md",
     "message": "关系目标未解析: 韩若水，保留 target_name 且不丢边"},
    {"code": "relation_target_unresolved", "file": "rule_3_han_ruoshui.md",
     "message": "关系目标未解析: 玄冥老祖，保留 target_name 且不丢边"}
  ],
  "parse_mode": "rule",
  "items": {
    "entities": [
      {"entity_id": "character:沈孤鸿", "entity_type": "character", "import_action": "created",
       "public_attributes": {"race": "人族", "moral_spectrum": "守序",
       "faction": "天机阁", "academy": "潜龙学院", "capability_tier": "学霸"},
       "source_anchor": {"file": "rule_1_shen_guhong.md", "heading": "# 沈孤鸿", "quote": "# 沈孤鸿"},
       "confidence": 0.5},
      {"entity_id": "faction:天机阁", "entity_type": "faction", "import_action": "created",
       "public_attributes": {"race": "不详", "moral_spectrum": "中立",
       "faction": "自立", "resource_point": "观星台", "domain": "星象推演"},
       "confidence": 0.5},
      {"entity_id": "character:韩若水", "entity_type": "character", "import_action": "created",
       "public_attributes": {"race": "人族", "moral_spectrum": "混沌",
       "faction": "天机阁", "resource_point": "观星台"},
       "confidence": 0.5}
    ],
    "relations": [
      {"relation_id": "rel_3aa74a62879958c1", "source_entity_id": "character:沈孤鸿",
       "target_entity_id": null, "target_name": "韩若水", "type": "同门",
       "reason": "一同在外门修炼", "confidence": 0.5},
      {"relation_id": "rel_0a9e92f044aca541", "source_entity_id": "faction:天机阁",
       "target_entity_id": "character:沈孤鸿", "target_name": "沈孤鸿", "type": "归属",
       "reason": "沈孤鸿为阁中外门弟子"},
      {"relation_id": "rel_12126c13034312cc", "source_entity_id": "character:韩若水",
       "target_entity_id": "character:沈孤鸿", "target_name": "沈孤鸿", "type": "同门",
       "reason": "两人同在外门"},
      {"relation_id": "rel_3663191c943612b5", "source_entity_id": "character:韩若水",
       "target_entity_id": null, "target_name": "玄冥老祖", "type": "宿敌",
       "reason": "尚未出场的旧敌"}
    ]
  }
}
```

写入时 `韩若水` 尚未入库，故关系目标为 `null`；读取时自动解析：

```json
GET /api/v2/relations?source=character:沈孤鸿
{"version": "v2", "total": 1, "items": [{
  "relation_id": "rel_3aa74a62879958c1",
  "source_entity_id": "character:沈孤鸿",
  "target_entity_id": "character:韩若水",
  "target_name": "韩若水",
  "target_type": "character",
  "target_resolved": true,
  "type": "同门",
  "reason": "一同在外门修炼",
  "confidence": 0.5
}]}
```

同一批文件再次提交（同 `name+hash`）真实响应：

```json
{
  "imported": {"entities": 0, "relations": 0},
  "skipped": [
    {"name": "rule_1_shen_guhong.md", "reason": "同 name+hash 已导入，跳过（幂等）"},
    {"name": "rule_2_tianji_ge.md", "reason": "同 name+hash 已导入，跳过（幂等）"},
    {"name": "rule_3_han_ruoshui.md", "reason": "同 name+hash 已导入，跳过（幂等）"}
  ],
  "parse_mode": "rule"
}
```

**LLM 模式** `use_llm=true`（本机 Key 可用，同一批内容换文件名 `llm_*` 触发重新解析）：

```json
{
  "imported": {"entities": 3, "relations": 0},
  "issues": [
    {"code": "relation_target_unresolved", "file": "llm_3_han_ruoshui.md",
     "message": "关系目标未解析: 玄冥老祖，保留 target_name 且不丢边"}
  ],
  "parse_mode": "llm",
  "items": {"entities": [
    {"entity_id": "character:沈孤鸿", "import_action": "merged", "confidence": 1.0},
    {"entity_id": "faction:天机阁", "import_action": "merged", "confidence": 1.0},
    {"entity_id": "character:韩若水", "import_action": "merged", "confidence": 1.0}
  ]}
}
```

说明：LLM 命中的实体与规则模式已存在的 `(entity_type, name)` 相同，因此只能走合并、不新增实体；关系 `relation_id` 为确定性哈希，已存在的边同样不会重复写入，所以 `relations:0`。属性合并时不会覆盖规则模式写入的非空值。

---

### 2.27 理念矩阵生成器 — `POST /api/world/matrix/compose` / `POST /api/world/generate_from_matrix`

**边界（先读）**

- `compose` **纯计算**：不读实体、不写任何文件；同样的 `dimensions` 永远返回同样的格子。
- `generate_from_matrix` 一次只生成 **一个** 实体，禁止前端批量循环调模型。
- 只写 `entities.json` / `relations.jsonl` / `matrix_stories.json`；**绝不写 v2 聊天事件链 `events.jsonl`**，不推进场景钟，不写认知/记忆。
- 结构字段（`entity_type`、`slice_tags`、`archetype`、`seed`、`origin`）由代码决定；LLM 只负责名字、身份细节、故事与冲突理由。
- 生成物暂不支持 `DELETE` 回滚（实体删除接口未实现）：matrix 实体与冲突边会长期留在实体/关系库中，需要清理只能手工改 `entities.json` / `relations.jsonl`。这是已知风险，前端不要提供“一键清空”按钮。

#### 2.27.1 数据结构一：矩阵维度与格子

| 字段 | 类型 | 说明 |
|------|------|------|
| `dimensions[].key` | string | 维度键，必须唯一（如 `authority`） |
| `dimensions[].label` | string | 维度显示名（如 `执法立场`） |
| `dimensions[].options[].value` | string | 选项值，同一维度内唯一（如 `official`） |
| `dimensions[].options[].label` | string | 选项显示名（如 `官方执法`） |
| `cells[].cell_id` | string | `sha1(排序后的 key/value)` 前 12 位，稳定可复现 |
| `cells[].slices` | array | `[{key,value,label}]`，可直接回传给生成接口 |
| `cells[].title` | string | 由切片 label 拼接，命中角色原型时追加 `→ 原型名` |
| `cells[].placeholder` | string | 前端占位文案 |
| `cells[].tension` | string | 命中张力规则返回 `tension_key`，否则 `"none"` |
| `cell_count` | int | 笛卡尔积格数，**上限 24**，超出 400 |
| `dimensions_echo` | array | 规范化后的维度定义回显 |

#### 2.27.2 数据结构二：生成请求与故事

| 字段 | 类型 | 说明 |
|------|------|------|
| `slices[].key/value/label` | string | 来自 `cells[].slices`；key 不能重复，不能为空 |
| `entity_type` | string | 仅 `character` / `faction`，其它值 400 |
| `seed` | int? | 缺省时随机生成并返回；取值 `0..2147483647`，非法 400 |
| `use_llm` | bool | 默认 `true`；失败自动降级为 `rule` |
| `dry_run` | bool | `true` 时只返回草稿，不写实体/关系/故事 |
| `tension_key` | string? | 缺省按切片自动匹配；显式传入未知值 400 |
| `entity` | object | 标准 `public_view`，**不含 secrets/identity_core**，`has_secrets` 恒为 false |
| `archetype` | object | `{key,label}`，由 seed 在匹配原型池中加权选择 |
| `relations` | array | 冲突边列表；无张力时为空数组 |
| `story` | object\|null | `{title,summary,dialogue_hint,conflict_reason}` |
| `seed` | int | 本次实际使用的种子 |
| `parse_mode` | string | `llm` / `rule` |

实体 `public_attributes` 固定包含：`origin:"matrix"`、`seed`、`slice_tags`、`archetype`、`generated_at`、`model`（`llm` 或 `rule`），以及原型模板属性（如 `stance`、`moral_spectrum`）。

#### 2.27.3 数据结构三：冲突边（关系）

复用 2.25 的 `RelationRecord`，矩阵写入时：

| 字段 | 值 |
|------|----|
| `type` | 固定 `"conflict"` |
| `source_entity_id` | 本次生成的实体 |
| `target_name` | 张力规则配置的目标名（如 `秩序执法者`） |
| `target_entity_id` | 读时按 `target_name` 解析；解析不到为 `null`，**不丢边** |
| `reason` | 故事里的 `conflict_reason`，缺省用规则文案 |
| `source_anchor` | `{"file":"<matrix>","heading":tension_key,"quote":"切片 label 拼接"}` |
| `confidence` | 固定 `0.5`（结构规则生成，非模型置信度） |
| `origin` | 由 `source_anchor.file="<matrix>"` 标识，不污染其他来源的关系 |

幂等键：`sha1(source_entity_id + target_name + "conflict")`。同一实体对同一目标名再次生成时返回已存在边，并带 `duplicate:true`。

#### 2.27.4 接口一：网格合成

```bash
curl -X POST http://127.0.0.1:5098/api/world/matrix/compose \
  -H "Content-Type: application/json" \
  -d '{"dimensions":[
    {"key":"authority","label":"执法立场","options":[
      {"value":"official","label":"官方执法"},{"value":"unofficial","label":"非官方"}]},
    {"key":"legal_awareness","label":"合法性认知","options":[
      {"value":"aware","label":"知法"},{"value":"unaware","label":"不知法"}]}
  ]}'
```

真实响应（2026-11-05，节选 2 个格子）：

```json
{
  "cell_count": 4,
  "dimensions_echo": [
    {"key": "authority", "label": "执法立场", "options": [
      {"value": "official", "label": "官方执法"},
      {"value": "unofficial", "label": "非官方"}]},
    {"key": "legal_awareness", "label": "合法性认知", "options": [
      {"value": "aware", "label": "知法"},
      {"value": "unaware", "label": "不知法"}]}
  ],
  "cells": [
    {"cell_id": "cell_9fc60824894c",
     "slices": [{"key": "authority", "value": "unofficial", "label": "非官方"},
                {"key": "legal_awareness", "value": "aware", "label": "知法"}],
     "title": "非官方 · 知法 → 清醒的法外者",
     "placeholder": "在「非官方 · 知法」的设定下，点击生成一个角色或势力。",
     "tension": "law_enforcement"},
    {"cell_id": "cell_625a508a0ff3",
     "slices": [{"key": "authority", "value": "unofficial", "label": "非官方"},
                {"key": "legal_awareness", "value": "unaware", "label": "不知法"}],
     "title": "非官方 · 不知法 → 无意识的违法者 / 街头生存者",
     "placeholder": "在「非官方 · 不知法」的设定下，点击生成一个角色或势力。",
     "tension": "law_enforcement"}
  ]
}
```

#### 2.27.5 接口二：生成单个实体（规则模式真实响应）

```bash
curl -X POST http://127.0.0.1:5098/api/world/generate_from_matrix \
  -H "Content-Type: application/json" \
  -d '{"slices":[
        {"key":"authority","value":"unofficial","label":"非官方"},
        {"key":"legal_awareness","value":"unaware","label":"不知法"}],
      "entity_type":"character","seed":42,"use_llm":false}'
```

真实响应：

```json
{
  "entity": {
    "entity_id": "character:沈见山",
    "entity_type": "character",
    "name": "沈见山",
    "gender": "未知",
    "has_secrets": false,
    "public_attributes": {
      "origin": "matrix",
      "seed": 42,
      "slice_tags": [
        {"key": "authority", "value": "unofficial", "label": "非官方"},
        {"key": "legal_awareness", "value": "unaware", "label": "不知法"}
      ],
      "archetype": {"key": "street_survivor", "label": "街头生存者"},
      "stance": "先活下去再说",
      "moral_spectrum": "混沌",
      "model": "rule",
      "generated_at": "2026-11-05T04:28:43+00:00"
    }
  },
  "archetype": {"key": "street_survivor", "label": "街头生存者"},
  "relations": [{
    "relation_id": "rel_ae99a6b9045701d2",
    "source_entity_id": "character:沈见山",
    "target_entity_id": null,
    "target_name": "秩序执法者",
    "target_type": null,
    "type": "conflict",
    "reason": "求生逻辑与执法逻辑互不相让。",
    "source_anchor": {"file": "<matrix>", "heading": "law_enforcement",
                      "quote": "非官方 · 不知法"},
    "confidence": 0.5,
    "created_at": "2026-11-05T04:28:43+00:00",
    "duplicate": false
  }],
  "story": {
    "title": "街头生存者",
    "summary": "沈见山把每一天过成临时方案，规则对他而言只是别人家的院墙。",
    "dialogue_hint": "语速快，爱用市井比喻，不愿谈将来。",
    "conflict_reason": "求生逻辑与执法逻辑互不相让。"
  },
  "seed": 42,
  "parse_mode": "rule",
  "dry_run": false
}
```

同参数再次调用：实体仍为 `character:沈见山`（按 `entity_type+name` 合并，不新增），关系返回同一条 `rel_ae99a6b9045701d2`，`duplicate:true`。

LLM 模式真实响应（`use_llm=true`，同切片同 seed，模型给出不同名字与更具体的故事）：

```json
{
  "entity": {"entity_id": "character:阿烬", "name": "阿烬", "has_secrets": false},
  "archetype": {"key": "street_survivor", "label": "街头生存者"},
  "relations": [{
    "relation_id": "rel_9c1f7972ccc92308",
    "source_entity_id": "character:阿烬",
    "target_entity_id": null,
    "target_name": "秩序执法者",
    "type": "conflict",
    "confidence": 0.5,
    "duplicate": false
  }],
  "story": {
    "title": "锈蚀的守夜人",
    "summary": "阿烬在暴雨夜截获一段加密警用频道通讯，发现市政厅正秘密清除「认知污染区」居民……"
  },
  "seed": 42,
  "parse_mode": "llm"
}
```

注意：LLM 模式下 `name` 与故事文本由模型生成，**不具备 seed 级字节级可复现性**；`archetype`、`seed`、`slice_tags`、`entity_type` 仍由代码确定。

#### 2.27.6 随机性与可复现

- 所有随机选择都来自 `random.Random(seed)`，固定调用顺序：先按权重选 `archetype`，再抽名字。
- 同 seed + 同切片 + `use_llm=false`：`entity_id`、`archetype`、`story`、`public_attributes`（除 `generated_at`）完全一致。
- 同 seed + 同切片 + `use_llm=true`：结构字段一致，文本可能不同。
- 前端“重掷”只需换一个 `seed` 再调；返回体始终带实际使用的 seed。
- `dry_run:true` 实测不产生实体、关系、故事文件写入；只返回草稿用于预览。

#### 2.27.7 限额与只读性

- 组合格数上限 **24**，超出 400。
- 单次请求只生成 **1** 个实体。
- `slices` 必须非空、`key` 不重复；`entity_type` 只接受 `character|faction`。
- `seed` 必须是 `0..2147483647` 整数（排除 bool），非法 400。
- 未知 `tension_key` 400；`tension_key:"none"` 表示不建冲突边。
- 实测矩阵数据目录只有 `entities.json` / `relations.jsonl` / `matrix_stories.json`，**没有 `events.jsonl`**：规则/矩阵生成不污染真实对话的证据锚。
- `compose` 前后数据目录文件集合完全不变。

---

### 2.28 世界目录：文件树、目录操作与外部变更检测

> 事实来源：`services/entity_markdown.py`、`routes/world_routes.py`。
> 模板已改为 **YAML frontmatter + Markdown 正文**，详见 2.24。
> 树与文件操作全部是对磁盘的投影/变更，**不写聊天事件链、不推进场景钟、不写认知/记忆**。

#### 目录结构

```text
<VB_WORLD_DIR>/
├── characters/                  # character（以及 user/item）默认目录
│   └── character_冷旭帆.md
├── factions/                    # faction 默认目录
│   └── faction_潜龙学院.md
├── scenes/                      # 场景目录：不参与实体反扫
└── 势力/学院/潜龙学院/           # 自定义层级（由 faction_path 决定）
    └── character_冷旭帆.md
```

- 根目录：环境变量 `VB_WORLD_DIR`，缺省为 `<v2_data_dir>/world`。
- 文件名：`<entity_id 的冒号换成下划线>.md`；同名冲突自动加 `_2`、`_3` 后缀，不覆盖既有文件。
- 代码目录用相对 `world_dir` 的 POSIX 路径（统一 `/`），禁止 `..`、绝对路径、盘符与跨根。

#### 模板原文（固定区块）

````markdown
---
entity_id: character_lengxufan
entity_type: character
name: 冷旭帆
race: 人类
moral_spectrum: 20
faction: 潜龙学院
faction_path: 势力/学院/潜龙学院
tags: [妖族, 部落]
capability_tier: 学渣
scenery_description: 阴暗潮湿的地下室
clothing_description: 带血渍的白大褂
item_description: 一把生锈的制式匕首
updated_at: 2026-11-05T10:00:00+08:00
---

# 冷旭帆

（正文，人类可读的自然语言描述；系统永不覆盖）
````

- 系统写盘只重写 `---` 与第二个 `---` 之间的 YAML，正文逐字节不动。
- 坏 YAML：该文件进 `skipped`，不中断整批，且**不覆盖**地原样保留。
- `tags` 必须数组、`moral_spectrum` 必须字符串或数字；反扫遇到非法类型记入 `conflicts`，不静默改写。
- 属性值禁止换行/控制字符（写入直接 `400`）。

#### `GET /api/world/tree`

- 每次请求实时扫描磁盘（3 秒内存缓存），**不存在独立树结构存储**。
- 只统计 `.md`；其他文件忽略；扫描深度上限 8 层。
- 目录在前、同级按名称排序；`path` 为相对 `world_dir` 的 POSIX 路径，根节点 `path` 为空串。

响应：

| 字段 | 类型 | 含义 |
|------|------|------|
| `root` | object | `{name, path, type:"dir", children:[...]}` |
| `counts.dirs` | number | 目录数（不含根） |
| `counts.files` | number | `.md` 文件数 |
| `scanned_at` | string | 扫描时间（UTC ISO） |

文件节点字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `name` | string | 文件名 |
| `path` | string | 相对路径 |
| `type` | string | 固定 `file` |
| `entity_id` | string\|null | 从 frontmatter 解析出的数据库 ID |
| `entity_type` | string\|null | 实体类型 |
| `display_name` | string\|null | frontmatter `name` 或首个一级标题 |
| `source_missing` | bool | 数据库是否已标记文件缺失 |

```bash
curl "http://127.0.0.1:5096/api/world/tree"
```

真实响应（节选，实测）：

```json
{
  "root": {
    "name": "world",
    "path": "",
    "type": "dir",
    "children": [
      {"name": "characters", "path": "characters", "type": "dir", "children": []},
      {"name": "factions", "path": "factions", "type": "dir", "children": []},
      {"name": "scenes", "path": "scenes", "type": "dir", "children": []},
      {"name": "势力", "path": "势力", "type": "dir", "children": [
        {"name": "学院", "path": "势力/学院", "type": "dir", "children": [
          {
            "name": "character_沈见山.md",
            "path": "势力/学院/character_沈见山.md",
            "type": "file",
            "entity_id": "character:沈见山",
            "entity_type": "character",
            "display_name": "沈见山",
            "source_missing": false
          }
        ]}
      ]}
    ]
  },
  "counts": {"dirs": 5, "files": 1},
  "scanned_at": "2026-11-05T05:27:43+00:00"
}
```

> 实测 raw 响应中中文以 `\uXXXX` 转义显示（Flask 默认 `ensure_ascii`），结构一致。

#### `POST /api/world/mkdir`

请求体 `{"path":"势力/学院"}`。

- 支持多级创建；路径已存在（文件或目录）→ `409`。
- 越界/`..`/绝对路径/空段 → `400`。

```bash
curl -X POST "http://127.0.0.1:5096/api/world/mkdir" \
  -H "Content-Type: application/json" -d '{"path":"势力/学院"}'
```

```json
{"created": true, "path": "势力/学院/外门"}
```

#### `POST /api/world/move`

请求体 `{"source":"characters/character_冷旭帆.md","target_dir":"势力/学院"}`。

- `source` 可以是 md 文件，也可以是整个目录；`target_dir` 为空串表示根目录。
- 目标已存在 → `409`；源不存在 → `404`。
- 移动后：文件的 `faction_path` 同步为目标目录（根默认目录写空串），`entity_id` **不变**。
- 目录移动时，目录内所有实体 md 都会逐个重写 frontmatter 并更新数据库元数据。

```bash
curl -X POST "http://127.0.0.1:5096/api/world/move" \
  -H "Content-Type: application/json" \
  -d '{"source":"characters/character_沈见山.md","target_dir":"势力/学院"}'
```

真实响应（实测）：

```json
{
  "source": "势力/学院/character_沈见山.md",
  "path": "势力/学院/外门/character_沈见山.md",
  "updated_entities": ["character:沈见山"]
}
```

#### `POST /api/world/delete`

请求体 `{"path":"characters/character_沈见山.md"}`；删除目录需 `{"recursive":true}`。

- 只删除磁盘文件；数据库实体**不删除**，仅把元数据标记 `source_missing: true`。
- 目录未带 `recursive` → `400`。
- 删除前先解析 frontmatter 找到 `entity_id`，坏文件不会污染数据库。

```bash
curl -X POST "http://127.0.0.1:5096/api/world/delete" \
  -H "Content-Type: application/json" -d '{"path":"characters/character_沈见山.md"}'
```

删除真实响应（实测）：

```json
{
  "deleted": true,
  "marked_source_missing": ["character:沈见山"],
  "path": "势力/学院/外门/character_沈见山.md"
}
```

删除后 `GET /api/world/entity/character:沈见山` 返回（节选）：

```json
{
  "file": {"path": "势力/学院/外门/character_沈见山.md", "exists": false, "mtime": null, "hash": null},
  "source": "db",
  "source_missing": true
}
```

#### `GET /api/world/entity/<entity_id>`

响应：

| 字段 | 类型 | 含义 |
|------|------|------|
| `entity` | object | `public_view` + `visual:{scenery_description,clothing_description,item_description}` |
| `file.path` | string\|null | 相对路径 |
| `file.exists` | bool | 文件是否存在 |
| `file.mtime` | string\|null | 本地时区 ISO |
| `file.hash` | string\|null | 当前文件内容 sha256 |
| `relations` | array | 该实体作为 source 的关系边 |
| `source` | string | `file`（文件存在）/ `db`（文件缺失） |
| `source_missing` | bool | 数据库标记 |

```bash
curl "http://127.0.0.1:5096/api/world/entity/character:%E6%B2%88%E8%A7%81%E5%B1%B1"
```

真实响应（实测）：

```json
{
  "entity": {
    "entity_id": "character:沈见山",
    "entity_type": "character",
    "name": "沈见山",
    "gender": "未知",
    "has_secrets": false,
    "public_attributes": {
      "race": "人类",
      "moral_spectrum": -15,
      "faction": "秩序执法者",
      "faction_path": "势力/学院/外门",
      "tags": ["执法者", "流亡者"],
      "scenery_description": "雨夜的城门口，火把被风吹得歪斜",
      "clothing_description": "磨损的黑色制服，肩章被拆掉",
      "item_description": "一把编号被磨掉的制式短棍"
    },
    "visual": {
      "scenery_description": "雨夜的城门口，火把被风吹得歪斜",
      "clothing_description": "磨损的黑色制服，肩章被拆掉",
      "item_description": "一把编号被磨掉的制式短棍"
    }
  },
  "file": {
    "path": "势力/学院/外门/character_沈见山.md",
    "exists": true,
    "mtime": "2026-11-05T13:31:19+08:00",
    "hash": "002487a671016b5ea2e1bf3f7cbb0a25e06b8c81eb8b71fdcb3ec44fc65e2229"
  },
  "relations": [],
  "source": "file",
  "source_missing": false
}
```

#### `GET /api/world/changes?since=<timestamp>`

- `since` 支持秒级时间戳或 ISO 时间；非法 → `400`。
- 返回自该时间后 `mtime` 变化的 `.md` 文件列表（跳过 `scenes/`）。
- **"立刻" = 前端轮询周期内**；本接口不做 SSE / watchdog，不承诺实时。

响应：`{since, changed:[{path,mtime,size}], count, scanned_at}`。

真实响应（`since=1762300000`，实测）：

```json
{
  "since": "1762300000",
  "changed": [
    {
      "path": "势力/学院/外门/character_沈见山.md",
      "mtime": "2026-11-05T13:31:19+08:00",
      "size": 499
    }
  ],
  "count": 1,
  "scanned_at": "2026-11-05T05:31:53+00:00"
}
```

#### 反扫状态机（`POST /api/world/rescan`）

```text
遍历世界目录下的 .md（跳过 scenes/）
  └─ 计算 mtime + size
       ├─ 两者与库中一致 ────────────────→ unchanged
       └─ 变化 → 计算内容 hash
             ├─ hash 与库中一致 ─────────→ updated（只回填 mtime/size）
             └─ hash 变化 → 规则解析 YAML
                   ├─ 解析失败 ──────────→ skipped（不覆盖文件，不中断整批）
                   └─ 解析成功
                         ├─ 找不到实体 → 新建 → added
                         └─ 找到实体 → 以文件为准写库
                               └─ 旧值非空且不同 → conflicts[]（含 field/old/new/file）
文件不存在 → 匹配库里 world_file → 标记 source_missing: true（不删实体）
```

- `full:true` 跳过增量短路，强制全量重解析。
- 冲突以文件内容为准，库中旧值写入 `conflicts`，不静默覆盖。

#### 安全边界

- 所有文件操作先 `canonicalize`（`realpath`）再校验前缀，符号链接/junction 越界一律 `400`。
- `mkdir` / `move` / `delete` 的路径只接受相对 `world_dir` 的 POSIX 路径；`..`、绝对路径、盘符直接拒绝。
- 这些接口都不写 `events.jsonl` 哈希链、不推进场景钟、不写认知/记忆。

---

### 2.29 世界工作台补齐：解构 / 打开目录 / 正文写回 / 重命名

#### `POST /api/world/decompose` — 宏观词汇解构

请求：
```json
{"keyword": "犯罪", "entity_type": "all", "use_llm": false, "depth": 2, "limit": 6}
```

| 字段 | 必填 | 规则 |
|---|---|---|
| `keyword` | 是 | 1–40 字，禁止换行/控制字符 |
| `entity_type` | 否 | `character` / `faction` / `all`，默认 `all`，只过滤建议实体 |
| `use_llm` | 否 | 默认 `true`；超时/异常/非法 JSON 自动回落规则池 |
| `depth` | 否 | 1–3，默认 2；组织咬合逻辑返回 `depth + 1` 条 |
| `limit` | 否 | 1–12，默认 6；限制 `suggested_entities` 条数 |

响应（`200`）：
```json
{
  "keyword": "犯罪",
  "entity_type": "all",
  "depth": 2,
  "limit": 6,
  "dry_run": true,
  "persisted": false,
  "model": "rule",
  "degraded": false,
  "degraded_reason": null,
  "definition": "犯罪是违反特定共同体禁止性规范……",
  "categories": [{"name": "侵害人身", "examples": ["暴力伤害", "胁迫"]}],
  "severity_levels": [{"level": "轻微", "description": "以告诫、罚款收尾……"}],
  "organization_logic": [{"name": "黑市与保护伞", "summary": "地下交易需要执法缝隙……"}],
  "suggested_entities": [{
    "name": "执法官", "type": "character",
    "parent_hint": "characters/犯罪治理", "summary": "以条文为盾……"
  }],
  "generated_at": "2026-11-05T10:29:08+00:00"
}
```

- 纯推导：不写实体、不写 Markdown、不写事件链、不推进场景钟；`dry_run` 恒为 `true`。
- LLM 不可用/超时（20s）/非法 JSON 时返回规则池结果，`model:"rule"` 且 `degraded_reason` 非空，HTTP 仍为 `200`。
- 真实实测：规则模式 `200`；`use_llm:true` 无可用模型时约 22s 返回 `200`，`degraded_reason:"LLM 超时（20s），已降级为本地规则池"`。

```bash
curl -X POST http://127.0.0.1:5000/api/world/decompose \
  -H "Content-Type: application/json" \
  -d '{"keyword":"犯罪","use_llm":false}'
```

#### `POST /api/world/open_folder` — 打开世界目录

请求 `{"path":"characters"}`；`path` 省略时打开 `world_dir` 根目录。

响应 `200`：
```json
{"opened": true, "path": "characters", "platform": "windows"}
```

- 只接受 `world_dir` 内的相对路径；`..`、绝对路径、盘符、符号链接越界一律 `400`。
- 只允许目录；文件路径 `400`，目录不存在 `404`。
- Windows 使用 `os.startfile`，macOS 使用 `open`，其它平台使用 `xdg-open`；失败返回 `500` + 明确 error。
- 不返回绝对路径；不写事件链、不推进场景钟。

```bash
curl -X POST http://127.0.0.1:5000/api/world/open_folder \
  -H "Content-Type: application/json" -d '{"path":"characters"}'
```

#### `PUT /api/world/entity/<entity_id>/body` — Markdown 正文写回

请求：
```json
{
  "content": "# 沈见山\n\n第一段正文。\n",
  "expected_hash": "<GET /api/world/entity/<id> 返回的 file.hash>",
  "mode": "replace",
  "base_mtime": "2026-11-05T18:26:41+08:00"
}
```

| 字段 | 必填 | 规则 |
|---|---|---|
| `content` | 是 | 非空字符串；`replace` 替换整段正文，`append` 追加 |
| `expected_hash` | 二选一 | 当前文件 SHA256（优先） |
| `base_mtime` | 二选一 | ISO 时间或秒级时间戳；与磁盘 mtime 相差 >1s 判 stale |
| `mode` | 否 | `replace`（默认）/ `append` |

响应 `200`：
```json
{
  "entity_id": "character:沈见山",
  "path": "characters/character_沈见山.md",
  "hash": "4c8e00561a7e26c2192d34e074a4fe3d032aa5062d60c6f200c4e24b927942a0",
  "mtime": "2026-11-05T18:27:55+08:00",
  "size": 347,
  "mode": "replace"
}
```

stale `409`：
```json
{
  "error": "文件已被外部修改，请先刷新",
  "code": "stale_write",
  "current_hash": "b34c8307548fa28eb800afa912aac066936c69eb0720714526d66f3fce1883dc",
  "current_mtime": "2026-11-05T18:28:10+08:00",
  "current_size": 388
}
```

- 写前先读原始字节做 stale 比对；不一致直接 `409`，不触碰磁盘。
- 只替换 frontmatter 之后的正文；frontmatter 前缀按原始字节保留。
- BOM（UTF-8 BOM）与 CRLF/LF 风格往返保真；写入使用 temp + `os.replace` 原子替换。
- 敏感字段策略：**拒绝**。正文行首出现 `entity_id:`、`secrets:`、`identity_core:`、`real_name:` 等敏感键时返回 `400`，不做静默剥离。
- 成功后同步数据库 `world_file/world_hash/world_mtime/world_size`；不写事件链、不推进场景钟。

```bash
curl -X PUT "http://127.0.0.1:5000/api/world/entity/character%3A%E6%B2%89%E8%A7%87%E8%A7%87/body" \
  -H "Content-Type: application/json" \
  -d '{"content":"# 沈见山\n\n新正文。\n","expected_hash":"<file.hash>","mode":"replace"}'
```

#### `POST /api/world/rename` — 同目录重命名

请求：
```json
{"path": "characters/character_沈见山.md", "new_name": "沈见山"}
```

响应 `200`：
```json
{
  "source": "characters/character_沈见山.md",
  "path": "characters/沈见山.md",
  "updated_entities": ["character:沈见山"]
}
```

- `new_name` 可省略 `.md`，服务端自动补；只能是纯文件名，不能含 `/ \ : * ? " < > |` 或 `..`。
- 只允许 `.md`；源不存在 `404`；目标已存在 `409`；路径越界/盘符/符号链接越界 `400`。
- `entity_id` 不随路径变化；frontmatter 中的 `entity_id` 原样保留，数据库元数据 `world_file/world_hash/world_mtime/world_size` 同步更新。
- 不写事件链、不推进场景钟。

```bash
curl -X POST http://127.0.0.1:5000/api/world/rename \
  -H "Content-Type: application/json" \
  -d '{"path":"characters/character_沈见山.md","new_name":"沈见山"}'
```

---

### 2.30 `POST /api/v2/identity` — 幂等建立玩家身份

> 事实来源：`routes/state_v2_routes.py::init_identity_v2`、`orchestrator.py::init_identity`、`entities/service.py::apply_user_identity`。
> **只写实体**：不写事件、不推进场景钟、不写认知/记忆；IdentityCore 与 secrets 保持冻结。
> 同一 `user_id` 重复调用只会更新公开名与人设字段，不会重复建库。

**方法与路径**：`POST /api/v2/identity`

#### 请求字段

| 字段 | 类型 | 必填 | 含义 |
|------|------|------|------|
| `user_id` | string | 是 | 本地生成并持久化的 UID；支持 `demo` 或 `user:demo` |
| `char_id` | string | 否 | 目标角色，默认 `lengxufan`；也可传 `character:lengxufan`。不存在时返回结构化 404 |
| `name` | string | 是 | 玩家公开名，1-40 字 |
| `identity` | string | 否 | 公开身份标签，最多 80 字，写入 `public_attributes.declared_identity` |
| `persona` | string | 否 | 公开人设，最多 80 字，写入 `public_attributes.public_persona` |
| `tags` | object | 否 | 隐藏标签 `chaos` / `law` / `deception`，取值收敛到 0-10 整数 |

**请求示例**：

```bash
curl -X POST http://127.0.0.1:5000/api/v2/identity \
  -H "Content-Type: application/json" \
  -d '{"user_id":"uid_123","char_id":"lengxufan","name":"林知夏","identity":"夜间值守员","persona":"冷静、克制","tags":{"chaos":2,"law":7,"deception":1}}'
```

#### 响应字段

| 字段 | 类型 | 含义 |
|------|------|------|
| `version` | string | 固定 `"v2"` |
| `char_id` | string | 规范化后的角色 ID，后续 chat / state 直接使用该值 |
| `user_id` | string | 规范化后的用户 ID |
| `user_entity_id` | string | 用户实体 ID（`user:<user_id>`） |
| `created` | boolean | 本次是否新建用户实体；重复调用为 `false` |
| `character` | object | 角色公开视图 |
| `user` | object | 用户公开视图 |

#### 错误码

| HTTP | 场景 | 响应 |
|------|------|------|
| 400 | `name` 为空 / 超过 40 字 / `user_id` 为空 | `{"error": "..."}` |
| 404 | `char_id` 不存在 | `{"error": "未知角色实体: <char_id>", "code": "unknown_char_id", "available_char_ids": [...], "hint": "..."}` |
| 500 | 实体存储损坏 | `{"error": "内部身份初始化异常"}` |

#### 真实响应示例（2026-11-06 隔离数据目录实测）

```json
{
  "version": "v2",
  "char_id": "lengxufan",
  "user_id": "e2e_20261106",
  "user_entity_id": "user:e2e_20261106",
  "created": true,
  "character": {
    "entity_id": "character:lengxufan",
    "entity_type": "character",
    "name": "冷旭帆",
    "gender": "男",
    "has_secrets": true,
    "public_attributes": {
      "academy": "潜龙学院",
      "code": "冰刃",
      "room": "307室",
      "speech_style": "短句、克制，用动作代替解释"
    }
  },
  "user": {
    "entity_id": "user:e2e_20261106",
    "entity_type": "user",
    "name": "林知夏",
    "gender": "未知",
    "has_secrets": false,
    "public_attributes": {
      "declared_identity": "夜间值守员",
      "public_persona": "冷静、克制，说话很短",
      "identity_tags": {"chaos": 2, "law": 7, "deception": 1},
      "note": "尚未建立权威身份档案"
    }
  }
}
```

---

## 三、数据流向图

```
前端 (frontend/)
  │
  ├── GET  /api/state                  → 世界状态 + 角色快照
  ├── GET  /api/characters             → 角色列表
  ├── GET  /api/characters/status      → 角色状态摘要
  ├── GET  /api/characters/<char_id>   → 角色详情
  ├── GET  /api/characters/<char_id>/memories → 角色记忆
  ├── POST /api/chat                   → 单角色对话
  ├── POST /api/group_chat             → 群聊
  ├── POST /api/auth/register          → 注册
  ├── POST /api/auth/login             → 登录
  ├── POST /api/auth/guest             → 游客登录
  ├── POST /api/auth/logout            → 登出
  ├── GET  /api/auth/me                → 当前用户
  ├── GET  /api/conversations          → 对话历史
  ├── PUT  /api/conversations/<id>/annotate → 标注
  ├── GET  /api/notifications          → 通知和活动
  ├── GET  /api/achievements           → 成就（STUB）
  ├── GET  /api/dev/stats              → 开发者调试
  └── POST /api/v2/chat                → v2 事件溯源流水线（实体→场景→事件→认知→记忆→回复）
```

v2 链路内部流向（与旧接口无共享状态）：

```
POST /api/v2/chat
  → orchestrator.handle_chat
      → entities.public_view（仅公开视图，不读 secrets/identity_core）
      → events.advance_time(1 分钟) + append_user_message
      → cognition.observe（只吃公开观测 + 事件锚点）
      → memory.recall
      → reply_engine（可选 LLM，失败回退确定性兜底）
      → secret_guard（命中 secret 明文则替换，再落库）
      → events.append_ai_reply（自动 sealed + ai_locked）
      → memory.remember ×2 + memory.degrade
```

---

## 四、通用约定

### 4.1 认证方式
- 使用 Flask session 进行用户认证
- 登录/注册/游客成功后，`session` 中设置 `user_id` 和 `username`
- 需要登录的接口（`/api/conversations`、`/api/conversations/<id>/annotate`、`/api/auth/me`）返回 401
- `POST /api/v2/chat` **不强制登录**：不校验 session；有 session 时取 `session.user_id`，无 session 时取请求体 `user_id`，再缺省为 `demo`。v2 不使用 Bearer / API-Key 鉴权。

### 4.2 响应格式
- 成功：JSON 对象，具体结构见各接口
- 错误：`{"error": "错误消息"}` + 对应 HTTP 状态码
- 例外：旧 `POST /api/chat` 在消息为空时返回 400 `{"reply": "……（他沉默着，没有回答）"}`；v2 接口错误仍统一为 `{"error": ...}`
- `POST /api/v2/chat` 成功时返回完整对象（含 `events`、`cognition`、`memory`、`scene`、`trace`），不做流式输出；需要 SSE 请使用旧 `POST /api/chat/stream`

### 4.3 字符编码
- 所有响应使用 UTF-8 编码
- `JSON_AS_ASCII = False`，中文字符直接输出

### 4.4 CORS
- 已启用 `flask-cors`，支持跨域请求
- `supports_credentials=True`，允许携带 Cookie

---

## 五、修改 API 时必读

1. **新增路由**：在 `routes/` 下创建新文件，定义蓝图，在 `routes/__init__.py` 的 `register_routes()` 中注册
2. **修改参数**：更新本文档对应接口的请求参数说明
3. **修改响应**：更新本文档对应接口的响应示例
4. **前端同步**：修改 `frontend/js/api.js` 中的对应 API 调用函数
5. **前端文档**：参考 `frontend/FRONTEND_MAP.md` 了解前端页面与 API 的对应关系
6. **v2 接口**：`POST /api/v2/chat` 的字段以代码为唯一事实来源，改动任一处必须同步三处：
   - 路由与参数：`routes/chat_v2_routes.py`（`message` / `char_id` / `user_id` / `session_id` / `thread_id` / `location` / `use_llm`）
   - 响应结构：`orchestrator.py` 的 `handle_chat` 返回字典（`version` / `reply` / `secret_blocked` / `events` / `cognition` / `memory` / `scene` / `trace`）
   - 子结构序列化：`events/models.py` 的 `EventRecord.to_dict()`、`cognition/models.py` 的 `Belief.to_dict()`、`memory/service.py` 的召回输出
   - 注意：`events` 是对象 `{user, ai}`（非数组）；`secret_blocked` 由 `orchestrator.py` 的 `secret_guard` 阶段产出；v2 不支持流式





## /api/v2/world/*（Phase 12A/B）

| 方法 | 路径                       | 说明                                                         |
| ---- | -------------------------- | ------------------------------------------------------------ |
| POST | /api/v2/world/start        | 开始世界（world_started=true，已过 wake_time 者 awake）      |
| POST | /api/v2/world/stop         | 结束（world_sleeping=true，全员睡）                          |
| POST | /api/v2/world/tick         | 推进时间；body: {minutes?: int, source?: "idle"\|"action"}；返回含 autonomy 字段（12B） |
| GET  | /api/v2/world/state        | 当前 narrative_time / world_started / world_sleeping / 8 人 awake/sleeping |
| POST | /api/v2/world/autonomy/run | 手动触发自主决策（12B 调试用）                               |

## /api/v2/char_chat（Phase 10C-2 / 12C）

| 方法 | 路径              | 说明                                                         |
| ---- | ----------------- | ------------------------------------------------------------ |
| POST | /api/v2/char_chat | char-char 对话。body: {speaker_char_id, target_char_id, message, location?, channel?="public"\|"private"}。private 时不走 co_presence 公开传播 |