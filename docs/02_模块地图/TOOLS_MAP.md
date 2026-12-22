# TOOLS_MAP · 开发辅助脚本现状

> 扫描基准：2026-12-21。当前 `tools/` 只有 **7 个 Python 脚本 + 1 个 PowerShell 脚本**，不是旧文档所说的 18 个现役工具。

## 1. 总结

这些脚本主要形成于 V1 时期，仍调用 `/api/group_chat`、`/api/state`、`/api/conversations`、旧成就/开发端点，或读取 V1 ChromaDB。当前 Flask 未注册这些 V1 路由，因此它们**不能作为现行 V2 验收工具直接运行**。

当前权威回归方式是：

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

基线为 **694 passed**。

## 2. 当前文件清单

| 文件 | 原用途 | 当前状态 |
|---|---|---|
| `tools/backend-scripts/api_group_chat_verify.py` | 调用 `/api/group_chat` 验证旧群聊 | V1；目标路由未注册，不应用于当前验收 |
| `tools/backend-scripts/test_group_chat.py` | 旧群聊最小请求 | V1；目标路由未注册 |
| `tools/backend-scripts/verify_group_chat_live.py` | 旧群聊 live 请求 | V1；目标路由未注册 |
| `tools/backend-scripts/final_check.py` | 检查 `/api/state` 与 `/api/group_chat` | V1；两个目标均非当前 V2 契约 |
| `tools/backend-scripts/verify_chat_history.py` | 游客登录后检查 `/api/conversations` | 历史会话路由未注册；`/api/auth/guest` 仍是当前接口，但不能据此证明脚本可用 |
| `tools/backend-scripts/verify_new_endpoints.py` | 检查 `/api/achievements`、`/api/dev/stats` | V1；目标蓝图未注册 |
| `tools/backend-scripts/view_memory.py` | 读取 `paths.CHROMA_DIR` 的 `episodic_memories` | V1 ChromaDB 查看器；不是 V2 `memories.json` 的读取器 |
| `tools/checks/check_project.ps1` | 全树 py_compile、单个旧测试、旧 `/api/state` 冒烟 | 已过时；引用 `backend/tests/test_core_logic.py` 旧测试路径和未注册 API |

## 3. 为什么不能直接运行

- **路由失效**：V1 蓝图注册已注释，请求会得到未知 API 404。
- **测试入口失效**：`check_project.ps1` 指向的旧测试不在当前 `backend/tests/` 标准入口内。
- **数据模型不同**：ChromaDB episodic_memories 不等于 V2 四域记忆。
- **全树检查过宽**：递归编译会进入归档和虚拟环境等非目标目录，不能替代限定测试。
- **可能写正式状态**：在线脚本若经改造调用写接口，应先隔离 `VB_V2_DATA_DIR`，不能直接对开发正式世界反复发消息。

## 4. 当前该用什么

| 需求 | 当前入口 |
|---|---|
| 完整后端回归 | `backend/tests/` + 标准 pytest 命令 |
| API 字段与路径 | [API_CONTRACT.md](../01_架构与接口/API_CONTRACT.md) |
| V2 对话 | `POST /api/v2/chat`、`POST /api/v2/char_chat` |
| 状态读取 | `GET /api/v2/state`、`GET /api/v2/world/state` |
| 内心读取 | `GET /api/v2/interpretations` |
| 世界推进 | `/api/v2/world/start|stop|tick|autonomy/run` |
| 事件链维护 | `backend/features/events_maintenance/`，须显式路径注入和隔离验证 |

## 5. 若后续改造脚本

1. 先明确它是 V2 API 冒烟、离线单元工具还是数据维护工具。
2. 只使用 API_CONTRACT 中的已注册端点。
3. 默认使用临时数据目录和 `use_llm=false` 的可重复测试路径；真实模型测试单独标记。
4. 不把脚本打印的 HTTP 200 当作全部状态正确，必须核对响应和落盘变化。
5. 为脚本本身加入最小测试或固定 smoke 流程后，再把状态从“历史”改为“当前可用”。
