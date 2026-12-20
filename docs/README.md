> 当前阶段：Phase 12B 完成（686 passed），12C/12D 进行中

# 项目文档索引

> 2026-12-12 重构后索引。文档按「核心指南 / 架构说明 / 工程报告 / 操作手册 / 历史归档」分组。
> 如需了解 V1 → V2 迁移全貌，请从 **V2_ARCHITECTURE.md** 起步，再对照 **00_项目总览与修改指南.md**。

---

## 一、核心指南（必读）

| 文档 | 一句话摘要 |
|---|---|
| [V2_ARCHITECTURE.md](V2_ARCHITECTURE.md) | **V2 微内核架构总览**：四域模块（实体/认知/事件/记忆）+ 编排器 + 路由的目录结构与职责边界 |
| [00_项目总览与修改指南.md](00_项目总览与修改指南.md) | 项目骨架全景与修改前必读：顶层目录职责、双数据树、workbench 独立工具定位 |
| [01_项目用途与目标说明.md](01_项目用途与目标说明.md) | 一句话定位 + 三种消费形态（互动叙事 / 世界观生产 / 游戏 NPC）+ 核心理念 |

## 二、项目文档（_项目文档/ 原址归集）

| 文档 | 一句话摘要 |
|---|---|
| [02_前端页面与逻辑咬合清单.md](02_前端页面与逻辑咬合清单.md) | 前端 feature 与后端路由的 1:1 对照表：哪个页面调哪个 API |
| [03_后端接口与推演逻辑说明.md](03_后端接口与推演逻辑说明.md) | Flask 路由 /api/* 全量清单 + V1 / V2 两套推演链路差异 |
| [04_数据文件结构与变动影响.md](04_数据文件结构与变动影响.md) | 四域 JSON 字段定义 + 写入者 + 变更影响 + 数据双树（运行时 vs 迁移）说明 |
| [05_文件夹构件说明.md](05_文件夹构件说明.md) | backend / frontend / workbench / tools 目录逐目录职责拆解 |
| [99_即时叙事与开发方向.md](99_即时叙事与开发方向.md) | 开发节奏记录 + 近期迭代方向备忘 |

## 三、架构说明

| 文档 | 一句话摘要 |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | 早期架构草图（与 V2 已不完全一致，读时以 V2_ARCHITECTURE 为准） |
| [BACKEND_MAP.md](BACKEND_MAP.md) | backend/ 目录逐文件职责地图：每个模块做什么、谁依赖谁 |
| [WORLD_ENGINE_ARCHITECTURE.md](WORLD_ENGINE_ARCHITECTURE.md) | 世界引擎底层规则体系（规则引擎 / 理念矩阵 / MD 双向同步） |
| [WORKBENCH_ARCH.md](WORKBENCH_ARCH.md) | workbench/ 本地 Markdown 工作台架构：Vite + TS + IndexedDB 三态编辑器 |
| [building-ai-npc-hybrid-architecture.md](building-ai-npc-hybrid-architecture.md) | AI NPC 混合架构理念：规则兜底 + LLM 措辞的"代码管里子，AI 管面子"设计 |

## 四、工程报告

| 文档 | 一句话摘要 |
|---|---|
| [ENGINEERING_STATUS_REPORT.md](ENGINEERING_STATUS_REPORT.md) | 工程状态报告：V1/V2 链路现状 + 待办 + 技术债清单 |
| [SYSTEM_AUDIT_REPORT.md](SYSTEM_AUDIT_REPORT.md) | 系统审计报告：模块依赖图 + 循环依赖 + 静态扫描结果 |
| [NIGHT_BACKEND_REPORT.md](NIGHT_BACKEND_REPORT.md) | 夜班后端开发记录（2026-11-03）：具体改了哪些文件 |
| [NIGHT_SHIFT_REPORT.md](NIGHT_SHIFT_REPORT.md) | 夜班总体报告：前后端联动问题 + 修复记录 |
| [CHAT_E2E_FIX.md](CHAT_E2E_FIX.md) | Chat 端到端修复记录：V1 chat_api → V2 chat_v2_routes 的迁移细节 |
| [_NightRun_ErrorLog.md](_NightRun_ErrorLog.md) | 夜班报错速查：V1/V2 混跑期的典型错误与解决方案 |

## 五、操作手册

| 文档 | 一句话摘要 |
|---|---|
| [PROJECT_GUIDE.md](PROJECT_GUIDE.md) | 项目入门指南：从 clone 到跑通全链路的 step-by-step |
| [API_CONTRACT.md](API_CONTRACT.md) | API 契约书：所有 /api/* 端点的 request/response schema |
| [BUILD.md](BUILD.md) | 构建说明：前后端 build + SDK 打包 + Godot 集成 |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | 常见错误排查清单：端口占用 / 数据库锁 / ChromaDB 初始化 |
| [ADD_NEW_CHARACTER.md](ADD_NEW_CHARACTER.md) | 添加新角色 step-by-step：从 MD 档案到前端聊天框可见 |

## 六、历史归档（_legacy/）

> 旧时代文档，描述 V1 架构或已废弃的前端。仅供溯源，**新开发不要参照**。

| 文档 | 说明 |
|---|---|
| PROJECT_MAP.md | 旧版项目地图（描述 frontend_old/） |
| PROJECT_OVERVIEW.md | 旧版项目总览（V1 时代） |
| DOCS_INDEX.md | 旧版 docs 索引（已被本文件取代） |
| DOCS_MAP.md | 旧版 docs 地图 |
| frontend/docs/ARCHITECTURE.md | 旧前端架构文档（HTML/CSS/JS 时代） |
| frontend/docs/ARCHITECTURE_GUIDE.md | 旧前端架构指南 |

---

## 已知偏差（文档描述与当前工作区不一致）

- `00_项目总览` 提到的 `data/source/worldview/_Old_Draft` 200 篇 MD 档案：**当前工作区不存在**。迁移未执行或数据未入库。
- `sdk/lengxufan_engine/` 仍包含 V1 残留（event_bus / world_state），但 SDK 独立打包不阻塞主链路。
- Godot 场景骨架（`godot/scenes/Room.tscn` / `scripts/`）仅为最小验证集，未接入运行时。
