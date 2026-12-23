# TROUBLESHOOTING · 当前问题排查

> 以 V2 现役链路为准。先确认路由、进程和数据目录，再判断模型或代码问题。

## 1. 快速定位顺序

1. 请求路径是否属于当前 API_CONTRACT。
2. 修改 Python 后是否重启 Flask。
3. 是否从正确目录、用正确 Python 环境启动。
4. `VB_V2_DATA_DIR` / `VB_WORLD_DIR` 是否指向预期目录。
5. 错误发生在 HTTP 层、pipeline stage、模型调用还是状态文件。
6. 用全新临时数据目录复现，排除旧运行时污染。
7. 最后运行限定 `backend/tests/` 的回归，不用归档测试或旧 tools 脚本替代。

## 2. PowerShell 5.1 发中文变成 `????`

**现象**：通过 `curl`/`curl.exe` 或旧 `Invoke-RestMethod` 直接传中文 JSON，服务端收到问号、乱码，或终端显示乱码。

**原因**：Windows PowerShell 5.1 的原生命令参数、控制台代码页和请求体编码可能不一致。打印正常不代表实际发出的 UTF-8 字节正确。

**处理**：

- Windows 下使用 `curl.exe`，避免误走 PowerShell 的 curl 别名。
- 中文请求体放入**无 BOM UTF-8** 临时 JSON 文件，再用 `--data-binary` 发送。
- 明确设置 `Content-Type: application/json; charset=utf-8`。
- 需要时设置 `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)` 和 `PYTHONUTF8=1`，但这不能替代正确的请求体文件编码。

示例（文件需由能明确控制 UTF-8 编码的编辑器/脚本生成）：

```powershell
curl.exe -X POST "http://127.0.0.1:5000/api/v2/chat" `
  -H "Content-Type: application/json; charset=utf-8" `
  --data-binary "@C:\path\to\utf8-chat.json"
```

不要把临时请求文件或真实模型密钥提交到仓库。

## 3. 旧运行时污染与“红烧肉死循环”

**现象**：模型或角色反复围绕同一旧主题（曾表现为“红烧肉”循环），换提示词也无效；旧计划、知识或事件不断被召回。

**优先怀疑**：旧 `events.jsonl`、`memories.json`、`plans.json`、`knowledge_edges.jsonl` 等状态在新规则下持续命中，而不是模型突然失去能力。

**排查**：

1. 保留原数据，不直接删除。
2. 启动隔离实例时使用全新临时 `VB_V2_DATA_DIR`，以相同输入和 `use_llm=false`/受控模型条件复现。
3. 对比新旧目录的近期事件、召回记忆、计划、知识和 interpretations。
4. 检查 chat 响应 `trace` 与 `meta_traces.jsonl`，找出反复命中的 stage。
5. 用 `features/events_maintenance/` 做事件完整性/污染检查；任何正式重置必须先备份并明确批准。

**不要**：把删除正式 runtime 当默认修复；也不要为了让测试通过而放宽到“任何回复都算成功”。

## 4. Flask 修改后不生效

**原因**：`backend/run.py` 当前使用 `debug=False`，没有热重载。部分配置 loader 也有进程内缓存。

**处理**：停止并重新启动 `python run.py`；同时确认没有第二个旧进程占用同一端口。修改环境变量后重开终端或在当前进程环境中重新设置。

## 5. 路由 404 或误用旧前缀

| 错误/旧写法 | 当前写法 |
|---|---|
| `/api/chat` | `/api/v2/chat` |
| `/api/group_chat` | 角色间对话使用 `/api/v2/char_chat`，不是旧群聊接口 |
| `/api/state` | `/api/v2/state` |
| `/api/world/start` | `/api/v2/world/start` |
| `/api/world/tick` | `/api/v2/world/tick` |
| `/api/world/autonomy/run` | `/api/v2/world/autonomy/run` |
| `/api/matrix/...` | 当前矩阵是 `/api/world/matrix/compose` 与 `/api/world/generate_from_matrix` |
| `/api/characters`、`/api/conversations` | 当前未注册，不要当作可用接口 |

未匹配的 `/api/*` 会返回 JSON 404。判断依据是 `routes/__init__.py` 和真实 `app.url_map`，不是路由文件是否存在。

## 6. 世界 start 后没有自动变化

当前 world_clock 路由**不启动后台线程**。`start` 更新运行状态，但推进需要显式 `tick` 或外部调用机制。检查：

- `POST /api/v2/world/tick` 的 `effective_minutes`、`scene`、`autonomy`。
- `GET /api/v2/world/state` 的 `scene`、`awake_chars`、`sleeping_chars`。
- autonomy 是否返回 `triggered=false` 和具体 reason；HTTP 200 不等于必然产生角色行动。

## 7. 私聊仍出现在历史里

这是当前设计：`channel=private` 仍写输入和 AI 事件，只跳过公开 co-presence 传播/char reply 扩散。应检查是否有其他角色公开响应，而不是检查事件是否为零。

调用方只传 `public` 或 `private`。当前实现没有对其它枚举值稳定地返回 400，不要利用非 public 字符串作为“第三种私聊模式”。

## 8. interpretations 与隔离目录不一致

`/api/v2/interpretations` 当前直接读取 `paths.V2_DATA_DIR/interpretations.jsonl`，不是从 orchestrator 实例的 `data_dir` 取路径。使用自定义 `VB_V2_DATA_DIR` 时，其它状态可能写到隔离目录，而该读取接口仍看默认目录。

排查时分别确认实际写入文件和 API 读取路径。文档只记录这一现状，不用“统一数据树”掩盖该端点例外。

## 9. 测试收集错误或归档测试失败

**正确入口**：

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

根目录全树 pytest 可能误收 `backend/_archived_v1/`，旧 tools 的 `check_project.ps1` 也指向旧测试路径。两者都不是当前标准回归。

**单文件运行的额外坑**：多数 `tests/*.py` 在模块顶部自行把仓库根和 `backend/` 插入 `sys.path`，而部分文件（如 `tests/test_v2_backend_features.py`）没有这段引导。因此单独运行这种文件会报 `ModuleNotFoundError: No module named 'paths'`，只能随整轮收集中其它文件的引导副作用一起通过。判断依据是“整轮 `python -m pytest tests/` 结果”，不要把单文件收集失败当成代码回归（是否补 `conftest.py` 统一引导，待人工确认）。

**测试会碰默认运行时目录**：多数用例用 `VB_V2_DATA_DIR`/`tmp_path` 隔离，但 2026-12-23 复核发现整轮回归仍刷新了 `backend/data/runtime/virtual_being_v2/` 中 `body_state.json`、`drives.json`、`plans.json`、`reflections.json`、`interpretations.jsonl`、`meta_traces.jsonl`、`knowledge_edges.jsonl`、`social_identity.json`、`user_lore.json`、`environment_sense.json` 的 mtime。跑全量测试前先备份该目录，不要把“跑过测试”当成数据未被触碰的证据。

## 10. 测试断言范围过宽

**反例**：

- 只要 HTTP 200 就认为自主行为成功。
- 只检查响应含 `reply`，不检查公开/私聊传播差异。
- 用 `len(items) > 0` 代替指定角色、事件、关系或状态变化。
- 用 `result is not None` 代替边界值和错误码。
- 为兼容污染数据而接受任意重复文本。

**改进**：固定临时目录和输入，断言精确字段、事件数、目标实体、文件路径、幂等和负向边界。范围过宽的断言会制造“测试通过但功能错误”的假象；过宽地收集测试则会制造另一组假失败。

## 11. 前端白屏或静态资源异常

- Flask 只服务 `frontend/dist`，没有构建时显示提示页。
- 在 `frontend/` 执行 `npm run build`，不要直接请求源码 `/src/main.jsx` 作为生产入口。
- API 404 不应被 SPA fallback 吞掉；若看到 HTML 而不是 JSON，先检查请求是否真以 `/api/` 开头。
- 后端 694 项测试不覆盖前端；前端问题需要单独 lint/build/E2E 证据。

## 12. 旧工具、SDK、Godot 报错

- `tools/` 现有 7 个 Python 脚本和 check_project.ps1 多数调用 V1，失败时先看 TOOLS_MAP，不要恢复旧路由来迎合脚本。
- Godot 当前请求 `/api/chat`，与 V2 不兼容；状态为骨架/未验证。
- SDK 是独立旧式引擎，不共享 V2 runtime；既有 wheel 不是当前集成验证。
- workbench 的 npm/Tauri 构建与 Flask 测试是独立链路，状态待核实。

## 13. 测试中途 `PermissionError: [WinError 5]`（`os.replace` 失败）

**现象**（2026-12-23 复核时实际出现过一次）：

```text
E   PermissionError: [WinError 5] 拒绝访问。:
  ...\pytest-of-<user>\pytest-254\...\v2_features\entities.json.tmp ->
  ...\pytest-of-<user>\pytest-254\...\v2_features\entities.json
entities\repository.py:55: PermissionError
693 passed, 1 error
```

**原因**：`entities/repository.py` 采用“写临时文件 + `os.replace` 原子替换”。Windows 上目标文件被杀软、搜索索引或未退出的 python 进程短暂持有句柄时，替换会失败。它发生在系统临时目录，属于环境性偶发，不是断言或业务逻辑失败。

**处理**：

1. 先重跑整轮 `python -m pytest tests/ -q -p no:cacheprovider`，确认是否稳定复现。
2. 检查是否有残留 python/pytest 进程占用临时目录；必要时清理 `%TEMP%\pytest-of-*`。
3. 把 `%TEMP%` 与仓库目录加入安全软件排除项。
4. **不要**为了让结果变绿而放宽断言或改成非原子写入。

判断标准：若重跑后仍固定在同一个测试点失败，才按代码问题排查持久化实现；只是偶发一次则记录环境噪声。
