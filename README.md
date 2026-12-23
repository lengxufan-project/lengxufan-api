# 冷旭帆 · AI 角色世界模拟引擎 V2

> 以 AI 角色为入口的世界模拟与互动叙事引擎。V2 采用微内核架构：实体、认知、事件、记忆四个核心域承载状态，`features/` 按阶段扩展行为，编排器负责组织一轮对话或世界推进。

## 当前阶段

- 已接入 **8 个 AI 角色**：冷旭帆、黄景云、叶清辞、陆华望、陆华希、秦狐戏、冉昭然、向云舟；用户作为第 9 人进入共同世界。
- 默认共居场景为 **307 室**，并配置食堂、图书馆、操场等同场成员；其他场景定义见 `backend/config/scenes.json`。
- 已具备世界时间自转与醒来、角色自主决策、公开/私聊边界、内心解读读取、关系与记忆演化等能力。
- 后端回归基线：**694 passed**（2026-12-21，正确测试入口见下文）。
- 当前验收以 **V2 后端 API、状态文件和自动化测试** 为准；旧 HTML/V1 前端与旧 24 容器不再代表现行架构。

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python、Flask、蓝图路由、应用工厂 |
| 世界内核 | 实体 / 认知 / 事件 / 记忆四域，FeatureRegistry + ChatPipeline |
| 持久化 | JSON / JSONL / Markdown；用户认证另用 SQLite |
| AI 接入 | 多模型路由与角色提示词，秘密守卫、内心解读、反思和元认知 |
| 可选前端 | React 19、Vite、Zustand、Tailwind CSS；不属于 694 项后端测试的覆盖对象 |

## 目录地图

```text
backend/
├─ app.py                    Flask 应用工厂与当前蓝图注册
├─ run.py                    后端启动入口
├─ runtime/                  V2 运行时装配、编排门面与聊天流水线
├─ features/                 34 个可插拔功能目录
├─ entities/                 实体域
├─ cognition/                认知域
├─ events/                   事件域与场景状态
├─ memory/                   记忆域
├─ routes/                   当前 API 蓝图；V1 路由保留但未注册
├─ config/                   世界、角色、行为与种子配置
├─ data/runtime/virtual_being_v2/  唯一默认 V2 运行时数据树
└─ tests/                    后端自动化测试
frontend/                    可选 React 外壳与构建产物
docs/                        当前文档、历史日记、原始素材与归档
tools/                       开发辅助脚本（多数面向历史链路）
sdk/                         Python SDK 骨架
godot/                       Godot 集成骨架
workbench/                   独立 Markdown 工作台源码
```

## 快速启动

### 后端

```powershell
cd backend
pip install -r requirements.txt
python run.py
```

默认访问 `http://127.0.0.1:5000`。`run.py` 当前不启用 Flask 热重载；修改 Python 代码后需要重启进程。

运行时默认读写 `backend/data/runtime/virtual_being_v2/`。可用 `VB_V2_DATA_DIR` 覆盖数据目录，用 `VB_WORLD_DIR` 覆盖 Markdown 世界目录；不要再把根目录旧 `data/runtime/virtual_being_v2/` 当作默认服务数据树。

### 后端测试

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

预期结果：**694 passed**。必须从 `backend/` 执行并限定 `tests/`，避免根目录全树收集到 `_archived_v1` 历史测试。

### 可选前端

```powershell
cd frontend
npm install
npm run dev
```

开发服务器默认使用 Vite 端口；生产构建使用 `npm run build`，Flask 可服务已有 `frontend/dist/`。前端页面和接口咬合仍以实际源码为准，当前后端能力不依赖旧 HTML 页面。

## 核心接口

| 接口 | 用途 |
|---|---|
| `POST /api/v2/chat` | 用户与角色的一轮对话主入口 |
| `POST /api/v2/char_chat` | 角色间对话；`channel=public\|private` 控制公开传播边界 |
| `GET /api/v2/state` | 读取角色、认知、记忆、场景等状态快照 |
| `GET /api/v2/interpretations` | 读取角色对事件的主观内心解读 |
| `POST /api/v2/world/start` / `stop` / `tick` | 控制世界时间自转或手动推进 |
| `POST /api/v2/world/autonomy/run` | 执行角色自主决策 |
| `GET /api/v2/world/state` | 读取世界时钟与自主运行状态 |
| `GET /api/v2/entities` / `relations` | 读取实体档案和关系台账 |

完整方法、参数与响应要点见 [API_CONTRACT.md](docs/01_架构与接口/API_CONTRACT.md)。

## 文档入口

从 [docs/README.md](docs/README.md) 进入分层文档中心：

- 当前项目与修改入口：`docs/00_核心指南/00_项目总览与修改指南.md`
- V2 权威架构：`docs/01_架构与接口/V2_ARCHITECTURE.md`
- 后端目录地图：`docs/01_架构与接口/BACKEND_MAP.md`
- 文件级索引（每个文件做什么、属于哪一层）：`docs/01_架构与接口/FILE_INDEX.md`
- 新角色接入：`docs/01_架构与接口/ADD_NEW_CHARACTER.md`
- 最新开发记录：`docs/04_开发日记/2026-12-21.md`
- V1、旧前端与过时方案：仅保留在 `docs/_legacy/`，不作为新开发依据
