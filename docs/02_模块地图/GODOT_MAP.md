# GODOT_MAP · Godot 骨架状态

> 状态：**骨架 / 未验证，且当前网络脚本仍指向已废弃 V1 API**。扫描基准：2026-12-21。

## 1. 当前文件

```text
godot/
├─ project.godot
├─ scenes/
│  ├─ Room.tscn
│  ├─ Room.tscn.bak             历史备份，不是当前入口
│  └─ Room.tscn*.tmp            编辑器临时文件，不是当前入口
├─ scripts/
│  ├─ room.gd                   房间交互主控
│  ├─ api_client.gd             HTTPRequest 客户端
│  └─ character.gd              角色/表情显示逻辑
└─ assets/
   ├─ scenes/307_room_night.png
   └─ characters/lengxufan_01.jpg ... lengxufan_06.jpg
```

`.import` 与 `.uid` 是 Godot 生成/辅助文件；`.bak`、`.tmp` 不应被当成额外现役场景。

## 2. 关键不兼容点

`godot/scripts/api_client.gd` 当前明确请求：

```text
POST http://127.0.0.1:5000/api/chat
```

该 V1 路由当前未注册。现行后端用户对话入口是：

```text
POST /api/v2/chat
```

且 V2 响应包含 `reply`、`events`、`scene`、`trace` 等字段。只替换 URL 也不能证明房间状态、角色切换、错误处理和响应解析均已适配，需要完整联调。

## 3. 当前可与不可宣称的能力

| 项目 | 当前判断 |
|---|---|
| Godot 项目与单场景文件存在 | 已核实 |
| 307 室背景与冷旭帆立绘素材存在 | 已核实 |
| 房间、角色和 HTTP 脚本存在 | 已核实 |
| 已连接当前 V2 后端 | 否；脚本仍是 `/api/chat` |
| 已覆盖 8 个 AI 角色和公开/私聊 | 未见证据 |
| 已接入世界 tick、自主决策和内心读取 | 未见证据 |
| 已在 Godot 编辑器运行并通过测试 | **未验证** |
| 可发布客户端 | 不能据此宣称 |

## 4. 后续接入顺序

1. 在 Godot 编辑器打开项目，先确认场景和脚本本身可运行。
2. 将 API 客户端迁移到 `/api/v2/chat`，按当前契约解析响应和错误。
3. 明确角色 ID 选择、session/thread 和场景位置的外部输入。
4. 再接入 `/api/v2/world/state`、tick、自主决策与 interpretations，不在客户端自行推算权威状态。
5. 用隔离后端数据目录完成一次真实联调后，才能把“未验证”改为“已验证骨架”。
6. 8 人、公/私聊和导出属于后续产品能力，不应从素材数量推断完成。

本次工作只更新文档，未安装/启动 Godot，未修改任何 `.gd`、`.tscn` 或资源文件。
