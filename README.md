# 冷旭帆 · 虚拟生命体 (V2 微内核)

> 以"AI 角色"为入口的世界构建与互动叙事引擎。底层用规则与状态机保证连续性，表层用 LLM 生成对话。

## 技术栈
- **前端**：React 19 + Vite + Zustand + TailwindCSS
- **后端**：Flask + 纯 JSON/JSONL 持久化（V2 微内核）
- **AI 引擎**：支持多模型路由（通义/GLM/DeepSeek），具备 secret_guard 防泄露机制

## 核心架构：V2 微内核
- **Entity (实体)**：`backend/entities/`
- **Cognition (认知)**：`backend/cognition/`
- **Event (事件)**：`backend/events/` (哈希链)
- **Memory (记忆)**：`backend/memory/`
- **Orchestrator (编排器)**：`backend/orchestrator.py` 负责流水线

## 快速启动
### 后端
```
cd backend
pip install -r requirements.txt
python run.py
# 访问 http://127.0.0.1:5000
# 运行测试: python -m pytest tests/ (预期 130 passed)
```

### 前端
```
cd frontend
npm install
npm run dev
# 访问 http://localhost:5173
```

## 接口说明 (V2)
- `POST /api/v2/chat`：单轮对话主入口
- `GET /api/v2/state`：获取角色与世界状态快照
- `GET /api/v2/entities`：获取实体档案

---

## 文档中心

完整文档请查阅 [docs/README.md](docs/README.md)：
- 架构设计 → `docs/V2_ARCHITECTURE.md`
- 项目骨架 → `docs/00_项目总览与修改指南.md`
- 接口契约 → `docs/API_CONTRACT.md`
- 模块地图 → `docs/modules/SDK_MAP.md` / `DATA_MAP.md` / `GODOT_MAP.md` / `TOOLS_MAP.md`
- 开发日志 → `docs/journal/`
- V1 历史 → `docs/_legacy/`
