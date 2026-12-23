# ENGINEERING_STATUS_REPORT · 工程现状

> 代码/测试基准：2026-12-21；文档复核：2026-12-22。当前后端完整回归 **694 passed**。

## 1. 当前基线

| 维度 | 已核实状态 |
|---|---|
| 架构 | V2 四域（实体/认知/事件/记忆）+ runtime 编排 + 34 个 feature 目录 |
| 角色 | 8 个 AI 角色 + 用户第 9 人；307 室等共场配置 |
| API | 10 个业务蓝图、44 个 API；真实 url_map 共 47 条规则，另 3 条为应用/回退 |
| 对话 | 用户—角色、角色—角色；公开/私聊渠道；LLM 失败有确定性回复兜底 |
| 世界 | start/stop/tick/state、自主决策、醒睡边界；当前不启动后台线程 |
| 可观测性 | state、world/state、interpretations、chat trace、JSON/JSONL 状态 |
| 数据 | 默认统一为 `backend/data/runtime/virtual_being_v2/`；当前扫描 16 份运行时文件 |
| 配置 | 34 份根级 JSON + `character_life/` 10 份 JSON；角色提示词片段当前 3 份 |
| 测试 | `694 passed`：2026-12-21 基线 315.69s，2026-12-23 复核 337.34s；均从 `backend/` 限定 `tests/` 执行 |
| 前端 | React 源码/dist 存在，是可选外壳；前端 E2E 和本轮构建未验证 |
| SDK/Godot | 骨架/未验证；Godot 仍指向旧 `/api/chat` |
| workbench | 独立 Markdown 工作台；构建/smoke/Tauri 状态待核实 |

## 2. 12A–12D 完成情况

| 阶段 | 当前结果 |
|---|---|
| 12A | 世界时钟启动、停止、手动 tick、醒睡判断与边界事件；阶段回归 672 passed |
| 12B | world_autonomy 手动执行和 tick 后隔离触发；阶段回归 686 passed |
| 12C | char_chat 的 public/private；私聊写事件但跳过公开共场传播回复 |
| 12D | interpretations 读取 API，支持 entity_id、limit 默认 20/最大 200、按时间倒序 |
| 收尾 | 12C+12D 新增 8 项测试，合计 694；统一数据目录并整理排错与文档事实 |

当前闭环是“显式时间推进/自主决策 → 对话 → 状态与内心落盘 → API 观察”，不是已验证的无人值守长期运行服务。

## 3. 当前可用主链

1. `POST /api/v2/chat` 完成用户对话并返回回复、事件、场景和 trace。
2. `POST /api/v2/char_chat` 完成角色间公开或私聊。
3. `/api/v2/world/*` 控制时间与自主决策。
4. `/api/v2/state`、`/api/v2/entities`、`/api/v2/relations` 读取公开世界状态。
5. `/api/v2/interpretations` 读取角色主观解读。
6. `/api/export/*` 提供大纲、世界包和对话导出。
7. `/api/world/*`、导入、规则和矩阵接口提供世界档案及创作辅助能力。

V1 路由文件保留但未注册；旧 HTML、旧 24 容器和旧 `/api/chat` 不再是当前工程主线。

## 4. 技术债与明确限制

| 项目 | 当前限制 |
|---|---|
| 前端产品化 | 需要按 44 个 API 的当前契约完成最小产品路径与独立 E2E；不能沿用旧页面完成度 |
| 世界调度 | world_clock 无后台线程；长期自转需要明确外部调度/后台服务设计与运维验证 |
| 角色名单 | world_clock 路由仍有 8 人显式 ID 列表，新角色接入不能只改 JSON |
| 数据目录例外 | interpretations 直接读 `paths.V2_DATA_DIR`，与自定义 orchestrator data_dir 联调存在例外 |
| 跨文件一致性 | 多 JSON/JSONL 写入不是单一数据库事务，需要备份、完整性检查和故障恢复 SOP |
| 公网安全 | 认证、授权、用户数据隔离、路径写接口、并发、限流和密钥治理未完成生产验证 |
| 测试覆盖 | 694 项是后端证据，不覆盖前端、SDK、Godot、workbench 或真实公网环境 |
| 测试隔离 | 多数用例注入临时目录，但整轮回归仍会刷新默认 `virtual_being_v2/` 若干状态文件；跑测试前先备份 |
| 辅助脚本 | tools 多数仍调用 V1；不能作为当前回归入口 |
| SDK 打包 | setup.py 依赖的 sdk/README.md 当前缺失；历史产物不等于可重建 |
| Godot 集成 | 仍请求旧 API，未做当前 V2 联调 |
| 规模 | 8+1 人样本通过不代表大规模角色/长事件链性能已验证 |

## 5. 文档治理状态

- 当前权威入口已集中到根 README、docs/README、00 核心指南和 01 架构接口。
- 01 架构与接口新增 [FILE_INDEX.md](../01_架构与接口/FILE_INDEX.md)：按目录列出每个文件的一句话职责、所属层与现役/历史状态；新窗口只读文档即可定位修改入口。
- 11 份重复/过时文档移入 `docs/_legacy/`，未删除历史内容。
- 历史开发日记只新增 2026-12-21，不改旧文件。
- `docs/QYC_暗黑文/` 与 `docs/_status/` 未修改。
- SDK/Godot/workbench/tools 文档已改为真实状态，不再把设计稿当完成报告。
- 2026-12-23 文档收尾修正：`backend/matrix/`、`backend/relations/` 实为空占位包（仅 `__init__.py`），实现位于 services 与 runtime facades；已在 BACKEND_MAP 与 FILE_INDEX 更正。

## 6. 下一步优先级

1. **最小前端闭环**：角色、对话、公/私聊、世界控制、状态和内心观察。
2. **SOP**：初始化、备份、恢复、污染处置、发布、回滚与数据目录隔离。
3. **公网工程**：鉴权、授权、并发、运维和成本控制。
4. **创作闭环/博客**：用真实运行案例验证导出到创作的流程。
5. **外部集成与规模**：SDK/Godot 实际迁移验证，前端 E2E，长时与规模测试。

详细方向见 [99_即时叙事与开发方向.md](../00_核心指南/99_即时叙事与开发方向.md)。

## 7. 验证命令

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

2026-12-23 复核实测 **694 passed in 337.34s**。此前同一天的一轮曾出现 `693 passed, 1 error`（`entities/repository.py` 的 `os.replace` 抛 `PermissionError: [WinError 5]`，临时目录被占用），重跑即恢复 694；这是 Windows 环境噪声而非代码回归，详见 [TROUBLESHOOTING.md](TROUBLESHOOTING.md) §13。

本次文档整理未改代码、配置、测试或运行时数据，因此沿用同一代码基线的 694 passed 实测记录；后续任何代码变更都必须重新实测。
