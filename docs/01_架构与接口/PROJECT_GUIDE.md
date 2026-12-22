# PROJECT_GUIDE · 当前操作入口

> 本文只保留常用操作步骤，避免重复架构说明。详细事实分别链接到权威文档。

## 1. 启动后端

```powershell
cd backend
pip install -r requirements.txt
python run.py
```

默认地址：`http://127.0.0.1:5000`。修改 Python 后重启服务；当前入口未启用 Flask 热重载。

默认 V2 数据目录：

```text
backend/data/runtime/virtual_being_v2/
```

需要隔离实验时，在启动前设置 `VB_V2_DATA_DIR`；需要独立 Markdown 世界目录时设置 `VB_WORLD_DIR`。不要在同一服务进程里混用旧根目录数据树。

## 2. 运行后端测试

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

2026-12-21 实测：**694 passed**。必须从 `backend/` 执行并限定 `tests/`，避免根目录全树收集 `_archived_v1` 历史测试。

## 3. 可选前端

```powershell
cd frontend
npm install
npm run dev
```

生产构建：

```powershell
cd frontend
npm run build
```

Flask 只服务 `frontend/dist/` 构建产物；dist 缺失时显示构建提示，不直接服务源码 `index.html`。旧 HTML/V1 页面不是当前验收依据，前端 E2E 覆盖状态待核实。

## 4. 最小功能验证顺序

1. `GET /api/v2/entities`：确认实体列表和角色公开信息。
2. `POST /api/v2/chat`：发送一条用户消息，检查 `reply`、`events`、`scene` 和 `trace`。
3. `GET /api/v2/state`：核对角色、认知、近期事件和场景状态。
4. `POST /api/v2/char_chat`：分别用 `public`、`private` 验证公开传播差异。
5. `POST /api/v2/world/start`、`tick`、`stop`：核对世界状态、醒睡和 tick 响应。
6. `POST /api/v2/world/autonomy/run`：检查 `autonomy` 结果与真实事件变化。
7. `GET /api/v2/interpretations`：按 `entity_id` 和 `limit` 读取主观解读。

请求的完整字段、默认值和响应要点见 [API_CONTRACT.md](API_CONTRACT.md)。

## 5. 修改代码时查哪份文档

| 任务 | 权威文档 |
|---|---|
| 了解目录、数据树和修改入口 | [00_项目总览与修改指南.md](../00_核心指南/00_项目总览与修改指南.md) |
| 理解四域、pipeline 和 feature 接入 | [V2_ARCHITECTURE.md](V2_ARCHITECTURE.md) |
| 定位 backend 文件 | [BACKEND_MAP.md](BACKEND_MAP.md) |
| 调用或修改 API | [API_CONTRACT.md](API_CONTRACT.md) |
| 新增角色 | [ADD_NEW_CHARACTER.md](ADD_NEW_CHARACTER.md) |
| 查配置与运行时文件 | [04_数据文件结构与变动影响.md](../00_核心指南/04_数据文件结构与变动影响.md) |
| 构建与启动问题 | [BUILD.md](../03_工程与报告/BUILD.md) |
| 常见错误 | [TROUBLESHOOTING.md](../03_工程与报告/TROUBLESHOOTING.md) |
| 当前工程状态 | [ENGINEERING_STATUS_REPORT.md](../03_工程与报告/ENGINEERING_STATUS_REPORT.md) |

## 6. 修改闭环

1. 先确认现役调用链，不从 `_legacy` 或未注册 V1 路由复制实现。
2. 用临时数据目录复现和测试，避免污染正式 JSON/JSONL。
3. 改 API 时同步路由注册、方法、参数、响应和 API_CONTRACT。
4. 改 feature 时同步阶段接入、配置、store、幂等与边界测试。
5. 改事件结构时回归哈希链、传播、导出和维护工具。
6. 改 Python 后重启，再执行完整后端测试。
7. 文档与代码冲突时以实际代码和真实路由为准，并在文档中标注待核实项。

## 7. 当前边界

- 后端 44 个 API、34 个 feature 和 694 passed 是已核实基线。
- 前端产品化、公网部署、博客/创作展示和运维 SOP 仍是待办。
- SDK 与 Godot 为骨架/未验证。
- `docs/QYC_暗黑文/` 是创作素材，`docs/_status/` 是历史快照，`docs/_legacy/` 是归档；三者都不能覆盖当前代码事实。
