# SDK_MAP · Python SDK 骨架状态

> 状态：**独立旧式 SDK 骨架 / 当前 V2 集成未验证**。扫描基准：2026-12-21。

## 1. 当前结构

```text
sdk/
├─ setup.py
├─ setup.py.bak
├─ LICENSE
├─ lengxufan_engine/
│  ├─ __init__.py
│  ├─ engine.py
│  └─ adapter.py
├─ world_state.py
├─ event_bus.py
├─ dist/
│  ├─ lengxufan_engine-0.1.0-py3-none-any.whl
│  └─ lengxufan_engine-0.1.0.tar.gz
└─ lengxufan_engine.egg-info/
```

`dist/` 和 `egg-info/` 是既有构建产物，不证明当前源码可重新构建，也不证明产物包含 V2 微内核。

## 2. 当前实现边界

| 模块 | 实际职责 | 与当前后端的关系 |
|---|---|---|
| `lengxufan_engine/engine.py` | 从旧 `character.json` 构造人设提示，保存短期对话历史，提供一次性/流式聊天 | 不加载 V2 seed_entities、四域、features 或 runtime pipeline |
| `lengxufan_engine/adapter.py` | OpenAI 兼容 HTTP 模型调用 | 是模型适配，不是 Flask V2 API 客户端 |
| `world_state.py` | SDK 自带的轻量世界状态 | 不是当前 `scene.json` / world_clock 的实现 |
| `event_bus.py` | SDK 自带的发布订阅 | 不是当前事件哈希链 |
| `setup.py` | 包元数据与依赖声明 | 版本仍为 0.1.0，声明 `py_modules=world_state,event_bus` |

SDK 与 backend 是独立代码。后端 694 项测试不构成 SDK 测试证据。

## 3. 已核实的打包限制

- `setup.py` 的 `long_description` 会读取 `sdk/README.md`，但当前文件清单中**没有该文件**。
- 旧 SDK 手册副本已归档为 `docs/_legacy/SDK_MANUAL_LEGACY.md`，仅供历史参考，不代表打包问题已修复。
- 既有 wheel/sdist 存在，只能证明有历史产物，不能替代干净环境 rebuild/install/导入/对话验证。
- 依赖声明含 Flask、chromadb、requests，属于现有 SDK 元数据；不能据此推断 V2 后端需要被打进 SDK。

## 4. 不能宣称的能力

- 不能宣称 SDK 暴露当前 44 个后端 API。
- 不能宣称 SDK 共享当前实体、认知、事件、记忆持久化。
- 不能宣称 SDK 支持 12A–12D、8 人世界、公开/私聊或 interpretations。
- 不能宣称 wheel 已在干净环境安装并通过当前 V2 回归。
- 不能把 `character.json` 旧流程写回当前 ADD_NEW_CHARACTER 权威步骤。

## 5. 后续可选方向

| 方向 | 必须验证的内容 |
|---|---|
| 保留独立轻量 SDK | 明确与 V2 的差异，补齐当前包文档、重建、安装和自有测试 |
| 做 V2 HTTP 客户端 SDK | 以 API_CONTRACT 为准，覆盖 auth/chat/state/world/export，不复制后端状态机 |
| 做嵌入式 V2 Python SDK | 复用 runtime/factory 与四域，解决包边界、配置、数据目录和依赖，不是简单搬 Engine 类 |

在完成其中一条并实测前，SDK 状态保持“骨架 / 未验证”。本次未修改、构建或安装 SDK。
