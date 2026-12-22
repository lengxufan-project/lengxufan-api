# BUILD · 当前构建与启动说明

> 对齐 2026-12-21 工作区。本文只给当前可执行入口；未验证的 SDK、Godot、Tauri 不写成已走通构建。

## 1. 后端

### 安装与启动

```powershell
cd backend
pip install -r requirements.txt
python run.py
```

- 默认地址：`http://127.0.0.1:5000`。
- `PORT` 可修改端口。
- `app.run(..., debug=False)`，无热重载；Python 修改后需重启。
- `python run.py --cli` 只打印 V1 CLI 已废弃的提示并退出，不是另一套调试模式。
- 模型密钥通过环境配置提供，不要写入文档、JSON 世界状态或 Git。

### 数据目录

| 环境变量 | 用途 |
|---|---|
| `VB_V2_DATA_DIR` | 覆盖 orchestrator 的 V2 运行时数据目录 |
| `VB_WORLD_DIR` | 覆盖 Markdown 世界档案目录 |

默认数据目录是 `backend/data/runtime/virtual_being_v2/`，默认 world 是其下 `world/`。实验应使用全新临时目录；注意 `/api/v2/interpretations` 当前直接读取 `paths.V2_DATA_DIR`，自定义目录联调时需单独核对，详见 API_CONTRACT。

### 测试

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

2026-12-21 实测：**694 passed in 315.69s**。不要从仓库根目录无参数执行全树 pytest，以免误收 `_archived_v1` 历史测试。

## 2. 可选 React 前端

```powershell
cd frontend
npm install
npm run dev
```

生产构建与本地预览：

```powershell
cd frontend
npm run build
npm run preview
```

代码检查：

```powershell
cd frontend
npm run lint
```

Flask 只服务 `frontend/dist/`。没有 `dist/index.html` 时会返回“前端尚未构建”提示页，不会直接回退到源码 `index.html`。本次文档工作未重新执行 npm 安装、lint、build 或前端 E2E；这些状态不能由后端 694 项测试推导。

## 3. workbench

`workbench/package.json` 当前声明：

```powershell
cd workbench
npm install
npm run typecheck
npm run build
npm run smoke
```

`npm run dev` 和 `npm run preview` 也可用于 Vite 开发/预览。上述是可用脚本入口，不表示本次已执行并通过。

`workbench/src-tauri/` 需要额外 Rust/Tauri 工具链；本次未验证桌面构建。workbench 与 Flask 主应用分开构建、分开验收。

## 4. SDK 与 Godot

| 模块 | 当前状态 | 构建说明 |
|---|---|---|
| `sdk/` | 骨架 / 未验证 | 有历史 wheel/sdist，但 `setup.py` 读取的 `sdk/README.md` 当前缺失；不能宣称干净环境可重建 |
| `godot/` | 骨架 / 未验证 | 需 Godot 编辑器验证；`api_client.gd` 仍请求未注册的 `/api/chat`，尚不是当前 V2 客户端 |

不要因为存在 `dist/`、`.tscn` 或素材就把它们列为生产构建完成。

## 5. 当前发布前检查

1. 确认 Python 依赖安装到实际运行解释器。
2. 确认模型密钥只存在环境/安全配置中。
3. 确认运行时使用预期隔离目录，测试不污染正式数据。
4. 从 `backend/` 运行完整测试并记录真实结果。
5. 若发布前端，执行 lint/build，并单独做用户路径联调。
6. 核对 44 个 API 的实际注册与契约，不启用旧 V1 路由凑兼容。
7. 公网发布前另补认证授权、路径写接口治理、并发、备份、限流、HTTPS、监控和回滚；当前构建说明不等于公网就绪。

## 6. 本次文档任务的验证范围

已在此前代码基线上运行后端完整测试并得到 694 passed。本次后续操作只修改/移动 Markdown 文档，没有修改代码、配置、测试或运行时数据，也没有重复执行全量测试。
