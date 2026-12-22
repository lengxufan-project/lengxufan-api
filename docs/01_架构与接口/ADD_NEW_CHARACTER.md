# ADD_NEW_CHARACTER · 新增角色流程

> 当前流程以 `backend/config/`、runtime seed 和 V2 测试为准。旧 `backend/characters/roster.py`、`character.json` 和前端自动出现角色按钮的描述已归档。

## 1. 先确定角色 ID

使用稳定的小写 ASCII ID，例如 `new_character`：

- 实体 ID：`character:new_character`
- 生活卡：`backend/config/character_life/new_character.json`
- 角色提示词：`backend/config/prompts/characters/new_character.md`
- API 的 `char_id`：`new_character`

实体 ID、文件名、共场成员和关系配置必须使用同一 ID。角色显示名放在 JSON 的 `name`，不要用中文显示名代替内部 ID。

## 2. 添加 character_life 生活卡

新建 `backend/config/character_life/<char_id>.json`，至少按现有角色生活卡结构核对：

- `duties`、`schedule`、`goals`
- `resource_constraints`、`info_boundaries`
- `relationship_stage_defaults`
- `personality_type`、`dependency_level`
- `objective_triggers`、`subjective_impulses`
- `restraint_style`、`life_cost`、`cooldown_baseline`
- 可选 `preset` 与 `expression_profile`

加载器会先合并 `_presets.json` 中相应 preset 的 `expression_profile`，再用角色字段覆盖。专属文件缺失会回退 `default.json`，但新增角色不应把“能回退”当成“已完成人设”。

生活卡是只读配置，不写运行时状态，也不读取 secrets。

## 3. 加入 seed_entities.json

在 `backend/config/seed_entities.json` 数组中新增实体，字段与现有角色保持一致：

| 字段 | 要求 |
|---|---|
| `entity_id` | `character:<char_id>`，全局唯一 |
| `entity_type` | `character` |
| `name`、`gender` | 公开显示信息 |
| `identity_core` | 身份核心；不得出现在公开视图 |
| `secrets` | 仅放确需保密的内容，按现有分级格式 |
| `public_attributes` | 可进入公开档案和受控 prompt 的属性 |
| `metadata` | 来源等内部元数据 |

`seed_entities` 在 orchestrator 构建后的 `seed_defaults()` 中加载。使用**全新临时数据目录**验证首次 seed；已有运行时目录不会因为修改配置就自动重写成全新世界。

当前种子包含 8 个 AI、`user:demo` 和 `item:plastic_knife`。新增角色时应明确是在扩展这套 QYC 世界，还是另建独立种子/数据目录，避免把不同作品混进同一默认世界。

## 4. 添加角色提示词片段

新建 `backend/config/prompts/characters/<char_id>.md`，写该角色稳定的说话风格和动作倾向。

当前加载顺序：

1. `characters/<char_id>.md`
2. `characters/default.md`
3. 代码内置最小角色片段

当前目录实际只有 `default.md`、`lengxufan.md`、`huangjingyun.md`，其他 6 人依靠 default/内置回退。不要宣称已有 8 份独立提示词。

系统模板为 `backend/config/prompts/v2_system.md`。角色片段只负责人设表达，不应把运行时身体、记忆、关系或秘密硬编码进去。

## 5. 配置共场与场景

### 5.1 `co_presence.json`

把 `character:<char_id>` 加入需要公开传播的 `scene_members` 列表。当前配置了：

- `307室`
- `食堂`
- `图书馆`
- `操场`

8 个现有 AI 均在上述成员列表中。未加入列表的角色不会被该配置视为同场公开传播成员。

### 5.2 `scenes.json`

若新增角色只进入已有场景，核对地点资料即可；若新增地点，再补充场景定义。`scenes.json` 是静态地点资料，`co_presence.json` 的 `scene_members` 是公开同场成员，两者不能只改一个就假定所有传播语义都已更新。

## 6. 配置初始关系

编辑 `backend/config/qyc_initial_relations.json`：

1. 若属于曲像艺偶团队，把 `character:<char_id>` 加入 `team_members`。
2. 核对 `team_default` 是否适用于新角色。
3. 如需特殊软肋/亲密 pair，加入 `soft_pairs`。
4. 核对 `onboarding_user`，当前默认用户为 `user:demo`。

初始化顺序：特殊 soft pairs → 团队成员两两组合 → 用户入场 pair。当前 8 人世界是 C(8,2)=28 个团队 pair，加 8 个用户 pair；增加成员后组合数应按新成员列表重新计算，不要继续写死 28+8。

`qyc_seed` 只创建缺失 pair：**幂等、不覆盖已有运行时关系、不写 events.jsonl**。因此：

- 全新临时目录可验证完整初始关系。
- 已有目录再次 seed 只能补缺失 pair，不能用于测试“覆盖已有关系”。
- 若新角色不属于 QYC 团队，不要盲目加入这份配置，应为对应世界建立独立初始化策略。

## 7. 检查仍含角色名单的代码入口

`backend/routes/world_clock_routes.py` 当前有 `_ALL_CHAR_ENTITY_IDS` 的 8 人显式列表，用于构造醒睡判断所需的生活卡映射。新增角色若要进入同一世界时钟/醒睡体系，实际开发时必须同步处理该列表或改为配置驱动，并增加测试。

这意味着“只加 JSON 和 prompt”可以完成实体 seed，但**不保证新角色已完整进入所有世界时钟与自主行为路径**。还应检查自主候选、场景规则和相关测试中的显式角色名单。

## 8. 可选 Markdown 世界档案

实体 seed 不等于已经创建 Markdown 世界正文。若该角色还需要 Codex/世界树档案，通过当前实体/Markdown 服务或导入流程创建，并核对：

- `GET /api/v2/entities/<entity_id>/markdown`
- `GET /api/world/entity/<entity_id>`
- 文件位于当前 `VB_WORLD_DIR` 指向的世界目录

不要在另一棵旧 runtime 树手工放一份 MD 就认为服务可见。

## 9. 验证清单

### 9.1 静态检查

- [ ] 角色 ID 在生活卡、seed、prompt、共场和关系中一致。
- [ ] JSON 可解析，无重复 entity_id。
- [ ] public_attributes 不含秘密。
- [ ] 新地点同时核对 scenes 与 co_presence。
- [ ] world_clock 等显式名单已纳入实际开发改动范围。

### 9.2 隔离运行验证

1. 使用全新临时 `VB_V2_DATA_DIR` 构建 orchestrator。
2. 确认新角色实体已 seed，旧角色和用户仍存在。
3. 确认首次关系数符合新配置，再次 seed 不重复、不覆盖。
4. 用 `/api/v2/chat` 验证回复和角色 ID。
5. 用公开与私聊 `/api/v2/char_chat` 验证共场边界。
6. 用 `/api/v2/world/tick`、`state` 验证醒睡名单；需要时验证 autonomy。
7. 若建立 MD 档案，验证正文读取和世界树位置。

### 9.3 完整回归

```powershell
cd backend
python -m pytest tests/ -q -p no:cacheprovider
```

本次文档基线是 **694 passed**。真正新增角色和测试后，总数可能增加，必须以当次实测为准，不能机械保留 694。

## 10. 不再使用的旧流程

- 不创建 `backend/characters/<角色>/data/character.json`。
- 不修改 `backend/characters/roster.py`。
- 不依赖旧 `/api/characters` 或 `/api/chat`。
- 不把“前端按钮自动出现”作为接入完成证据。
- 不在正式 runtime 中反复删除文件来测试 seed。
