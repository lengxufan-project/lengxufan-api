# 项目文档索引

> 对齐基准：2026-12-21 代码；文档复核与收尾：2026-12-22/23。V2 微内核，后端回归基线 **694 passed**。
> 阅读顺序：项目总览 → V2 架构 → API 契约 → 文件级索引 → 数据文件说明。标记为“权威”的文档描述当前代码；“历史”仅供溯源。
> 新窗口交接最少读这 4 份：[00_项目总览与修改指南](00_核心指南/00_项目总览与修改指南.md) → [V2_ARCHITECTURE](01_架构与接口/V2_ARCHITECTURE.md) → [API_CONTRACT](01_架构与接口/API_CONTRACT.md) → [FILE_INDEX](01_架构与接口/FILE_INDEX.md)。

## 00 · 核心指南

| 文档 | 状态 | 一句话摘要 |
|---|---|---|
| [00_项目总览与修改指南.md](00_核心指南/00_项目总览与修改指南.md) | 当前权威 | 汇总当前目录职责、34 个 feature、统一数据树、修改入口和 694 项测试基线。 |
| [01_项目用途与目标说明.md](00_核心指南/01_项目用途与目标说明.md) | 当前权威 | 说明 AI 角色世界模拟引擎的长期愿景及 12A–12D 后的完成度。 |
| [02_前端页面与逻辑咬合清单.md](00_核心指南/02_前端页面与逻辑咬合清单.md) | 当前权威 | 明确旧前端不再是验收基线，并列出当前最小 API 观测面。 |
| [03_后端接口与推演逻辑说明.md](00_核心指南/03_后端接口与推演逻辑说明.md) | 当前权威 | 解释 runtime 装配、ChatPipeline 阶段、角色间对话和世界自主推进。 |
| [04_数据文件结构与变动影响.md](00_核心指南/04_数据文件结构与变动影响.md) | 当前权威 | 区分配置文件、当前已有的 16 份运行时文件及按需创建的状态文件。 |
| [05_文件夹构件说明.md](00_核心指南/05_文件夹构件说明.md) | 当前权威 | 逐项目录说明职责，并为每个 feature 给出一句话定义。 |
| [99_即时叙事与开发方向.md](00_核心指南/99_即时叙事与开发方向.md) | 当前权威 | 记录 12A–12D 已完成能力和前端、公网、博客、SOP 等待办。 |

## 01 · 架构与接口

| 文档 | 状态 | 一句话摘要 |
|---|---|---|
| [V2_ARCHITECTURE.md](01_架构与接口/V2_ARCHITECTURE.md) | 当前权威 | 描述四域、runtime 装配、FeatureRegistry/Stages 和各功能接入方式。 |
| [BACKEND_MAP.md](01_架构与接口/BACKEND_MAP.md) | 当前权威 | 按当前 Flask 注册与运行时依赖说明 backend/ 的真实目录地图。 |
| [API_CONTRACT.md](01_架构与接口/API_CONTRACT.md) | 当前权威 | 按已注册蓝图列出 44 个 API 的方法、参数、响应要点和边界。 |
| [ADD_NEW_CHARACTER.md](01_架构与接口/ADD_NEW_CHARACTER.md) | 当前权威 | 给出从角色配置、种子、提示词到共场、关系和测试的新增角色流程。 |
| [FILE_INDEX.md](01_架构与接口/FILE_INDEX.md) | 当前权威 | 文件级索引：按目录列出每个文件的一句话职责、所属层、现役/历史状态与联动关系。 |
| [PROJECT_GUIDE.md](01_架构与接口/PROJECT_GUIDE.md) | 当前操作入口 | 保留启动、验证、排错的最短操作步骤，详细规则链接到权威文档。 |

## 02 · 模块地图

| 文档 | 状态 | 一句话摘要 |
|---|---|---|
| [TOOLS_MAP.md](02_模块地图/TOOLS_MAP.md) | 当前状态 | 如实盘点少量开发脚本，并标明多数仍面向 V1、需先核实入口。 |
| [GODOT_MAP.md](02_模块地图/GODOT_MAP.md) | 骨架 / 未验证 | 说明 Godot 目录仅为集成骨架，不代表已有可运行客户端。 |
| [SDK_MAP.md](02_模块地图/SDK_MAP.md) | 骨架 / 未验证 | 说明 SDK 的现有边界、历史残留和未验证的独立分发状态。 |
| [WORKBENCH_ARCH.md](02_模块地图/WORKBENCH_ARCH.md) | 当前状态 | 简述独立 Markdown 工作台及它与 Flask V2 权威数据树的边界。 |

## 03 · 工程与报告

| 文档 | 状态 | 一句话摘要 |
|---|---|---|
| [BUILD.md](03_工程与报告/BUILD.md) | 当前权威 | 给出后端、可选前端和测试的实际构建/启动命令及产物边界。 |
| [TROUBLESHOOTING.md](03_工程与报告/TROUBLESHOOTING.md) | 当前权威 | 汇总 PowerShell 中文编码、旧运行时污染、重启、路由前缀、测试断言范围与 Windows `os.replace` 偶发占用。 |
| [ENGINEERING_STATUS_REPORT.md](03_工程与报告/ENGINEERING_STATUS_REPORT.md) | 当前状态 | 汇总 12A–12D、44 个 API、34 个 feature 和 694 passed（12-21 与 12-23 两次实测）的工程现状。 |
| [SYSTEM_AUDIT_REPORT.md](03_工程与报告/SYSTEM_AUDIT_REPORT.md) | 当前状态 | 记录只读审计的范围、已核实事实、限制、技术债，以及 §6 文档 vs 代码对照（已对齐/已修正/待人工确认）。 |

## 04 · 开发日记

| 文档/目录 | 状态 | 一句话摘要 |
|---|---|---|
| [2026-12-21.md](04_开发日记/2026-12-21.md) | 当前记录 | 记录 12A–12D、后期修复收尾、694 passed 验证结果及 12-22~12-23 文档收尾。 |
| [2026-12-20.md](04_开发日记/2026-12-20.md) | 历史日记 | 保留当日原始开发事实，不回写覆盖。 |
| [INDEX.md](04_开发日记/INDEX.md) | 历史索引 | 旧日记索引原样保留；最新记录以本文档入口为准。 |
| `04_开发日记/2026-08-31.md` 至 `2026-10-07.md` | 历史日记 | 逐日保留早期 V1/V2 迁移与开发过程，不用于判断当前行为。 |
| [_facts/facts_v1.md](04_开发日记/_facts/facts_v1.md) | 历史事实 | 保存 V1 阶段事实记录，仅作溯源。 |

## 原始素材与状态快照

| 路径 | 状态 | 说明 |
|---|---|---|
| `QYC_暗黑文/` | 原始创作素材 | 小说、人物、世界观与游戏化资料原样保留，不是代码架构权威。 |
| `_status/` | 受保护快照 | 保存历史状态快照；本次文档整理未修改。 |

## _legacy · 历史归档

> 归档采用移动而非删除。以下文档可能描述 V1、旧 HTML 前端、旧双数据树或尚未实施的设计，**新开发不要据此修改代码**。

| 文档 | 一句话摘要 |
|---|---|
| [PROJECT_MAP.md](_legacy/PROJECT_MAP.md) | 旧项目地图，含已失效的前端与目录描述。 |
| [PROJECT_OVERVIEW.md](_legacy/PROJECT_OVERVIEW.md) | V1 时代项目总览。 |
| [DOCS_INDEX.md](_legacy/DOCS_INDEX.md) | 已被本文件取代的旧文档索引。 |
| [DOCS_MAP.md](_legacy/DOCS_MAP.md) | 旧文档关系图。 |
| [ARCHITECTURE.md](_legacy/ARCHITECTURE.md) | 旧前端/早期架构说明。 |
| [ARCHITECTURE_GUIDE.md](_legacy/ARCHITECTURE_GUIDE.md) | 旧前端架构指南。 |
| [FRONTEND_MAP.md](_legacy/FRONTEND_MAP.md) | 旧 HTML 前端文件地图。 |
| [FRONTEND_FILES.md](_legacy/FRONTEND_FILES.md) | 旧 HTML 前端构件清单。 |
| [_NightRun_ErrorLog.md](_legacy/_NightRun_ErrorLog.md) | V1/V2 混跑时期的夜班报错记录。 |
| [ARCHITECTURE_EARLY.md](_legacy/ARCHITECTURE_EARLY.md) | 早期后端架构草图，已由 V2_ARCHITECTURE 取代。 |
| [WORLD_ENGINE_ARCHITECTURE.md](_legacy/WORLD_ENGINE_ARCHITECTURE.md) | 旧规则引擎与理念矩阵方案，非当前微内核总图。 |
| [DATA_MAP.md](_legacy/DATA_MAP.md) | 旧双数据树与数据文件地图。 |
| [building-ai-npc-hybrid-architecture.md](_legacy/building-ai-npc-hybrid-architecture.md) | AI NPC 混合架构理念稿，保留作设计背景。 |
| [NIGHT_BACKEND_REPORT.md](_legacy/NIGHT_BACKEND_REPORT.md) | 2026-11-03 夜班后端改动记录。 |
| [NIGHT_SHIFT_REPORT.md](_legacy/NIGHT_SHIFT_REPORT.md) | 历史前后端联动修复报告。 |
| [CHAT_E2E_FIX.md](_legacy/CHAT_E2E_FIX.md) | V1 chat_api 向 V2 路由迁移的阶段性修复记录。 |
| [UX问题诊断报告.md](_legacy/UX问题诊断报告.md) | 旧前端体验诊断，不描述当前验收面。 |
| [test_report_100.md](_legacy/test_report_100.md) | 100 项测试时期的历史报告，已被 694 passed 基线取代。 |
| [SDK_MANUAL_LEGACY.md](_legacy/SDK_MANUAL_LEGACY.md) | 旧 SDK 手册副本，当前 SDK 状态以 SDK_MAP 为准。 |
| [WORKBENCH_ARCH_DESIGN.md](_legacy/WORKBENCH_ARCH_DESIGN.md) | 工作台原始设计预案；当前状态看 02_模块地图/WORKBENCH_ARCH。 |
