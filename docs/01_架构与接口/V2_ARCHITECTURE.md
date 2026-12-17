# 虚拟生命体 v2 微内核架构

## 目录结构

```text
backend/
├─ entities/                  # 模块一：实体与身份
│  ├─ models.py               # EntityRecord / IdentityCore（冻结）
│  ├─ repository.py           # entities.json，低频写、高频读
│  └─ service.py              # public_view / update_profile / identity_seal
├─ cognition/                 # 模块二：认知与推演
│  ├─ models.py               # Belief / EvidenceAnchor / PrivateNote
│  ├─ repository.py           # cognition.json
│  └─ service.py              # 观测、证据更新、置信度衰减、误解重排
├─ events/                    # 模块三：事件与状态
│  ├─ models.py               # EventRecord（冻结）/ SceneState / 归属锁
│  ├─ repository.py           # events.jsonl 追加式哈希链 + scene.json
│  └─ service.py              # 追加事件、时间推进、主线读取、完整性校验
├─ memory/                    # 模块四：记忆流水
│  ├─ models.py               # MemoryItem / MemoryTier / SourceAnchor
│  ├─ repository.py           # memories.json
│  └─ service.py              # remember / recall / degrade
├─ orchestrator.py            # 唯一中控流水线 + 单例工厂
├─ services/v2_reply_engine.py# 可选 LLM 回复引擎（只读公开上下文）
├─ routes/chat_v2_routes.py   # POST /api/v2/chat
└─ tests/test_v2_architecture.py
```

## 容器映射

| 理论容器 | 工程落点 |
|---|---|
| 角色容器 / 用户容器 / 物品容器 / 身份核心 | `entities`：`EntityRecord.entity_type`、`IdentityCore` |
| 认知容器 / 误解容器 / 秘密容器 | `cognition`：`Belief`、`misconceptions` 派生视图、`PrivateNote` |
| 交互容器 / 场景状态 / 事件主线 / 时间推进器 | `events`：`EventRecord`、`SceneState`、`thread_id/mainline`、`advance_time()` |
| 临时箱 / 历史归纳盒 / 来源锚 | `memory`：`tier=active/archive`、`SourceAnchor` |

## 边界规则

1. 四个领域包之间没有 import；只允许 `orchestrator.py` 组合调用。
2. `EntityRecord.public_view()` 是认知、记忆、回复引擎唯一能看到的实体数据。
3. `IdentityCore` 与 `secrets` 没有更新入口；`update_profile` 只接收白名单公开属性。
4. 认知层会递归拒绝包含 `secrets / identity_core / real_name / real_identity` 的观测数据。
5. `EventRecord` 冻结，AI 发起的事件在构造时强制 `sealed=true / ownership=ai_locked`。
6. `events.jsonl` 只有 append；哈希链在每次启动和 `verify_integrity()` 时逐条重算。
7. 记忆写入必须带 `SourceAnchor(event_id, quote)`，归档只改 tier，不删除锚点。

## 对话流水线

```text
用户输入
  -> 读取实体 public_view（不含 secrets / identity_core）
  -> 时间推进器推进叙事时间
  -> 追加 user 事件（event_time / record_time / initiator / action）
  -> 认知衰减 + 观测更新（证据锚 = user event_id）
  -> 召回 active 记忆（带 source_anchor）
  -> 组装公开上下文 -> 回复引擎
  -> 追加 AI 事件（AI 归属锁，causal_parent = user event_id）
  -> 以两条事件为锚写入记忆
  -> 低价值记忆降级到 archive
  -> 返回 reply / events / cognition / memory / scene / trace
```

## 接口

`POST /api/v2/chat`

```json
{
  "message": "我是陆华望，你还记得我吗？",
  "char_id": "lengxufan",
  "user_id": "demo",
  "session_id": "optional-session",
  "thread_id": "main",
  "use_llm": false
}
```

返回核心字段：

```json
{
  "version": "v2",
  "reply": "【冷旭帆没有立刻接话】……",
  "events": {
    "user": {"event_id": "evt_...", "event_time": "...", "record_time": "...", "initiator": "来访者", "action": "..."},
    "ai": {"event_id": "evt_...", "initiator": "冷旭帆", "ownership": "ai_locked", "sealed": true}
  },
  "cognition": {"active_beliefs": [], "misconceptions": []},
  "memory": {"stats": {}, "degraded": 0},
  "scene": {},
  "trace": []
}
```

`use_llm` 缺省时读取环境变量 `VB_V2_USE_LLM`（默认开启）；模型不可用时自动退回确定性兜底回复，不影响事件与记忆链路。

## 持久化位置

默认位于 `data/runtime/virtual_being_v2/`，可用环境变量 `VB_V2_DATA_DIR` 覆盖。
测试全部使用临时目录，不污染运行数据。
