# 前端导航与架构指南

> **适用对象**：接手本项目的前端开发者、后端开发者、AI 编程助手
> **最后更新**：2026-11-02
> **当前前端**：React 19 + Vite + Zustand + Tailwind（`frontend/`）
> **当前后端**：Flask（`backend/`，`http://127.0.0.1:5000`）

---

## 0. 30 秒速查：我要改什么？

| 我想做的事 | 去哪个文件 |
|---|---|
| 改聊天气泡颜色 / 圆角 / 内边距 | `src/features/Chat/components/chat/ChatBubble.jsx` |
| 改头像颜色 / 大小 / hover 效果 | `src/features/Chat/components/chat/Avatar.jsx` |
| 改聊天页顶栏 / 气泡事件分发 | `src/features/Chat/views/ChatView.jsx` |
| 改消息流 / 时间分隔 / 自动滚动 | `src/features/Chat/components/chat/MessageList.jsx` |
| 改底部输入框 | `src/features/Chat/components/chat/ChatInput.jsx` |
| 改发送逻辑 / SSE / Mock 降级 | `src/features/Chat/utils/useChatSender.js` |
| 改溯源页的“认知变动卡片” | `src/features/Chat/components/trace/DeltaCard.jsx` |
| 改溯源页的候选推测进度条 | `src/features/Chat/components/trace/CandidateList.jsx` |
| 改 24 容器折叠卡片 | `src/features/Chat/components/trace/TraceContainerCard.jsx` |
| 改溯源页对话回放 | `src/features/Chat/components/trace/TraceDialogue.jsx` |
| 改溯源页左侧 AI 面板 | `src/features/Chat/components/trace/AiDeltaPanel.jsx` |
| 改溯源页右侧意图面板 | `src/features/Chat/components/trace/UserIntentPanel.jsx` |
| 改意图草稿 / 保存请求 | `src/features/Chat/utils/useIntentEditor.js` |
| 改底部 24 容器折叠区 | `src/features/Chat/components/trace/TraceAllContainers.jsx` |
| 改溯源页总布局 | `src/features/Chat/views/TraceView.jsx` |
| 改历史轮次聚合 / 筛选 | `src/features/Chat/views/HistoryView.jsx` |
| 改历史轮次卡片样式 | `src/features/Chat/components/history/HistoryTurnCard.jsx` |
| 改全屏意图批注页 | `src/features/Chat/views/AnnotationView.jsx` |
| 改批注输入框样式 | `src/features/Chat/components/common/IntentField.jsx` |
| 改人物档案抽屉总装 | `src/features/Chat/components/profile/ProfileDrawer.jsx` |
| 改档案字段解析 / 兼容 | `src/features/Chat/utils/profileParser.js`（`profileTrace` / `profileFormat` / `profileSections` 分层） |
| 改档案头像 / 基础信息 / 关系 / 秘密区块 | `src/features/Chat/components/profile/ProfileHero.jsx` 等四个区块文件 |
| 加一个后端接口 | `src/api/chatApi.js` 新增函数 |
| 改 `/api` 代理目标 | `vite.config.js` 的 `server.proxy` |
| 改全局状态 / 视图切换 / 初始化容错 | `src/features/Chat/stores/useChatStore.js` |
| 改本地缓存与后端数据合并 | `src/features/Chat/utils/chatMerge.js` |
| 扩展 JSON 数据结构 / 新增容器 | `data/mock/chatData.js` |
| 把后端字段映射到 24 容器 | `src/api/chatApi.js` 的 `stateNodePatch` |
| 改 `/api/state` → 前端数据的映射 | `src/api/chatApi.js` 的 `mapStateToChatData` |

---

## 1. 快速启动

### 1.1 启动后端（Flask）

在项目根目录执行：

```powershell
# 首次运行安装依赖
pip install -r backend/requirements.txt

# 启动 Web 模式（默认 5000 端口）
python backend/run.py
```

后端地址：`http://127.0.0.1:5000`

健康检查：

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/state
```

> 聊天需要至少一个可用的大模型 API Key（`ALIBABA_API_KEY` / `GLM_API_KEY` /
> `DEEPSEEK_API_KEY` 等）。Key 可写在根目录 `.env` 或 `backend/.env`。
> 没有 Key 时 `/api/state` 仍可用，但 `/api/chat/stream` 会失败并触发前端 Mock 兜底。

### 1.2 启动前端（Vite）

```powershell
cd frontend
npm install
npm run dev
```

前端地址：`http://127.0.0.1:5173`

`vite.config.js` 已配置代理：所有 `/api` 请求转发到 `http://127.0.0.1:5000`。
因此前端代码里只写相对路径 `/api/...`，**不要写死** `http://127.0.0.1:5000`。

### 1.3 后端没启动时会怎样？

前端不会白屏：

1. `fetchInitialData()` 请求 `/api/state` 失败；
2. 控制台打印醒目的 `[API ERROR]`；
3. 状态机静默回退到 `data/mock/chatData.js` 的 Mock 数据；
4. 聊天页右上角显示“离线 · 演示模式”；
5. 发送消息时 `POST /api/chat/stream` 失败，自动改用 `AUTO_REPLIES` 本地回复。

### 1.4 构建与检查

```powershell
cd frontend
npm run build
npm run lint
```

> 当前仓库存在 4 个历史 ESLint 报错：`Intro` 3 个（`set-state-in-effect` /
> `no-unused-vars`），`Hub/components/HubNode.jsx` 1 个（`no-unused-vars`）。
> 均与 Chat 功能无关，`npm run build` 仍可通过；Chat / api / store / utils 子目录是干净的。

### 1.5 后端改动后的重启提示

- 修改 Flask 路由、模型、配置后必须重启 `python backend/run.py`。
- 新增的 `turn_annotations` 表会在应用启动时由 `db.create_all()` 自动创建。
- 角色人设/存档相关改动需要重启，必要时清理 `data/runtime/save/` 旧存档。

---

## 2. 数据契约（最重要）

> 前端唯一的“数据形状”定义在 `data/mock/chatData.js`。
> 后端开发者请按本章输出；前端开发者不要绕开 `chatApi.js` 直接改视图里的数据结构。

### 2.1 顶层结构

`chatData` 只有两个核心顶层字段：

```json
{
  "messages": [],
  "traceData": {}
}
```

- `messages[]`：聊天流，按时间顺序排列。
- `traceData{}`：以 `turnId` 为 key 的溯源数据，每一轮对应一个对象。
- `messages[].turnId` 与 `traceData` 的 key **必须一致**，这是聊天流和溯源页的连接键。

实际 `fetchInitialData()` 还会额外返回：

```json
{
  "messages": [],
  "traceData": {},
  "state": { "...": "原始 /api/state 快照" },
  "source": "api"
}
```

`source` 取值：`"api"`（后端成功）/ `"mock"`（兜底）。

### 2.2 `messages` 结构

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | string | 是 | 消息唯一 ID，React key |
| `turnId` | string | 是 | 轮次 ID，例如 `turn-1`，与 `traceData` 的 key 对应 |
| `role` | `"user"` \| `"ai"` | 是 | 用户 / AI。后端历史里的 `lxf`、`assistant` 会被前端归一化为 `ai` |
| `name` | string | 是 | 展示名：`陆银` / `冷旭帆` |
| `text` | string | 是 | 消息正文，支持换行 |
| `time` | string | 是 | 展示时间，例如 `23:52` |
| `action` | string | 否 | AI 气泡上方的小字标签，例如“信任评估 · 追问真实来意” |

示例：

```json
[
  {
    "id": "m1",
    "turnId": "turn-1",
    "role": "user",
    "name": "陆银",
    "text": "旭帆，门口雨太大，先让我进去。",
    "time": "23:52"
  },
  {
    "id": "m2",
    "turnId": "turn-1",
    "role": "ai",
    "name": "冷旭帆",
    "text": "（推眼镜）门没锁。你晚了十七分钟。",
    "time": "23:52",
    "action": "信任评估 · 保持距离"
  }
]
```

### 2.3 `traceData` 结构

`traceData[turnId]` 的字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `turnId` | string | 是 | 轮次 ID |
| `turnLabel` | string | 是 | 展示标题，例如 `第 1 轮` |
| `groups` | array | 是 | 4 组，每组 6 个容器，共 24 容器 |
| `delta_ai` | array | 是 | 本轮 AI 认知变动 |
| `candidates_ai` | array | 是 | 本轮 AI 候选推测链 |
| `user_intent` | object | 是 | 用户意图标注（兼容旧版字符串） |

#### 2.3.1 完整 JSON 示例（一轮 24 容器）

```json
{
  "turnId": "turn-1",
  "turnLabel": "第 1 轮",
  "groups": [
    {
      "id": "group-A",
      "name": "A组 实体认知",
      "shortName": "A组",
      "nodes": [
        {
          "id": "group-A.char",
          "name": "角色容器",
          "label": "冷旭帆",
          "status": "active",
          "details": "自我：冷旭帆，307室住客，警觉而克制，习惯先观察再回应。",
          "data": { "self": "冷旭帆", "role": "住客", "status": "active" }
        },
        {
          "id": "group-A.user",
          "name": "用户容器",
          "label": "陆银",
          "status": "secret",
          "details": "对象：陆银，隐藏身份为财阀继承人，来意未明。",
          "data": { "user": "陆银", "hidden": "财阀继承人", "status": "secret" }
        },
        {
          "id": "group-A.item",
          "name": "物品容器",
          "label": "门禁卡",
          "status": "active",
          "details": "持有物品：门禁卡（307室）、眼镜、手机已关机。",
          "data": { "items": ["门禁卡", "眼镜", "手机(关机)"] }
        },
        {
          "id": "group-A.relation",
          "name": "关系网容器",
          "label": "旧识",
          "status": "active",
          "details": "关系：旧识，信任度 0.2，情绪值 0.5。",
          "data": { "relation": "旧识", "trust": 0.2, "mood": 0.5 }
        },
        {
          "id": "group-A.identity",
          "name": "身份核心",
          "label": "住客",
          "status": "active",
          "details": "核心身份：住客，不轻易表露真实立场。",
          "data": { "identity": "住客", "stance": "中立" }
        },
        {
          "id": "group-A.ability",
          "name": "能力档位",
          "label": "观察力S",
          "status": "active",
          "details": "能力档位：观察力 S，共情 B，行动力 A。",
          "data": { "observation": "S", "empathy": "B", "action": "A" }
        }
      ]
    },
    {
      "id": "group-B",
      "name": "B组 场景事件",
      "shortName": "B组",
      "nodes": [
        {
          "id": "group-B.scene",
          "name": "场景容器",
          "label": "307室",
          "status": "active",
          "details": "场景：307室，23:52，暴雨停电。",
          "data": { "location": "307室", "time": "23:52", "weather": "暴雨" }
        },
        {
          "id": "group-B.event",
          "name": "事件容器",
          "label": "大雨停电",
          "status": "active",
          "details": "事件：暴雨导致停电，电梯停在 7 楼，备用电源已启动。",
          "data": { "event": "大雨停电", "trigger": "暴雨" }
        },
        {
          "id": "group-B.weather",
          "name": "天气容器",
          "label": "暴雨",
          "status": "active",
          "details": "天气：暴雨 · 雷声，能见度低。",
          "data": { "weather": "暴雨", "level": "橙色预警" }
        },
        {
          "id": "group-B.time",
          "name": "时间容器",
          "label": "深夜",
          "status": "active",
          "details": "时间线：23:52，深夜时段。",
          "data": { "time": "23:52", "period": "深夜" }
        },
        {
          "id": "group-B.place",
          "name": "地点容器",
          "label": "7楼",
          "status": "active",
          "details": "地点：7 楼 307 室，门禁备用电源已启动。",
          "data": { "floor": 7, "room": "307室" }
        },
        {
          "id": "group-B.gate",
          "name": "门禁容器",
          "label": "门禁",
          "status": "active",
          "details": "门禁：被推开，声纹比对待确认。",
          "data": { "door": "开启", "access": "待确认" }
        }
      ]
    },
    {
      "id": "group-C",
      "name": "C组 认知与秘密",
      "shortName": "C组",
      "nodes": [
        {
          "id": "group-C.secret",
          "name": "秘密容器",
          "label": "关于左肩旧伤",
          "status": "secret",
          "details": "秘密：关于左肩旧伤，披露策略 never，永不主动公开。",
          "data": { "secret": "关于左肩旧伤", "disclosure_policy": "never" }
        },
        {
          "id": "group-C.cognition",
          "name": "认知容器",
          "label": "认知",
          "status": "active",
          "details": "认知：已知我是冷旭帆、对方是陆银；未知其真实来意。",
          "data": { "known": ["我是冷旭帆", "对方是陆银"], "unknown": ["真实来意"] }
        },
        {
          "id": "group-C.hidden",
          "name": "隐藏身份容器",
          "label": "财阀继承人",
          "status": "secret",
          "details": "隐藏身份：财阀继承人（红点·保密信息）。",
          "data": { "target": "陆银", "hidden": "财阀继承人" }
        },
        {
          "id": "group-C.memory",
          "name": "记忆容器",
          "label": "记忆",
          "status": "active",
          "details": "记忆：未闭合话题——「那天没说完的事」。",
          "data": { "memory": "那天没说完的事", "closed": false }
        },
        {
          "id": "group-C.intent",
          "name": "意图容器",
          "label": "意图",
          "status": "active",
          "details": "意图：两条候选——旧事重提 or 躲避暴雨。",
          "data": { "candidates": ["旧事重提", "躲避暴雨"] }
        },
        {
          "id": "group-C.emotion",
          "name": "情绪容器",
          "label": "情绪",
          "status": "active",
          "details": "情绪：calm，情绪值 0.5。",
          "data": { "emotion": "calm", "mood": 0.5 }
        }
      ]
    },
    {
      "id": "group-D",
      "name": "D组 机制",
      "shortName": "D组",
      "nodes": [
        {
          "id": "group-D.timeAdvancer",
          "name": "时间推进器",
          "label": "时间",
          "status": "active",
          "details": "时间推进：1x，未锁定，可由操作者手动推进。",
          "data": { "speed": "1x", "locked": false }
        },
        {
          "id": "group-D.emotionEngine",
          "name": "情绪引擎",
          "label": "情绪",
          "status": "active",
          "details": "情绪引擎：在线，当前 calm，无心跳异常。",
          "data": { "emotion": "calm", "heartbeat": false }
        },
        {
          "id": "group-D.reasoningEngine",
          "name": "推理引擎",
          "label": "推理",
          "status": "active",
          "details": "推理引擎：实体→场景→推理，同步模式。",
          "data": { "mode": "synchronous", "pipeline": "entity → context → reasoning" }
        },
        {
          "id": "group-D.voiceEngine",
          "name": "声纹比对引擎",
          "label": "声纹",
          "status": "active",
          "details": "声纹比对：「陆银」成功对齐，置信度 0.98。",
          "data": { "target": "陆银", "confidence": 0.98 }
        },
        {
          "id": "group-D.langGenerator",
          "name": "语言生成器",
          "label": "语言",
          "status": "active",
          "details": "语言生成：克制、短句、留白风格。",
          "data": { "style": "克制短句", "mode": "dialogue" }
        },
        {
          "id": "group-D.syncEngine",
          "name": "状态同步器",
          "label": "状态",
          "status": "active",
          "details": "状态同步：entities/context 已合并。",
          "data": { "merged": true, "dirty": false }
        }
      ]
    }
  ],
  "delta_ai": [
    { "container": "关系容器", "old": "陌生人", "new": "旧识" },
    { "container": "情绪引擎", "old": "calm", "new": "alert" },
    { "container": "意图容器", "old": "未明确", "new": "躲避暴雨" }
  ],
  "candidates_ai": [
    { "text": "陆银深夜来访是为躲避暴雨", "confidence": 0.7 },
    { "text": "陆银另有隐情，来意不明", "confidence": 0.3 }
  ],
  "user_intent": {
    "surface": "我真的是因为大雨走错路了。",
    "motive": "想先自然开口，试探他是否还愿意信我。",
    "inference": "他推眼镜的动作是在审视我，克制但没赶人。"
  }
}
```

#### 2.3.2 字段说明

**容器节点 `nodes[]`**

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 稳定标识，格式 `group-X.containerKey`，如 `group-A.relation` |
| `name` | string | 容器中文名，如 `关系网容器` |
| `label` | string | 当前值短标签，如 `旧识` / `暴雨` / `情绪` |
| `status` | `"active"` \| `"secret"` | 绿点 / 红点 |
| `details` | string | 一句话说明，展开卡片时显示 |
| `data` | object | 自由结构，展开后 JSON 展示，字段可按容器自定义 |

> `id` 是前端把 `/api/state` 覆盖到对应容器时的唯一依据。
> 新增容器时必须同时修改 `data/mock/chatData.js` 的 `GROUPS` / `NODES` / `makeDetail`。

**`delta_ai[]`**

```json
[
  { "container": "关系容器", "old": "陌生人", "new": "旧识" }
]
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `container` | string | 容器中文名（与 24 容器命名对应） |
| `old` | string | 本轮之前的值 |
| `new` | string | 本轮之后的值 |

**`candidates_ai[]`**

```json
[
  { "text": "陆银深夜来访是为躲避暴雨", "confidence": 0.7 }
]
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `text` | string | 候选推测文本 |
| `confidence` | number (0~1) | 置信度，前端渲染为百分比进度条 |

**`user_intent`**

```json
{
  "surface": "表层意图：我这句话字面意思是什么。",
  "motive": "深层动机：我其实想试探 / 掩饰什么。",
  "inference": "对 AI 的推断：我从他的回复里看出了什么。"
}
```

兼容旧版字符串：

```json
{ "user_intent": "旧版整段意图字符串" }
```

前端 `normalizeIntent()` 会把字符串整体放入 `surface`，其余字段为空。
`hasIntent()` 用于判断某轮是否“已批注”：三个字段至少一个非空。

### 2.4 后端接口契约

#### 2.4.1 `GET /api/state` — 初始化状态

前端 `fetchInitialData()` 调用。真实返回示例：

```json
{
  "emotion": 48.95,
  "emotion_label": "平静",
  "body": "身体状态摘要",
  "mind": "心理状态摘要",
  "relationship": "关系: 陌生人（信任0/100）——保持最远距离。不说话。不看。不靠近。",
  "wang_claim": false,
  "wang_trust": 0,
  "verified_evidence": [],
  "last_thought": "刚才那句话……",
  "pending_question": null,
  "user_state": {
    "mood": "平静",
    "mood_streak": 0,
    "stress": 0,
    "identity": "未知",
    "relationship": "陌生人（亲密度0）",
    "lxf_to_user": "保持距离",
    "persistent_conditions": [],
    "top_topics": []
  },
  "world": {
    "day": 1499,
    "time_of_day": "傍晚",
    "weather": "晴",
    "weather_desc": "阳光从训练场的铁丝网漏进来，在地上划出整齐的格子。"
  },
  "recent_events": ["system.weather_change", "lengxufan.action"],
  "dorm_activities": {
    "向云舟": "蹲在地上修一盏台灯",
    "黄景云": "趴在床上打电话",
    "叶清辞": "坐在书桌前发呆"
  },
  "last_milestone": null
}
```

**必填字段**（缺一个就会触发 `[API ERROR]` 并回退 Mock）：

- `emotion`：number
- `emotion_label`：string
- `relationship`：string
- `world`：object，且包含 `weather`、`time_of_day`

**可选扩展**：后端未来若能在 `/api/state` 里附带聊天记录和轮次溯源，前端会自动采用：

```json
{
  "emotion": 48.95,
  "emotion_label": "平静",
  "relationship": "关系: 旧识（信任35/100）",
  "world": { "weather": "暴雨", "time_of_day": "深夜" },
  "messages": [
    {
      "id": "m1",
      "turnId": "turn-1",
      "role": "user",
      "name": "陆银",
      "text": "旭帆，门口雨太大。",
      "time": "23:52"
    }
  ],
  "traceData": {
    "turn-1": { "...": "同 2.3.1 的 traceData[turnId] 结构" }
  }
}
```

> 当前 Flask 只返回状态快照，不返回 `messages` / `traceData`；
> 因此前端默认沿用 `chatData.js` 的 3 轮会话骨架，并用真实 `state` 覆盖 24 容器中的动态字段。

#### 2.4.2 `POST /api/chat/stream` — 流式对话

请求：

```http
POST /api/chat/stream
Content-Type: application/json

{
  "message": "旭帆，门口雨太大，先让我进去。",
  "char_id": "lengxufan"
}
```

响应必须为 `text/event-stream`，事件格式：

```text
data: {"delta":"（推"}

data: {"delta":"眼镜）"}

data: {"done":true,"reply":"（推眼镜）门没锁。你晚了十七分钟。","state":{ ...同 /api/state... }}
```

异常事件：

```text
data: {"error":"流式响应中断"}
```

前端消费规则：

1. `delta` 只用于实时预览气泡（`onDelta`）；
2. 最终消息正文优先使用 `done.reply`；
3. `done.state` 会用于生成新一轮溯源数据；
4. `delta_ai` 由前端对比“上一轮 state”和“本轮 state”自动计算；
5. `candidates_ai` 当前留空（后端尚未提供候选推测链）；
6. 流失败时聊天页自动使用 `AUTO_REPLIES` 本地回复，并打印
   `[API ERROR] POST /api/chat/stream ...`。

命令行调试：

```powershell
curl.exe -N -X POST http://127.0.0.1:5000/api/chat/stream `
  -H "Content-Type: application/json" `
  -d "{\"message\":\"你好\",\"char_id\":\"lengxufan\"}"
```

#### 2.4.3 `POST /api/annotate` — 保存用户意图标注

请求：

```http
POST /api/annotate
Content-Type: application/json

{
  "turn_id": "turn-3",
  "user_intent": {
    "surface": "都有。你……还愿意信我吗？",
    "motive": "试探他对我的态度有没有变，同时给自己留退路。",
    "inference": "他把话题推回给我、逼我说出真正原因，是在反将一军。"
  }
}
```

成功响应：

```json
{
  "message": "标注已保存",
  "turn_id": "turn-3",
  "user_intent": {
    "surface": "都有。你……还愿意信我吗？",
    "motive": "试探他对我的态度有没有变，同时给自己留退路。",
    "inference": "他把话题推回给我、逼我说出真正原因，是在反将一军。"
  }
}
```

错误响应：

```json
{ "error": "turn_id 不能为空" }
```

存储实现：

- 模型：`backend/models.py` 的 `TurnAnnotation`
- 数据表：`turn_annotations`
- 唯一键：`client_id + turn_id`（同一浏览器同一轮只保留最新标注）
- `client_id` 存在 Flask session 中，未登录用户也能保存
- 新表在 `python backend/run.py` 启动时自动创建

> 旧的 `PUT /api/conversations/<id>/annotate` 仍然保留，服务于旧前端；
> 新前端只使用 `POST /api/annotate`。

### 2.5 `GET /api/state` → 24 容器的映射表

映射代码在 `src/api/chatApi.js` 的 `stateNodePatch()` / `applyStateToTrace()`。

| 后端字段 | 覆盖的容器 | 规则 |
|---|---|---|
| `emotion` + `emotion_label` | `group-C.emotion`、`group-D.emotionEngine` | `mood = emotion / 85`；展示值四舍五入 |
| `relationship` | `group-A.relation` | 从字符串解析 `信任N/100` → `trust=N/100`；关系阶段作为 `label` |
| `world.day` / `world.time_of_day` | `group-B.time`、`group-B.place`、`group-D.timeAdvancer` | 世界时间、地点 |
| `world.weather` / `world.weather_desc` | `group-B.weather`、`group-B.scene` | 天气标签与描述 |
| `body` / `mind` | `group-A.char` | 身体 / 心理状态 |
| `last_thought` | `group-D.reasoningEngine` + `delta_ai` | 最近思考 |
| `pending_question` | `group-C.intent` | 待确认问题 |
| `user_state` | `group-A.user` | 支持 object 或 string |
| `recent_events` | `group-B.event` | 最近事件列表 |
| `last_milestone` | `group-C.memory` | 关系/记忆里程碑 |
| `wang_claim` / `wang_trust` | `group-A.relation` 的信任兜底 | 没有可解析的 `信任N/100` 时使用 |

未在表中的容器保持 Mock 原值，不破坏 24 容器结构。

### 2.6 容错规则（必须保留）

| 场景 | 行为 | 日志前缀 |
|---|---|---|
| `/api/state` 请求失败 | 返回 `chatData` Mock 数据，页面正常渲染 | `[API ERROR]` |
| `/api/state` 字段缺失 / 类型错误 | 同上，并附带缺失字段说明 | `[API ERROR]` |
| `/api/chat/stream` 失败 | 使用 `AUTO_REPLIES` 本地回复 | `[API ERROR]` |
| `/api/annotate` 失败 | 本地 Zustand 已更新，仅后端同步失败，不阻断返回 | `[API ERROR]` |

**原则**：任何请求失败都不能抛到 React 渲染层，不能白屏。

---

## 3. 目录导航树

```text
frontend/
├── docs/
│   ├── ARCHITECTURE.md
│   └── ARCHITECTURE_GUIDE.md        # 本文档
├── public/                          # favicon / 背景图 / 角色立绘
├── src/
│   ├── api/
│   │   └── chatApi.js               # 前端唯一后端入口
│   ├── store/
│   │   └── useChatStore.js          # 兼容导出（旧路径仍可用）
│   ├── utils/
│   │   └── README.md                # 跨功能纯逻辑预留；Chat 逻辑仍在 features/Chat/utils
│   ├── features/
│   │   ├── Chat/
│   │   │   ├── ChatDashboard.jsx    # Chat 入口：初始化 + 四视图调度 + 挂载抽屉
│   │   │   ├── components/
│   │   │   │   ├── chat/            # 聊天与回放纯 UI
│   │   │   │   │   ├── Avatar.jsx
│   │   │   │   │   ├── ChatBubble.jsx
│   │   │   │   │   ├── ChatInput.jsx
│   │   │   │   │   ├── MessageList.jsx
│   │   │   │   │   ├── TraceIcon.jsx
│   │   │   │   │   └── TypingIndicator.jsx
│   │   │   │   ├── common/          # 跨业务共享 UI
│   │   │   │   │   └── IntentField.jsx
│   │   │   │   ├── history/         # 历史轮次纯 UI
│   │   │   │   │   └── HistoryTurnCard.jsx
│   │   │   │   ├── profile/         # 人物档案 UI + 抽屉容器
│   │   │   │   │   ├── ProfileDrawer.jsx
│   │   │   │   │   ├── ProfileHero.jsx
│   │   │   │   │   ├── ProfileInfoList.jsx
│   │   │   │   │   ├── ProfileRelation.jsx
│   │   │   │   │   └── ProfileSecrets.jsx
│   │   │   │   └── trace/           # 溯源页各面板纯 UI
│   │   │   │       ├── AiDeltaPanel.jsx
│   │   │   │       ├── CandidateList.jsx
│   │   │   │       ├── DeltaCard.jsx
│   │   │   │       ├── TraceAllContainers.jsx
│   │   │   │       ├── TraceContainerCard.jsx
│   │   │   │       ├── TraceDialogue.jsx
│   │   │   │       ├── TraceGroupSection.jsx
│   │   │   │       └── UserIntentPanel.jsx
│   │   │   ├── stores/
│   │   │   │   └── useChatStore.js  # Zustand 状态机实际实现
│   │   │   ├── utils/               # 纯逻辑 + 状态/请求 hooks
│   │   │   │   ├── chatMerge.js
│   │   │   │   ├── profileFormat.js
│   │   │   │   ├── profileParser.js
│   │   │   │   ├── profileSections.js
│   │   │   │   ├── profileTrace.js
│   │   │   │   ├── useChatSender.js
│   │   │   │   └── useIntentEditor.js
│   │   │   └── views/               # 四个主视图骨架
│   │   │       ├── AnnotationView.jsx
│   │   │       ├── ChatView.jsx
│   │   │       ├── HistoryView.jsx
│   │   │       └── TraceView.jsx
│   │   ├── Cognition/
│   │   │   └── CognitionView.jsx
│   │   ├── Hub/
│   │   │   ├── HubView.jsx
│   │   │   └── components/
│   │   │       └── HubNode.jsx
│   │   ├── Intro/
│   │   │   ├── BackgroundScene.jsx
│   │   │   ├── HoloUI.jsx
│   │   │   ├── IntroScreen.jsx
│   │   │   └── config.js
│   │   └── Terminal/
│   │       └── TerminalSelectView.jsx
│   ├── App.jsx
│   ├── index.css
│   └── main.jsx
├── index.html
├── vite.config.js                   # /api 代理 + @ 别名
├── tailwind.config.js
├── postcss.config.js
└── package.json
```

### 3.1 文件职责

| 路径 | 职责 | 不要放什么 |
|---|---|---|
| `src/api/chatApi.js` | `fetchInitialData` / `sendChatStream` / `saveAnnotation` / 状态映射 / SSE 解析 | 视图 DOM、React 组件 |
| `data/mock/chatData.js` | 24 容器定义、Mock 消息、`buildTurnTrace`、`normalizeIntent` | 网络请求 |
| `src/features/Chat/stores/useChatStore.js` | 视图状态、消息、溯源、批注、初始化容错 | JSX、样式、纯数据变换 |
| `src/features/Chat/utils/chatMerge.js` | 本地缓存与后端 messages / traceData 的增量合并 | store 状态、JSX |
| `src/features/Chat/utils/profileTrace.js` | 安全读取、容器查找、`pickTrace` | 字段格式化、UI |
| `src/features/Chat/utils/profileFormat.js` | 百分比、能力、话题、物品字段格式化 | React、store |
| `src/features/Chat/utils/profileSections.js` | `buildRelation` / `buildSecrets` | JSX、网络请求 |
| `src/features/Chat/utils/profileParser.js` | 档案逻辑公共出口：`buildProfile` + `pickTrace` | JSX、直接渲染 |
| `src/features/Chat/utils/useChatSender.js` | 输入 / typing / streamText 状态、SSE 发送、Mock 降级 | JSX、样式 |
| `src/features/Chat/utils/useIntentEditor.js` | 意图草稿状态、`updateUserIntent`、`saveAnnotation` | JSX、样式 |
| `src/features/Chat/components/chat/*` | 消息流、气泡、头像、输入框纯 UI | store / API 请求 |
| `src/features/Chat/components/trace/*` | 对话回放、AI 面板、意图面板、24 容器纯 UI | store / API 请求 |
| `src/features/Chat/components/profile/ProfileHero|InfoList|Relation|Secrets` | 档案四区块纯 UI | 字段提取、兼容逻辑 |
| `src/features/Chat/components/profile/ProfileDrawer.jsx` | 档案抽屉容器：读取 store、调用 `pickTrace` / `buildProfile`、总装四区块 | 具体字段兼容 / 格式化 |
| `src/features/Chat/components/common/IntentField.jsx` | 批注页与溯源页共享输入框 | 业务状态 |
| `src/features/Chat/components/history/HistoryTurnCard.jsx` | 单条历史轮次卡片 | 轮次聚合、筛选 |
| `src/features/Chat/views/*` | 视图骨架：组合组件 + 调用 hooks / store | 复用性 UI 细节、数据解析 |
| `src/features/Chat/ChatDashboard.jsx` | 功能入口：初始化、互斥渲染四视图、挂载抽屉 | 具体业务细节 |
| `src/features/{Hub,Intro,Cognition,Terminal}` | 中枢 / 入场 / 认知 / 终端场景功能 | Chat 内部实现 |
| `src/store/useChatStore.js` | 兼容导出，指向 Chat 内部状态机 | 新业务逻辑 |
| `src/utils/` | 跨功能纯逻辑预留目录（当前仅 `README.md`） | React、store、请求、Chat 业务逻辑 |
| `vite.config.js` | 开发代理、`@` 别名 | 业务代码 |

### 3.2 数据流

```text
App
 └─ ChatDashboard
     └─ useChatStore.initialize()
         └─ fetchInitialData()
             └─ GET /api/state
                 └─ mapStateToChatData()
                     ├─ messages  ← 后端 messages（可选）或 mock 骨架
                     └─ traceData ← 后端 traceData（可选）或 mock，再叠加 state
                         ├─ mergeMessages()
                         ├─ mergeTraceData()
                         └─ set({ messages, traceData, stateSnapshot, status })

ChatView
 └─ useChatSender.send()
     ├─ addMessage(user)
     └─ sendChatStream(text)
         ├─ onDelta → streamText 实时预览
         └─ done
             ├─ addMessage(ai, done.reply)
             ├─ buildTraceFromState(done.state, previousState)
             └─ applyStateSnapshot(done.state)

TraceView
 └─ useIntentEditor.saveEdit()
     ├─ updateUserIntent(turnId, intent)   # 本地立即生效
     └─ saveAnnotation(turnId, intent)
         └─ POST /api/annotate

AnnotationView.save()
 └─ 同样先 updateUserIntent，再调用 saveAnnotation

ProfileDrawer
 ├─ pickTrace(traceData, activeTurnId)
 └─ buildProfile(role, trace)
```

### 3.3 依赖方向

```text
views  →  components
views  →  utils（hooks）
views  →  stores
views  →  api（AnnotationView.save）
stores →  api + mock + utils/chatMerge
utils hooks → stores + api + mock
utils/profile* → 纯函数，只依赖同层工具
components/chat|trace|history|profile 区块 → 纯 UI
ProfileDrawer → stores + utils/profileParser （组件层唯一容器例外）
```

---

## 4. 场景修改指南（开发者对照表）

### 4.1 常用改动

| 场景 | 改哪里 | 具体说明 |
|---|---|---|
| **改聊天气泡颜色** | `src/features/Chat/components/chat/ChatBubble.jsx` | 用户气泡：`bg-emerald-600/25`；AI 气泡：`bg-gray-800`；hover：`hover:bg-gray-700`。外层间距/时间分隔在 `components/chat/MessageList.jsx` |
| **改头像颜色/大小** | `src/features/Chat/components/chat/Avatar.jsx` | `SIZES` 控制 `h-8/h-9/h-12`；AI 色 `bg-blue-600/30`，用户色 `bg-emerald-600/25` |
| **改聊天页顶栏 / 气泡事件分发** | `src/features/Chat/views/ChatView.jsx` | `STATUS_TEXT` 在线状态文案；`handleBubbleClick` / `handleBubbleDoubleClick` / `handleAvatarClick` |
| **改消息流 / 时间分隔 / 自动滚动** | `src/features/Chat/components/chat/MessageList.jsx` | `showTime` 按 `message.time` 变化判断；`bottomRef` 自动滚动；气泡传入 `interactive` / `avatarSize="md"` |
| **改底部输入框** | `src/features/Chat/components/chat/ChatInput.jsx` | Enter 触发 `onSend`、发送按钮、占位文案 |
| **改发送逻辑 / SSE / Mock 降级** | `src/features/Chat/utils/useChatSender.js` | 90 秒超时、`AUTO_REPLIES`、`replyCounter`、`stageFromRelationship` / `describeAction` |
| **改溯源页认知变动卡片** | `src/features/Chat/components/trace/DeltaCard.jsx` | 卡片边框、旧值删除线、新值 `text-accent-blue` |
| **改候选推测进度条** | `src/features/Chat/components/trace/CandidateList.jsx` | `confidence` → 百分比；进度条 `bg-accent-blue` |
| **改 24 容器折叠卡片** | `src/features/Chat/components/trace/TraceContainerCard.jsx` | `DOT_COLOR` 控制 active/secret 圆点；详情 `<pre>` 展示 `node.data` |
| **改溯源页对话回放** | `src/features/Chat/components/trace/TraceDialogue.jsx` | 复用 `ChatBubble`（`showMeta`）渲染本轮 user / ai 两条消息 |
| **改溯源页左侧 AI 面板** | `src/features/Chat/components/trace/AiDeltaPanel.jsx` | 装配 `DeltaCard` / `CandidateList`，含“本轮无认知变动”“暂无候选推测”空状态 |
| **改溯源页右侧意图面板** | `src/features/Chat/components/trace/UserIntentPanel.jsx` | 展示 / 编辑切换、三个 `IntentField`、保存/取消按钮 |
| **改意图草稿 / 保存请求** | `src/features/Chat/utils/useIntentEditor.js` | `editing` / `saving` / 三字段草稿；`openEdit` / `cancelEdit` / `saveEdit` |
| **改底部 24 容器折叠区** | `src/features/Chat/components/trace/TraceAllContainers.jsx` | `showAll` 展开状态；按组渲染 `TraceGroupSection` |
| **改溯源页整体布局** | `src/features/Chat/views/TraceView.jsx` | 顶栏返回、`trace` 选取、回放区 / 左右对比区 / 底部容器区拼装 |
| **改历史轮次聚合 / 筛选** | `src/features/Chat/views/HistoryView.jsx` | 按 `turnId` 聚合、已批注筛选 Tab、空状态 |
| **改历史轮次卡片样式** | `src/features/Chat/components/history/HistoryTurnCard.jsx` | 已批注边框与红点 `[!]`、用户/AI 摘要、等待回复占位 |
| **改全屏意图批注页** | `src/features/Chat/views/AnnotationView.jsx` | 上下文回放、三个 `IntentField`、`save()` 先 `updateUserIntent` 再 `saveAnnotation` |
| **改批注输入框样式** | `src/features/Chat/components/common/IntentField.jsx` | label / hint / 多行输入框样式 |
| **改人物档案抽屉总装** | `src/features/Chat/components/profile/ProfileDrawer.jsx` | 读取 `traceData` / `activeTurnId`，调用 `pickTrace` / `buildProfile`，总装四个区块；顶栏与关闭逻辑 |
| **改档案字段解析 / 兼容** | `src/features/Chat/utils/profileParser.js` | `buildProfile` 公共出口；内部按 `profileTrace` / `profileFormat` / `profileSections` 分层 |
| **改档案头像 / 基础信息 / 关系 / 秘密区块** | `src/features/Chat/components/profile/ProfileHero.jsx` 等四个区块文件 | `ProfileHero` / `ProfileInfoList` / `ProfileRelation` / `ProfileSecrets`，均只接收已解析好的数据 |
| **加一个新的后端接口** | `src/api/chatApi.js` | 新增导出函数；使用 `requestJson` / `fetch`；错误统一 `[API ERROR]` |
| **改 `/api` 代理地址** | `vite.config.js` | `server.proxy['/api'].target` |
| **加一个新的容器数据结构** | `data/mock/chatData.js` | 在 `NODES` 增加节点；在 `makeDetail` 增加 `case`；`buildTurnTrace` 自动生成 |
| **新增一组容器（如 E 组）** | `data/mock/chatData.js` | `GROUPS` 加一组；`NODES` 加对应 key；视图会自动渲染 |
| **让后端字段覆盖新容器** | `src/api/chatApi.js` | 在 `stateNodePatch(key, node, state)` 增加 `case` |
| **改初始化容错** | `src/features/Chat/stores/useChatStore.js` | `initialize` / `status` / `dataSource` / `apiError` |
| **改本地缓存与后端数据合并** | `src/features/Chat/utils/chatMerge.js` | `mergeMessages` / `mergeTraceData` 的增量覆盖规则 |
| **改 SSE 解析** | `src/api/chatApi.js` | `parseSseBlock` / `sendChatStream` |
| **加跨功能纯工具** | `src/utils/` | 只放不依赖 React / store / 请求的纯函数；Chat 专属逻辑仍放 `src/features/Chat/utils/` |
| **改 @ 别名** | `vite.config.js` | `resolve.alias['@'] = ./src` |

### 4.2 典型操作步骤

#### A. 我要加一个新的后端接口

1. 在 `src/api/chatApi.js` 新增导出函数，例如：

   ```js
   export async function fetchMemories(charId = 'lengxufan') {
     try {
       return await requestJson(`/characters/${charId}/memories`)
     } catch (error) {
       console.error('[API ERROR] GET /api/characters/.../memories 失败', error)
       return { ok: false, data: [] }
     }
   }
   ```

2. 在 `views/*`、`stores/*` 或 `utils/*` 的 hooks 中调用，**不要在 `components/*` 里发请求**
   （`ProfileDrawer` 只读 store，也不发请求）。
3. 若接口需要新数据结构，先在 `data/mock/chatData.js` 定义 Mock 契约。
4. 在本文档第 2 章补充契约。

#### B. 我要加一个新的容器数据结构

1. 在 `data/mock/chatData.js` 的 `NODES[groupId]` 中新增：

   ```js
   { key: 'newThing', name: '新容器', label: '初始值', status: 'active' }
   ```

2. 在 `makeDetail(key, ctx)` 中加 `case 'newThing'`，返回 `{ details, data }`。
3. `buildTurnTrace` 会自动生成 `id = group-X.newThing`。
4. 若后端 `/api/state` 要驱动它，在 `src/api/chatApi.js` 的
   `stateNodePatch` 中加 `case 'newThing'`。
5. 刷新后，`TraceView` 底部“展开查看全部 24 容器”会自动出现新节点。

#### C. 我要改气泡颜色

1. 打开 `src/features/Chat/components/chat/ChatBubble.jsx`；
2. 修改 `bubbleTone`：

   ```js
   const bubbleTone = isUser
     ? 'rounded-br-sm bg-emerald-600/25'
     : 'rounded-bl-sm bg-gray-800'
   ```

3. `ChatBubble` 同时被 `MessageList`、`TraceDialogue`、`AnnotationView` 复用。
   若只想改聊天页，在 `MessageList` 里给 `ChatBubble` 追加 `className`
   （组件已支持该 prop），不要直接改共享的 `bubbleTone`。
   外层间距 / 时间分隔在 `components/chat/MessageList.jsx`，不在 `ChatView`。

#### D. 我要改溯源页的认知变动卡片

1. 打开 `src/features/Chat/components/trace/DeltaCard.jsx`；
2. 修改卡片类名、旧值/新值样式；
3. 数据来自 `trace.delta_ai`，由 `components/trace/AiDeltaPanel.jsx` 遍历渲染，
   面板本身由 `views/TraceView.jsx` 挂到左侧对比区。

#### E. 我要新增一个视图

1. 在 `src/features/Chat/views/` 新建 `XxxView.jsx`；
2. 在 `src/features/Chat/ChatDashboard.jsx` 增加互斥渲染分支；
3. 在 `stores/useChatStore.js` 的 `currentView` 注释/枚举中登记；
4. 若需要入口按钮，在对应 View 中调用 `setView('xxx')`。

---

## 5. 开发约定

1. **唯一请求入口**：所有 HTTP 请求只能写在 `src/api/chatApi.js`。
   `components/`、`views/`、`stores/` 不直接 `fetch`。
2. **Mock 优先**：新增数据结构先写 `data/mock/chatData.js`，再写 UI，再对接后端。
3. **单一状态源**：消息、溯源、批注、当前视图统一由
   `src/features/Chat/stores/useChatStore.js` 管理，不通过 props 层层传递。
4. **纯 UI 组件**：`components/chat|trace|history|profile` 下的区块组件不导入 store、
   不导入 api、不发请求。
   唯一例外是 `components/profile/ProfileDrawer.jsx`：它是档案抽屉容器，
   允许读取 store 并调用 `utils/profileParser`，但不发请求、不做字段兼容。
5. **路径别名**：跨目录导入优先用 `@/`，同级/父子目录用相对路径；
   禁止写死 `C:\...` 或 `http://127.0.0.1:5000`。
6. **错误前缀**：接口失败统一 `console.error('[API ERROR] ...')`；
   初始化失败必须返回 Mock，不能 throw 到渲染层。
7. **`turnId` 是连接键**：新增消息时务必写入与 `traceData` 一致的 `turnId`。
8. **兼容旧路径**：`src/store/useChatStore.js` 仅为兼容导出，
   新代码请从 `features/Chat/stores/useChatStore.js` 导入。

---

## 6. 已知限制 / TODO

| 限制 | 现状 | 建议 |
|---|---|---|
| `/api/state` 不含聊天记录 | 前端沿用 Mock 的 3 轮会话骨架 | 后端可扩展 `messages` / `traceData`，前端已支持 |
| 后端不返回 `candidates_ai` | 新轮次候选推测链为空 | 后端可在 `done.state` 或未来 `/api/trace` 中补充 |
| 新轮次 `delta_ai` 由前端计算 | 只比较 emotion / relationship / last_thought / last_milestone | 后端若提供精确 delta，可直接替换 |
| 批注保存后不回读 | `POST /api/annotate` 已持久化，但初始化只请求 `/api/state` | 可增加 `GET /api/annotate` 并在 `fetchInitialData` 合并 |
| 新前端未接登录 | 聊天接口的 `user_id` 可为空；标注用匿名 `client_id` | 需要账号体系时再接 `/api/auth` |
| `Intro` / `Hub` 有 4 个 ESLint 历史报错 | `npm run build` 通过，`npm run lint` 失败；不影响 Chat 功能 | 后续单独清理 |
| 后端新增接口后需重启 | Flask 不会热加载路由/模型 | 改完 `python backend/run.py` 重启 |

---

## 7. 给 AI / 新人的交接清单

接手前请按顺序确认：

- [ ] 已读本文第 2 章“数据契约”，知道 `messages[].turnId` 与 `traceData` 的对应关系。
- [ ] 知道 `src/api/chatApi.js` 是唯一后端入口。
- [ ] 知道 `data/mock/chatData.js` 是唯一数据形状来源。
- [ ] 知道 `src/features/Chat/stores/useChatStore.js` 是唯一全局状态源。
- [ ] 知道 `components/chat|trace|history|profile` 下的区块组件是纯 UI，
      `views/` 负责编排；`components/profile/ProfileDrawer.jsx` 是唯一的组件层容器例外。
- [ ] 知道 `utils/` 放纯逻辑与 hooks（`useChatSender` / `useIntentEditor`），
      超过 200 行的业务文件必须先拆分。
- [ ] 修改后至少跑过 `npm run build`；涉及接口时跑过 `/api/state` 与 `/api/annotate`。
- [ ] 新增字段/接口后，同步更新本文第 2 章。

**最小验证命令**

```powershell
# 后端
python backend/run.py
Invoke-RestMethod http://127.0.0.1:5000/api/state

# 前端
cd frontend
npm run build
npm run dev
# 浏览器打开 http://127.0.0.1:5173
```
