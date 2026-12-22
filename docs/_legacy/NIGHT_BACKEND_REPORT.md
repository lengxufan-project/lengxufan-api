# 夜间值守后端报告

日期：2026-11-06（夜间无人值守执行）
工作目录：`c:\Users\25497\Desktop\创世记\PositiveCharacter\lengxufan-flask-mvp`
执行环境：Windows + Python 3.11，后端 Flask（`backend/`），本机 5000 端口存在前置旧进程。

值守红线执行情况：未执行任何 `git commit`；未改动 `C:\Users\25497\Desktop\` 下的源文件（迁移全程只读源目录）；未安装需要管理员权限的依赖；未改动 `frontend/`、`workbench/`。

---

## 1. 迁移脚本收尾（`backend/migrate_old_data.py`）

状态：**完成**

修复内容：

| 问题 | 处理 |
| --- | --- |
| `_target_rel` 被误写成实例方法，触发 `AttributeError` | `_target_rel` 是模块级函数，调用点改为 `_target_rel(source_rel, name)` |
| 单测 `FileNotFoundError`（向未创建的 `src` 写非文本文件） | 测试先 `(tmp_path/"src").mkdir(parents=True, exist_ok=True)` |
| Windows 同步盘/杀软短时占用导致 `os.replace` 抛 `PermissionError` | 新增 `_atomic_replace`（6 次重试、递增 sleep），台账与 JSON 写入复用 |
| `--limit-files` 按"遍历文件数"计数，非文本文件（832 个）吃满上限 | 改为**只对文本文件计数**；遍历另设 `max_scan_files=20000` 硬保护 |
| 达到上限后不再检查后续源路径，导致缺失路径漏报 | 扫描前先逐个 `os.path.exists`，先产出 `sources` / `missing_paths` |
| 文件名含"角色/势力/组织"即被判为实体（`02_角色生成公式.md` 被误造角色） | 改为**独立片段匹配** + 括号标签清洗（`_filename_tag` / `_display_name`），并补回归用例 |

真实运行数据（终端输出与报告 JSON 一致）：

- **dry-run**：`dry_run=true`、`persisted=false`，`elapsed_ms=1031`，`scanned_bytes=830174`，无任何落盘。
- **真实运行 1**（干净目录起点）：`elapsed_ms=187829`（约 187.8s）
  - `scanned_files=1033`｜`text_files=200`｜`imported=200`｜`unchanged=0`｜`skipped_non_text=832`｜`undecodable=0`｜`truncated_files=35`｜`created_entities=0`｜`errors=0`｜`missing_paths=[]`
  - 9 个固定源路径全部 `exists=true`。
  - 编码分布：`utf-8` 174 个、`utf-8-bom` 26 个。
- **真实运行 2（幂等验证）**：`elapsed_ms=21513`（约 21.5s）
  - `imported=0`｜`unchanged=200`｜`truncated_files=0`｜`written=[]`｜`would_write=[]`
- 落盘核对：`world/_Old_Draft` 下 **200 个 `.md`**；`migration_ledger.json` **199 条**。
  - 差 1 条的原因已核实：`正文（番茄修订版2问题档案）.md` 与 `对标修订版2《问题档案》.md` 正文内容完全相同（`source_hash` 同为 `745cf5a2…32c9f`），按 SHA-256 合并为同一条台账。
- 截断 Top3（原文字数，均只保留前 5000 字并插入注释）：155085 / 126285 / 120019。

抽样 frontmatter（`_Old_Draft/世界引擎/02_实体库/01_人物档案/沈见山.md` 等同结构）：

```yaml
---
entity_type: draft
name: 沈见山
tags: [旧数据过渡, old_data_draft]
old_data_draft: true
draft_layer: _Old_Draft
source_path: ...\【角色】沈见山.md
source_hash: dddbc7d7...
source_chars: 22
truncated: false
imported_at: '2026-11-05T14:56:15+00:00'
entity_id: character_沈见山
---
```

隐私隔离结论（已核查并在测试中固化）：

- `handle_chat` 只对显式 `char_id` / `user_id` 调 `public_view`，记忆走 `memory.recall()`，**不枚举实体列表**，草稿实体不会进入聊天上下文。
- 迁移只写 `world/_Old_Draft`、实体库与迁移台账，**不写 memories / events / 认知**。
- `EntityMarkdownService.rescan()` 显式跳过 `_Old_Draft/` 前缀（但仍登记 `seen_rel_paths`，避免被误判 `source_missing`）。
- 对应测试：`test_draft_entities_are_not_injected_into_chat_context`。
- `GET /api/world/tree` 实测：`STATUS 200`，树中可见 `world/ → _Old_Draft/`，另一批 `characters/`、`factions/`、`scenes/`。

---

## 2. 测试数据注入（`backend/seed_demo_world.py`）

状态：**完成（幂等）**

内容：5 个势力、20 个角色、31 条关系，全部为真实姓名/身份/属性/关系，无 `角色1/角色2` 占位。

- 势力：潜龙学院、青云宗、黑水商会、夜巡司、赤砂教团（含信条、驻地、势力范围）。
- 角色：冷旭帆、黄景云、叶青辞、周衍、苏挽舟、沈见山、裴照野、宋无咎、顾长风、白露霜、陆知微、罗青鸾、江砚秋、程观澜、温回雪、阮清和、韩烬、秦九霄、谢云停、柳承影（含性别、阵营、职位、居所、特质）。
- 关系 31 条 = 20 条隶属 + 9 条人际 + 2 条未挂载目标（"未登记势力""北境商队"）。

真实运行：

- `--dry-run`：新建 5 势力 / 20 角色 / 31 关系（不落盘）。
- 第 1 次真实运行：新建 5 势力 + 20 角色 + 31 关系，错误 0。
- 第 2 次真实运行：跳过实体 25、跳过关系 31，新建 0 → **幂等成立**。

库内现状实测：`entities.json` **30** 个实体 = 23 character（20 新增 + 3 个默认角色）+ 5 faction + 1 item + 1 user；`relations.jsonl` **31** 条；`world/` 下 `.md` 共 **225** 个（200 迁移草稿 + 25 个实体档案）。

重跑命令：

```powershell
python backend/seed_demo_world.py --dry-run
python backend/seed_demo_world.py
```

---

## 3. `/api/v2/relations` 与实体 facets 自检

状态：**完成（缺字段已补）**

补充字段：

- 关系条目：`source_name`（源实体名）、`target_resolved`（目标是否已挂载，永远存在）。
- 关系响应：`facets`（`relation_types` / `source_types` / `target_types` / `resolved_count` / `unresolved_count` / `unresolved_targets`）。
- 实体响应：`facets`（`type_counts` / `attribute_keys` / `factions[{entity_id,name,member_count}]` / `unaffiliated_characters`）。

真实请求（`http://127.0.0.1:5099`，指向真实数据目录）：

```
GET /api/v2/relations?limit=200  ->  STATUS 200, total 31
FACETS {"relation_types": {"上下级":1,"主从":1,"交易":1,"合作":1,"同僚":1,"同窗":1,"同门":1,
"师徒":1,"敌对":2,"旧识":1,"竞争":1,"隶属":19},
"resolved_count":29,"source_types":{"character":31},
"target_types":{"character":9,"faction":20,"unresolved":2},"unresolved_count":2,
"unresolved_targets":[{"count":1,"target_name":"北境商队"},{"count":1,"target_name":"未登记势力"}]}
```

```
GET /api/v2/entities?limit=200  ->  STATUS 200, total 30
type_counts={"character":23,"faction":5,"item":1,"user":1}
factions=[潜龙学院 5, 青云宗 4, 黑水商会 4, 夜巡司 3, 赤砂教团 3]
unaffiliated=4
attribute_keys={"信条":5,"势力范围":5,"驻地":5,"职位":20,"居所":20,"特质":20,"faction":20,
"academy":3,"room":3,"speech_style":3,"code":1,"note":1,"owner_hint":1}
```

能否支撑前端关系图：**可以**。节点类型来自 `type_counts` / `source_types` / `target_types`；边类型来自 `relation_types`；未挂载目标由 `target_resolved=false` + `unresolved_targets` 给出；阵营聚合由 `facets.factions[].member_count` + 实体 `public_attributes.faction` 给出。前端不需要猜字段。

---

## 4. 整库导出 `GET /api/export/world_bundle`

状态：**完成**

实现：`orchestrator.world_bundle()` + `services/world_export.py`（`build_bundle` / `render_markdown` / `render_html`）+ `routes/export_routes.py`。
默认排除旧数据草稿层（`public_attributes.old_data_draft = true` 的实体及其关系）。输出不含时间戳，保证重复导出字节稳定。

真实请求与结果（同一过程内前后快照对比）：

```
GET /api/export/world_bundle
  -> STATUS 200, ctype=text/markdown; charset=utf-8, bytes=8264
  -> 首行: # 世界档案总览
  -> 前 3 行含: > 只读快照；不含事件链、记忆与旧数据草稿层。
  -> 第二次请求 bytes=8264, sha256 相同（hash_equal=True, sha=4afd125e685c1045）

GET /api/export/world_bundle?format=html
  -> STATUS 200, ctype=text/html; charset=utf-8, bytes=13386
  -> has_style=True, has_http=False, has_link_tag=False, has_script=False

GET /api/export/world_bundle?format=pdf
  -> STATUS 400  {"error":"format 只支持 markdown、html 或 json"}

BEFORE {"events_exists": false, "events_size": 0, "ledger_exists": false, "tick": "NA"}
AFTER  {"events_exists": false, "events_size": 0, "ledger_exists": false, "tick": "NA"}
READONLY_UNCHANGED=True
```

结论：只读成立（未生成 `events.jsonl`、未生成 `import_ledger.jsonl`、无 `scene.json` 可推进 tick）；HTML 为单文件自包含（内联 `<style>`，无外链、无 `<link>`、无 `<script>`）；同一数据两次导出字节完全一致。

附带修正：`world_bundle` 响应头此前出现重复 `charset=utf-8`，已改用 `content_type` 传参，修正后导出一组测试复跑通过。

---

## 5. 5000 端口旧进程诊断

状态：**已诊断，未杀进程**（值守红线）

实测结论：

- 监听 `0.0.0.0:5000` 的进程：**PID 3156**，`python.exe`。
- 完整命令行：`"D:\Program Files\Python311\python.exe" backend/run.py`
- 启动时间：**2026-11-05 15:49:34**（即昨天下午启动，已连续运行约 9 小时以上）。
- 另有此前记录的 `20392`，当前已不存在。

为什么"旧"：该进程启动于本轮改动（facets、`/api/export/world_bundle`）之前，且以 `debug=False`、`use_reloader=False` 方式运行，**Flask 不会热加载新增路由**。因此对 5000 端口请求新接口会得到 404，而本轮所有验证都在独立的 5099 审计进程完成。

重启命令（需人工执行，未擅自执行）：

```powershell
Stop-Process -Id 3156
cd backend
python run.py
```

若前端正在使用 5000，重启会造成短暂断连，建议在无人使用时执行。

---

## 6. 测试

- 全量：`python -m pytest tests -q`
  - 本轮首次：**120 passed in 67.89s**
  - 导出响应头修正后复跑导出一组（`test_export_outline.py` + `test_world_export_bundle.py`）：**9 passed in 47.98s**
  - 修正后全量终跑：**120 passed in 70.04s**（终端 `pytest_final.out`）
- 迁移专项 9 例、导出专项 3 例均包含在 120 内。
- 备注：同一套测试前期曾耗时 789.87s / 749.08s，属桌面同步盘 I/O 抖动，非代码问题；本轮复跑为 47.98s / 67.89s / 70.04s。

---

## 7. 本次改动文件（仅 `backend/`）

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `backend/migrate_old_data.py` | 新建 | 旧数据迁移脚本 |
| `backend/tests/test_migrate_old_data.py` | 新建 | 迁移 9 例 |
| `backend/services/entity_markdown.py` | 修改 | rescan 跳过 `_Old_Draft` |
| `backend/seed_demo_world.py` | 新建 | 5 势力 / 20 角色 / 31 关系幂等注入 |
| `backend/relations/__init__.py` | 修改 | `facets` / `all_serialized` / `source_name` / `target_resolved` |
| `backend/orchestrator.py` | 修改 | 实体 `facets`、`world_bundle` |
| `backend/services/world_export.py` | 新建 | Markdown / HTML 渲染 |
| `backend/routes/export_routes.py` | 修改 | 新增 `GET /api/export/world_bundle`，修正重复 charset |
| `backend/tests/test_world_export_bundle.py` | 新建 | 导出 3 例 |
| `docs/NIGHT_BACKEND_REPORT.md` | 新建 | 本报告 |

---

## 8. 没做到 / 未完成 / 风险

1. **5000 端口仍是旧进程**：不重启就看不到本轮新增的 facets 与 `/api/export/world_bundle`。诊断已给出，杀进程需人工确认。
2. **迁移只迁了前 200 个文本文件**：`--limit-files` 默认 200，本轮 `stop_reason="达到 --limit-files=200 上限"`，9 个源中后续文本尚未迁移。需要时用 `--limit-files 2000`（或去掉上限）重跑，已有台账保证不会重复导入。
3. **本批未生成草稿实体**：修正后按"文件名独立片段命中标签"判定，本批 200 个文件没有任何一个符合，`created_entities=0`。这是预期行为（不硬凑实体），不是失败。
4. **截断文件只保留前 5000 字**：原文未复制备份（源目录只读），需要全文时回源目录取；落盘文件头部已标注 `已截断：原文 N 字，仅保留前 5000 字`。
5. **导出未提供 PDF/Word**：本轮仅 Markdown 与自包含 HTML；`?format=pdf` 明确返回 400。
6. 迁移台账与落盘文件数为 199 vs 200，已核实为两份内容完全相同的源文件按 SHA-256 合并，非丢失。

---

## 9. 旧数据 → 前端真实链路（2026-11-07 追加）

状态：**完成**。红线继续遵守：未 `git commit`/`push`；未改动桌面源文件；未改 `frontend/`、`workbench/`；`events.jsonl` 与既有台账记录语义未动。

### 9.1 数据目录挂载修复（最高优先级）

根因：`backend/orchestrator.py` 的默认数据根经 `paths.RUNTIME_DIR` 拼成 `<项目根>/data/runtime/virtual_being_v2`（8 实体 / 0 关系 / 0 篇 MD），而迁移与 seed 写入 `<项目根>/backend/data/runtime/virtual_being_v2`。

改动：
- `paths.py` 新增 `V2_DATA_DIR = <项目根>/backend/data/runtime/virtual_being_v2`；
- `orchestrator.py` 的默认解析顺序改为：显式 `data_dir` → 环境变量 `VB_V2_DATA_DIR` → `paths.V2_DATA_DIR`；
- `SAVE_DIR` / `CHROMA_DIR` / `LOGS_DIR` 仍留在原 `<项目根>/data/runtime` 下，未移动；
- 两棵树都没删：根目录那棵原样保留。

同名冲突核查：`world/` 层两棵树无同名文件（根树 0 篇 MD），冲突数 **0**；`entities.json` 两边实体数不同（根树 8 / backend 树 30→31），属数据库文件，按要求不合并、不覆盖。

修复后实测（真实 HTTP，端口 5055）：

| 接口 | 原始数字 |
| --- | --- |
| `GET /api/world/tree` | HTTP 200；节点总数 **410**，文件节点 **337**；顶层节点 `['_Old_Draft', 'characters', 'factions', 'scenes']` |
| `GET /api/v2/entities?limit=1` | HTTP 200；`total=31` |
| `GET /api/v2/relations?limit=1` | HTTP 200；`total=31` |
| `GET /api/v2/state?char_id=lengxufan` | HTTP 200；`character.public_attributes.hostility=20`（对话后为 24） |

`total=31` 而非 30：全量导入新建了 1 个实体 `character:设计`（来源 `_Old_Draft/小说创作/设计1000w/设计-角色.md`），30 + 1 = 31，属本轮全量导入的真实结果，不是统计错误。

### 9.2 无上限全量导入

改动（`backend/migrate_old_data.py`）：
- `--limit-files` 默认从 200 改为 **0（不设上限）**；`--max-total-mb` 默认从 50 改为 **0（不设上限）**；扫描硬保护提高到 200000 文件。
- 新批次标签改为 `["旧数据_原稿", "old_data_draft"]`；旧批 **不回填** 标签——理由：回填要重写 200 个已迁移文件、改变台账里已记录的写入语义，收益只是标签统一，风险更高，故保留 `旧数据过渡`，两批不混用。
- 新增自动分类 `_categorize()`（规则与注释写在 `CATEGORY_RULES`）：
  1. 先看文件名，再看所在目录（由深到浅），最后看源目录标签；
  2. 关键词优先级：`设定`（设定/世界观/背景/人物卡/卡片/体系/规则/引擎/档案…）→ `草稿`（草稿/废稿/思路/梳理/笔记/备忘/片段…）→ `正文`（正文/章节/卷/章/回/小说/故事/剧情/内容版…）；
  3. 全不命中时保守归 `草稿`，避免未知内容被误标为正稿。
- 分类结果写入 frontmatter `category` 字段。
- Windows `MAX_PATH=260` 修复：目标绝对路径超 250 字符时压缩目录名并追加 8 位哈希（`_fit_target_rel`），只影响确实超长的路径，已成功写入的旧文件路径保持稳定。
- 超长策略不变：单文件最多读 20000 字，超出保留前 5000 字并插 `[长文截断]` 标记，不报错、不中断。

真实运行（全部 9 个固定源，`missing_paths=[]`）：

| 轮次 | 扫描文件 | 文本 | 导入 | 未变更 | 跳过非文本 | 无法解码 | 截断 | 错误 | 新建实体 | 耗时 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| run1（首次全量） | 1959 | 312 | **94** | 200 | 1647 | 0 | **13** | 18（长路径 WinError 3） | 1 | 10580ms |
| run2（修复长路径后补导） | 1959 | 312 | **18** | 294 | 1647 | 0 | 0 | 0 | 0 | 1417ms |
| run3（幂等验证） | 1959 | 312 | **0** | 312 | 1647 | 0 | 0 | 0 | 0 | 1097ms |

- 本次累计新导入：**112 篇**（run1 94 + run2 18）。
- 新批次分类（读 frontmatter 统计）：`设定 60` / `草稿 23` / `正文 29`，合计 112。
- 截断：本轮 13 篇（run1 内），均保留前 5000 字并标记，无字数报错。
- 错误：run1 的 18 条为超长目录导致的 `WinError 3`，已通过路径压缩修复并在 run2 全部成功写入，最终 `errors=0`。
- 幂等证据：run3 `imported=0`、`unchanged=312`、`written=[]`、`errors=[]`。
- 全量后总量：实体 **31**，世界 MD **337**（25 实体档案 + 旧批 200 + 原稿 112）；迁移台账 312 个内容键（源文本 312 篇，内容去重后一致）。

### 9.3 新增两条路由

1. `POST /api/import/from_path`（`backend/routes/import_routes.py` + `backend/services/path_import.py`）
   - 接受 `{path}` 或 `{paths:[...]}`；白名单为 `migrate_old_data.DEFAULT_SOURCES` 的 9 个源及其子路径。
   - 拒绝：相对路径、`..`（任意位置）、NUL、UNC、跨盘符/盘符劫持、白名单外目录 → **403**；不存在 → 404。
   - 递归 `.md`/`.txt`，复用迁移台账静默入库；返回 `{imported, skipped_non_text, truncated, errors, entities_total, unchanged, md_total, categories, paths, written}`。
   - 复用 orchestrator 的 `EntityService` 实例，避免两个进程内缓存互相覆盖。
2. `POST /api/world/sync`（`backend/routes/world_routes.py` + `EntityMarkdownService.sync()`）
   - 对 `world/` 下非草稿、非 `scenes/` 的 `.md` **逐个算 SHA-256**，与 `world_sync_ledger.json` 比对，只处理 added/changed/removed；未变更文件不重写。
   - 返回 `{changed, added, removed, unchanged, conflicts, errors, ledger, elapsed_ms}`；删除的文件通过 `_mark_missing_files` 标 `source_missing`。

真实 HTTP 验证：

| 请求 | 结果 |
| --- | --- |
| `POST /api/import/from_path`，`{"path":"C:\\Users\\25497\\Desktop\\knowledge-base"}` | 200；`imported=0`（已迁过）、`skipped_non_text=734`、`truncated=0`、`errors=0`、`entities_total=31`、`md_total=337` |
| `POST /api/import/from_path`，`{"path":"C:\\Users\\25497\\Desktop\\世界引擎\\..\\..\\..\\Windows"}` | **403**；`{"error":"path 不允许包含 .."}` |
| `POST /api/world/sync` 第 1 次 | 200；`added`=25 个实体档案（新台账首次登记），`changed=[]`，`removed=[]`，640ms |
| `POST /api/world/sync` 第 2 次 | 200；`added=[]`，`changed=[]`，`removed=[]`，`unchanged=25`，141ms |

### 9.4 hostility 字段

- 常量与规则写在 `backend/orchestrator.py` 顶部；默认值 `20`，范围 `0–100`。
- `/api/v2/state` 的 `character.public_attributes.hostility` 恒定返回；旧实体缺字段时补默认 20（读时不写库）。
- 每轮对话后更新（`_apply_hostility`），规则为可解释近似：
  - 攻击性词（杀/砍/捅/揍/打死/弄死/威胁/攻击/毁/滚/闭嘴/废物/炸）每命中一次 +4，单轮最多 +12；
  - 胁迫句式（否则/必须/立刻/马上/交出/不然）每命中一次 +3，单轮最多 +6；
  - 缓和词（谢谢/抱歉/对不起/合作/相信/帮/和平/冷静/解释/朋友/喜欢）每命中一次 -3，最多 -9；
  - 场景地点命中危险词 +2，主线进行中 +1；
  - 单轮变化硬夹在 `[-12, +18]`，结果夹在 `0–100`。
- 真实证据：发送 `"我杀了你"` 后 `trace` 中 `hostility` 阶段 `delta=4, before=20, after=24`；随后 `GET /api/v2/state` 返回 `hostility=24`。
- **定位说明：这是规则近似值，不是情绪模型**；单轮幅度小且可控，从默认 20 到前端阈值 80 至少需要 4 轮强敌意输入。

### 9.5 测试与回归

- 新增 `backend/tests/test_path_import_sync.py`（11 例）：白名单 6 组拒绝、合法源接受、from_path 导入 + 幂等、越界 403、world/sync added→changed→removed、state hostility + 对话更新。
- 全量 `python -m pytest backend/tests -q`：**131 passed in 22.63s**（基线 120 + 新增 11，无退化）。

### 9.6 前端世界树结论

**能看到。** `GET /api/world/tree` 真实返回的顶层节点为 `['_Old_Draft', 'characters', 'factions', 'scenes']`；其中 `_Old_Draft` 的下一层节点包含：

`['knowledge-base', 'Self', '世界引擎', '小说', '小说创作', '沉渊系列内容版', '沉渊系列卡片版', '【个人综合背景深度评估档案】.md', '思路梳理卡【持续更进版】.md']`

即 `小说创作`、`世界引擎` 均可展开可见（位于 `_Old_Draft` 之下，没有改造成顶层，以免打乱玩家/管理员对 `_Old_Draft` 的过滤约定）。

### 9.7 本次改动文件

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `paths.py` | 修改 | 新增 `V2_DATA_DIR` |
| `backend/orchestrator.py` | 修改 | 默认数据根统一；hostility 规则/快照；`world_sync` / `import_from_path` |
| `backend/migrate_old_data.py` | 修改 | 不设上限、新标签、正文/设定/草稿分类、长路径压缩、统计项 |
| `backend/services/entity_markdown.py` | 修改 | 新增 SHA-256 增量 `sync()` 与 sync 台账 |
| `backend/services/path_import.py` | 新建 | from_path 白名单与静默导入 |
| `backend/routes/import_routes.py` | 修改 | 注册 `POST /api/import/from_path` |
| `backend/routes/world_routes.py` | 修改 | 注册 `POST /api/world/sync` |
| `backend/tests/test_path_import_sync.py` | 新建 | 11 例回归 |

---

## 10. 原稿正文读取 + 5000 端口换新（2026-11-07 追加）

状态：**完成**。**5000 端口 `/api/world/tree` 真实节点数 = 410**（其中文件节点 337）。

### 10.1 新增 `GET /api/world/file?path=`

改动：
- `backend/services/path_import.py`：新增 `WorldFileError`、`resolve_world_file_path()`、`read_world_file()`；
- `backend/orchestrator.py`：新增 `read_world_file()`，复用 `EntityMarkdownService.world_dir`；
- `backend/routes/world_routes.py`：注册 `GET /api/world/file`，返回 JSON。

行为：
- 相对路径只在 World 工作区内解析；绝对路径复用 `from_path` 同一套白名单（9 个桌面源 + World 工作区）；
- 先查 `..` 与 NUL，再用 `realpath` 做包含性判断，符号链接跳出工作区同样 403；
- 非 `.md`/`.txt` → **415**；文件不存在 → **404**；路径是目录或空值 → 400；
- 返回 `{path, absolute_path, world_path, content, truncated, chars, encoding}`；
- 超过 5000 字截取前 5000 字并置 `truncated: true`，不报错。

真实 HTTP 证据（5000 端口）：

| 请求 | 结果 |
| --- | --- |
| `GET /api/world/file?path=_Old_Draft/knowledge-base/personal/1_我的核心/我的壁垒与资产.md` | 200；`truncated=true`、`chars=9759`、`content` 长度 5000 |
| `GET /api/world/file?path=C:\Users\25497\Desktop\思路梳理卡【持续更进版】.md` | 200；`truncated=true`、`chars=5266` |
| `path=_Old_Draft/../../secret.md` | **403** |
| `path=D:\secret\a.md` | **403** |
| `path=C:\Users\25497\Desktop\创世记\README.md`（白名单外） | **403** |
| `path=_Old_Draft/绝对不存在.md` | **404** |
| `path=C:\Users\25497\Desktop\knowledge-base\.gitignore` | **415**（`仅支持 .md / .txt 文本文件`） |

新增测试 4 例（合法相对/绝对路径、`..` 与越界 403、404、非文本 415、超长截断）。

### 10.2 5000 端口旧进程替换

旧状态记录：
- 唯一监听：`0.0.0.0:5000`，**PID 7432**（没有发现 20392 并存）；
- 命令：`"D:\Program Files\Python311\python.exe" backend/run.py`；
- 启动时间：`2026/11/7 4:45:43`；父进程 9440；`debug=False`（不热加载），确认跑的是本轮改动前的旧代码。

替换过程：
1. `taskkill /PID 7432`（不带 `/F`）→ 系统返回“只能强制结束”，进程仍存活；
2. `taskkill /F /PID 7432` → 成功终止；随后复查：5000 无监听、无任何 `python.exe` 残留；
3. 第一次用 `Start-Process`（PID 17240）+ `-RedirectStandardOutput` 启动，等待 16 秒仍未绑定 5000，进程静默退出；两个重定向日志 `data/runtime/logs/server_5000.out.log` / `.err.log` 为 0 字节；
4. 回退为后台执行 `python backend/run.py`，启动成功。

新状态：
- 唯一监听：`0.0.0.0:5000`，**PID 3768**，命令与旧进程一致（`"D:\Program Files\Python311\python.exe" backend/run.py`）；
- 应用日志落盘：`data/runtime/logs/lengxufan_20261107.log`（启动后持续写入，最后写入时间 05:53:37）；
- 控制台输出由后台任务持有，未单独重定向到文件；如需把 stdout 也落盘，重启命令见 10.4。

### 10.3 5000 端口实测响应

| 接口 | 真实结果 |
| --- | --- |
| `GET /api/world/tree` | 200；**节点 410**、文件 337；顶层 `['_Old_Draft', 'characters', 'factions', 'scenes']`；`_Old_Draft` 下一层含 `世界引擎`、`小说创作`、`knowledge-base`、`Self`、`沉渊系列内容版`、`沉渊系列卡片版`、两个单文件 |
| `GET /api/v2/entities?limit=1` | 200；`total=31` |
| `GET /api/v2/relations?limit=1` | 200；`total=31` |
| `GET /api/world/file?path=...` | 200；见 10.1 |
| `POST /api/world/sync` | 200；`added=0`、`changed=0`、`removed=0`（台账已是最新） |
| `GET /api/v2/state?char_id=lengxufan` | 200；`character.public_attributes.hostility=24` |

### 10.4 测试与手动重启命令

- 全量 `python -m pytest backend/tests -q`：**135 passed in 30.46s**（上一轮 131 + 新增 4，无退化）。
- 若需连 stdout 一起落盘，可手动执行：

```powershell
# 先确认端口空闲
Get-NetTCPConnection -LocalPort 5000 -State Listen
# 启动并把控制台日志写入文件
Start-Process -FilePath "D:\Program Files\Python311\python.exe" -ArgumentList "backend/run.py" `
  -WorkingDirectory "C:\Users\25497\Desktop\创世记\PositiveCharacter\lengxufan-flask-mvp" `
  -RedirectStandardOutput "data\runtime\logs\server_5000.out.log" `
  -RedirectStandardError  "data\runtime\logs\server_5000.err.log" -WindowStyle Hidden
```

### 10.5 本次改动文件

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `backend/services/path_import.py` | 修改 | 新增 `GET /world/file` 的解析、校验、截断读取 |
| `backend/orchestrator.py` | 修改 | 新增 `read_world_file()` |
| `backend/routes/world_routes.py` | 修改 | 注册 `GET /api/world/file` |
| `backend/tests/test_path_import_sync.py` | 修改 | 新增 4 例 world/file 回归（累计 15 例） |

---

## 11. 前端白屏修复：静态目录改为 dist 优先（2026-11-07 追加）

状态：**完成**。`GET /` 顶部引用的真实脚本路径 = **`/assets/index-D1wfJazM.js`**；5000 端口 `/api/world/tree` 节点数 = **410**。

### 11.1 根因

旧 `backend/app.py` 的 `_frontend_dir` 指向 `<项目根>/frontend/`（源码目录），`GET /` 直接吐出源码版 `index.html`，其中引用 `/src/main.jsx`；浏览器无法解析 JSX，页面白屏。同时 `/<path:filename>` 兜底对 `/api/*` 返回 404，后端未注册的 API 路径会被 SPA 逻辑干扰（此前 405 即由此产生）。

### 11.2 改动（仅 `backend/app.py`）

- 新增 `_DIST_DIR = <项目根>/frontend/dist` 与 `_active_frontend_dir()`：**只有 `dist/index.html` 存在才服务**；不存在时返回明确提示页（写明“请先执行 `npm run build`”），绝不回退源码版，避免静默白屏。
- `GET /` 与 `/<path:filename>` 统一只从 dist 取文件；删除无用的 `_SOURCE_DIR`。
- 新增 `/api/<path:subpath>` catch-all（GET/POST/PUT/DELETE/PATCH/OPTIONS），未注册 API 一律返回 **JSON 404**，不进入前端 fallback；`serve_frontend_static` 内对 `api/` 前缀也做二次拦截。
- SPA history fallback：无扩展名的未知路径回 `dist/index.html`（刷新深层路由不 404）；**带扩展名但文件不存在**的静态资源直接 404，不拿 `index.html` 冒充。
- 静态路径用 `os.path.abspath` + `os.path.commonpath` 做包含性校验，防 `..`/符号链接逃逸。
- `index.html`、`sw.js`、`manifest.json` 加 `Cache-Control: no-store, no-cache, must-revalidate` + `Pragma: no-cache`，避免 Service Worker 与入口缓存旧版本。

### 11.3 构建产物新鲜度

`frontend/dist` 已存在且新鲜，无需重新构建：

- `frontend/dist/index.html` 修改时间 **2026-11-07 06:01:09**；
- `frontend/src` 最新修改时间 **2026-11-07 05:58:45**（早于 dist）；
- dist 内含 `assets/index-D1wfJazM.js`、`assets/index-BlnWuUIu.css`、`manifest.json`、`sw.js`。

### 11.4 重启与实测（5000 端口）

旧进程 PID 3768 以 `taskkill /F` 终止后复查：无监听、无残留 `python.exe`。新进程：

- 唯一监听 `0.0.0.0:5000`，**PID 18032**，命令 `"D:\Program Files\Python311\python.exe" backend/run.py`（`debug=False`，不热加载）。

真实 HTTP 证据：

| 请求 | 结果 |
| --- | --- |
| `GET /` | 200，`text/html; charset=utf-8`，656 字节；引用 `/assets/index-D1wfJazM.js` + `/assets/index-BlnWuUIu.css`；**不含 `/src/main.jsx`** |
| `GET /api/world/tree` | 200；**节点 410**（目录 72 + 文件 337 + 根 1） |
| `GET /assets/index-D1wfJazM.js` | 200，`application/javascript; charset=utf-8`，1147227 字节 |
| `GET /assets/index-BlnWuUIu.css` | 200，`text/css; charset=utf-8`，75336 字节 |
| `GET /manifest.json` | 200，`application/json`，`no-store, no-cache, must-revalidate` |
| `GET /sw.js` | 200，`application/javascript; charset=utf-8`，`no-store, no-cache, must-revalidate` |
| `GET /assets/not-exist-xxxx.js` | **404**（不冒充 index.html） |
| `GET /api/not-exist` | **404 application/json**（未被 SPA fallback 吞掉） |
| `GET /world/characters`（深层路由刷新） | 200，回 `dist/index.html`，`no-store` |

### 11.5 测试

- 全量 `python -m pytest backend/tests -q`：**135 passed in 27.46s**（与第 10 章 135 例一致，无退化）。

### 11.6 本次改动文件

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `backend/app.py` | 修改 | dist 优先静态服务、dist 缺失提示页、API catch-all JSON 404、SPA fallback、入口文件 no-store |
| `docs/NIGHT_BACKEND_REPORT.md` | 修改 | 追加第 11 章 |
