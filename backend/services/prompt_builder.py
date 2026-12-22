"""v2 Prompt 组装（模板外置版）。

签名保持：
    build_v2_system_prompt(context: Mapping[str, Any]) -> str
    resolve_capability_tier(public_attributes: Mapping[str, Any]) -> str

实现：
- 读 paths.PROMPTS_DIR 下的 v2_system.md 与 characters/<char>.md 模板；
- 模板缺失 / 损坏时回退到内置默认模板（dict 结构，保证不中断）；
- public_attributes 渲染成过滤后的"键：值"行，不再把 dict repr 直接塞进 prompt。

所有动态段落都在这里集中渲染，orchestrator 只负责传结构化的 scene。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Mapping

import paths
from events.mainline_rules import MAX_MAINLINE_TURNS

# 技术字段黑名单：不进 prompt（这些是内部 schema / 索引键，不是人设的一部分）。
_TECHNICAL_ATTR_KEYS = frozenset({
    "entity_id", "entity_type", "record_version", "created_at", "updated_at",
    "hostility", "declared_identity", "public_persona", "identity_tags",
})

# 允许进入 prompt 的角色专属 attrs 白名单（非技术字段一律允许进，但这几个优先置顶）。
_PREFERRED_ATTR_ORDER = (
    "age", "gender", "nickname", "faction", "role", "title",
    "speech_style", "appearance", "persona", "background",
)


# ---------- 能力档位配置 ----------

CAPABILITY_CONSTRAINTS: Dict[str, str] = {
    "genius": "[系统约束：你是天才，回答专业问题可以给出准确结论，但仍要克制。]",
    "ordinary": "[系统约束：你是普通人，专业问题只能给出常识性判断，不确定就说不确定。]",
    "struggling": "[系统约束：你是学渣，对医学等专业问题只能表达不确定，禁止给出诊断或结论。]",
}
DEFAULT_CAPABILITY_TIER = "ordinary"

CAPABILITY_ALIASES: Dict[str, str] = {
    "天才": "genius", "学霸": "genius",
    "普通人": "ordinary", "普通": "ordinary", "常人": "ordinary",
    "学渣": "struggling", "差生": "struggling", "学困生": "struggling",
}


def resolve_capability_tier(public_attributes: Mapping[str, Any]) -> str:
    """解析实体能力档位；缺失/未知返回默认档，不抛错。"""
    raw = str((public_attributes or {}).get("capability_tier") or "").strip().lower()
    if not raw:
        return DEFAULT_CAPABILITY_TIER
    resolved = CAPABILITY_ALIASES.get(raw, raw)
    return resolved if resolved in CAPABILITY_CONSTRAINTS else DEFAULT_CAPABILITY_TIER


# ---------- 模板加载（缺失回退） ----------

_BUILTIN_SYSTEM_TEMPLATE = (
    "你是{{CHAR_NAME}}，{{CHAR_GENDER}}。\n"
    "【角色片段】\n{{CHARACTER_FRAGMENT}}\n"
    "【表达层·通用倾向】\n{{EXPRESSION_LINE}}"
    "【场景】\n地点：{{SCENE_LOCATION}}\n叙事时间：{{SCENE_TIME}}{{SCENE_EXTRAS}}\n"
    "【在场者】{{PRESENT_LIST}}\n"
    "【对话对象】{{USER_NAME}}（公开身份）\n"
    "{{NINTH_PERSON_LINE}}"
    "【角色当前状态】\n- 敌意指数：{{HOSTILITY_DESC}}\n- 说话风格：{{SPEECH_STYLE}}\n"
    "【最近对话】\n{{RECENT_DIALOGUE}}\n"
    "【铁律】\n"
    "1. 你只能使用下面列出的公开档案、主观认知和记忆；personal/hidden 级别的秘密绝不可说出，team_known 级别的团队公开事实可自然提及但不会主动每轮重述。\n"
    "2. 对方自报的身份只是\"自称\"，除非另有证据，不得写成客观事实。\n"
    "3. 没有记忆依据的内容不要编造，不要在台词里引用 event_id / 记忆 ID / 档案键名。\n"
    "4. 以自然对白为主，动作描写可按角色风格自然出现且不强制每句；台词长度与语气跟随角色片段。\n"
    "{{CAPABILITY_LINE}}{{KNOWLEDGE_LINE}}{{NETWORK_LINE}}{{MAINLINE_LINE}}"
    "{{RELATIONSHIP_LINE}}{{BEHAVIOR_INTENT_LINE}}{{BODY_LINE}}{{CONTACT_LINE}}"
    "{{SUBJECTIVE_LINE}}{{REFLECTION_LINE}}{{META_TRACE_LINE}}{{NARRATIVE_IDENTITY_LINE}}{{GOAL_STACK_LINE}}"
    "{{USER_LORE_LINE}}{{PREFERENCE_LINE}}{{PLAN_LINE}}{{DRIVES_LINE}}{{PENDING_CONCERN_LINE}}"
    "【公开档案】\n{{PUBLIC_ATTRS}}\n"
    "【主观认知（你当前的信念）】\n{{BELIEFS}}\n"
    "【可用记忆（本轮召回）】\n{{MEMORIES}}\n"
)

_BUILTIN_CHARACTER_FRAGMENT: Dict[str, str] = {
    "lengxufan": (
        "## 说话风格\n- 台词短，单句不超过 15 字；少用感叹号，句尾常是顿号或半截停顿（\"……\"）。\n"
        "- 克制、冷；常先用目光 / 手势接住对方再开口。\n"
        "## 动作倾向\n- 动作细节偏多且精准，一轮最多一到两个小细节；不是每轮必须写。"
    ),
    "huangjingyun": (
        "## 说话风格\n- 松弛、口语化，偶尔带方言尾音（\"噻\"、\"咯\"），但不每句都加。\n"
        "- 台词较长，愿意解释，愿意接话；偶尔调侃一下。\n"
        "## 动作倾向\n- 动作偏放松：歪头、撑下巴、转笔；不写紧绷感动作。"
    ),
    "default": (
        "## 说话风格\n- 自然对白为主，不长不短。\n"
        "## 动作倾向\n- 动作描写按场景需要出现，不强制每轮；写的话最多一到两个小细节。"
    ),
}


def _load_text_template(path: str, builtin: str) -> str:
    if not path:
        return builtin
    if not os.path.isfile(path):
        return builtin
    try:
        text = open(path, "r", encoding="utf-8").read()
    except OSError:
        return builtin
    text = text.strip()
    return text if text else builtin


def _load_character_fragment(char_id: str) -> str:
    safe = str(char_id or "").strip().lower()
    if not safe:
        safe = "default"
    candidates = [safe, "default"]
    for name in candidates:
        path = os.path.join(paths.PROMPTS_DIR, "characters", f"{name}.md")
        if os.path.isfile(path):
            return _load_text_template(path, _BUILTIN_CHARACTER_FRAGMENT.get(name, _BUILTIN_CHARACTER_FRAGMENT["default"]))
    return _BUILTIN_CHARACTER_FRAGMENT["default"]


def _load_system_template() -> str:
    path = os.path.join(paths.PROMPTS_DIR, "v2_system.md")
    return _load_text_template(path, _BUILTIN_SYSTEM_TEMPLATE)


# ---------- public_attributes 格式化 ----------

def _format_public_attrs(attrs: Mapping[str, Any]) -> str:
    """过滤内部技术字段，按"键：可读值"逐行输出。

    - 技术字段（entity_id / hostility 等）直接跳过；
    - capability_tier 改为"能力档位：<人类可读>"；
    - 其他字段按 PREFERRED_ATTR_ORDER 优先置顶，其余按 key 字母序追加。
    """
    if not isinstance(attrs, Mapping) or not attrs:
        return "- （公开档案为空）"

    attrs = dict(attrs)
    lines: List[str] = []

    # capability_tier 置顶且人性化
    tier = attrs.pop("capability_tier", None)
    if tier:
        human = _CAPABILITY_HUMAN.get(str(tier).lower(), str(tier))
        lines.append(f"- 能力档位：{human}（系统约束按档位生效）")

    # speech_style 置顶（影响回复语气，prompt 里角色片段已提，但 attrs 里也应显式）
    speech = attrs.pop("speech_style", None)
    if speech:
        lines.append(f"- 说话风格：{_stringify_value(speech)}")

    # 过滤技术字段
    for key in _TECHNICAL_ATTR_KEYS:
        attrs.pop(key, None)

    # 优先字段按 PREFERRED_ATTR_ORDER 顺序输出
    for key in _PREFERRED_ATTR_ORDER:
        if key in attrs:
            lines.append(f"- {key}：{_stringify_value(attrs.pop(key))}")

    # 剩余字段按 key 字母序
    for key in sorted(attrs.keys()):
        lines.append(f"- {key}：{_stringify_value(attrs[key])}")

    return "\n".join(lines) if lines else "- （公开档案为空）"


_CAPABILITY_HUMAN = {
    "genius": "天才",
    "ordinary": "普通人",
    "struggling": "学渣",
}


def _stringify_value(value: Any) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, Mapping):
        # dict 扁平化成 k=v, k=v 形式（不嵌套 repr）
        return ", ".join(f"{k}={_stringify_value(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return "、".join(_stringify_value(v) for v in value)
    return str(value).strip()


# ---------- 主入口 ----------

def build_v2_system_prompt(context: Mapping[str, Any]) -> str:
    character = dict(context.get("character") or {})
    user = dict(context.get("user") or {})
    scene = dict(context.get("scene") or {})
    beliefs = list(context.get("beliefs") or [])
    memories = list(context.get("memories") or [])
    public_attrs = dict(character.get("public_attributes") or {})

    # 角色片段：按 char_id 从 PROMPTS_DIR/characters/<char>.md 加载
    char_entity_id = str(character.get("entity_id") or "")
    char_id = char_entity_id.split(":", 1)[1] if ":" in char_entity_id else char_entity_id
    fragment = _load_character_fragment(char_id)

    # 在场者
    present_lines: List[str] = []
    present = list(scene.get("present_entities") or [])
    for item in present:
        if isinstance(item, Mapping):
            name = str(item.get("name") or item.get("entity_id") or "").strip()
            if name:
                present_lines.append(name)
        elif item:
            present_lines.append(str(item))

    # hostility 描述（友好 / 中等 / 敌意 / 高危 四档）
    raw_hostility = public_attrs.get("hostility", 20)
    try:
        hostility_int = int(raw_hostility)
    except (TypeError, ValueError):
        hostility_int = 20
    if hostility_int <= 20:
        hostility_desc = f"{hostility_int}（友好）"
    elif hostility_int <= 50:
        hostility_desc = f"{hostility_int}（中等）"
    elif hostility_int <= 80:
        hostility_desc = f"{hostility_int}（敌意）"
    else:
        hostility_desc = f"{hostility_int}（高危）"

    # speech_style：来自 public_attrs.speech_style（空时"无显式标注，跟随角色片段"）
    speech_style = str(public_attrs.get("speech_style") or "").strip() or "无显式标注，跟随角色片段"

    # 最近对话段（由 orchestrator 注入，prompt_builder 只负责截断）
    recent_raw = context.get("recent_dialogue") or ""
    if isinstance(recent_raw, list):
        # list 由 orchestrator 直接拼成行的情况兜底
        recent_raw = "\n".join(str(line) for line in recent_raw)
    recent_dialogue = str(recent_raw or "").strip() or "_（无最近对话）_"

    # 场景额外（场景危险度 / 信息渠道）
    scene_extras: List[str] = []
    channels = [str(c) for c in (scene.get("info_channels") or []) if str(c).strip()]
    if channels:
        scene_extras.append(f"可获取信息：{', '.join(channels)}")
    scene_extras_text = ("\n" + "\n".join(f"- {l}" for l in scene_extras)) if scene_extras else ""

    # 能力档位约束语
    tier = resolve_capability_tier(public_attrs)
    capability_line = (CAPABILITY_CONSTRAINTS.get(tier, CAPABILITY_CONSTRAINTS[DEFAULT_CAPABILITY_TIER]) + "\n")

    # 可核实事实（命中本地常识）
    knowledge = str(context.get("knowledge_fact") or "").strip()
    knowledge_line = (f"【可核实事实】{knowledge}\n" if knowledge else "")

    # 知识网络（角色侧 visible knowledge edges，来源：听谁说 / 直接认识 / 被介绍）
    network_notes = list(context.get("network_notes") or [])
    network_line = _build_network_block(network_notes)

    # 用户提及·未证实（user_lore_notes）
    user_lore_notes = list(context.get("user_lore_notes") or [])
    user_lore_line = _build_user_lore_block(user_lore_notes)

    # 偏好（preferences_notes）
    preferences_notes = list(context.get("preferences_notes") or [])
    preference_line = _build_preference_block(preferences_notes)

    # 计划（plans_notes）
    plans_notes = list(context.get("plans_notes") or [])
    plan_line = _build_plan_block(plans_notes)

    # pending_concern（observer-only：char 自己注意到的、未说出口的关切）
    pending_concern_notes = list(context.get("pending_concern_notes") or [])
    pending_concern_line = _build_pending_concern_block(pending_concern_notes)

    # drives（四驱力内在状态：低阈值/高好奇时渲染；只影响语气，不能直接说）
    drives_notes = list(context.get("drives_notes") or [])
    drive_pressure = context.get("drive_pressure") or None
    drives_line = _build_drives_block(drives_notes, drive_pressure)

    # 社会身份/场合边界（social_identity：场合与身份优先于个人关系）
    social_identity_notes = list(context.get("social_identity_notes") or [])
    social_identity_line = _build_social_identity_block(social_identity_notes)

    # 角色缺席期间的主动行为（proactive_behavior：语义化，只渲染当前 char，无 action_id/数字）
    proactive_actions_notes = list(context.get("proactive_actions_notes") or [])
    proactive_actions_line = _build_proactive_block(proactive_actions_notes)

    # 环境感知（environment_sense：角色对当前场景的氛围感知，语义化，无精确温度/天气数字）
    environment_notes = str(context.get("environment_notes") or "")
    environment_line = _build_environment_block(environment_notes)

    # 道具/环境约束：无物品数据时明确禁止虚构具体道具
    prop_constraint = _build_prop_constraint(scene, context)

    # Phase 11A：用户第9人入场语义（仅当调用方在 context 注入 ninth_person_note 时渲染）
    ninth_note = str(context.get("ninth_person_note") or "").strip()
    ninth_line = (f"【第9人】{ninth_note}\n" if ninth_note else "")

    # 身体状态（body_state）
    body_notes = list(context.get("body_notes") or [])
    body_line = _build_body_block(body_notes)

    # 接触感受（contact_percepts，只给接触双方）
    contact_notes = list(context.get("contact_notes") or [])
    contact_line = _build_contact_block(contact_notes)

    # 关系阶段（relationship_stages）
    relationship_stage = context.get("relationship_stage")
    relationship_line = _build_relationship_block(relationship_stage)

    # 行为意图感知（behavior_intent）
    behavior_intent_notes = list(context.get("behavior_intent_notes") or [])
    behavior_intent_line = _build_behavior_intent_block(behavior_intent_notes)

    # 主观感受（subjective_interpretation）
    subjective_notes = list(context.get("subjective_notes") or [])
    subjective_line = _build_subjective_block(subjective_notes)

    # 反思（reflection）
    reflection_notes = list(context.get("reflection_notes") or [])
    reflection_line = _build_reflection_block(reflection_notes)

    # 元认知（meta_cognition）
    meta_trace_notes = list(context.get("meta_trace_notes") or [])
    meta_trace_line = _build_meta_trace_block(meta_trace_notes)
    narrative_identity = str(context.get("narrative_identity") or "")
    identity_line = _build_identity_block(narrative_identity)
    goal_stack_notes = list(context.get("goal_stack_notes") or [])
    goal_stack_line = _build_goal_stack_block(goal_stack_notes)

    # 主线目标
    mainline_line = _mainline_block(scene)

    # 认知
    belief_lines: List[str] = []
    for item in beliefs[:8]:
        belief_lines.append(
            f"- {item.get('value', '')}（置信度 {float(item.get('confidence', 0)):.0%}）"
        )
    beliefs_block = "\n".join(belief_lines) or "- 暂无明确认知"

    # 记忆
    memory_lines: List[str] = []
    for item in memories[:5]:
        content = str(item.get("content", ""))[:80].replace("\n", " ")
        if not content:
            continue
        memory_lines.append(f"- 「{content}」")
    memories_block = "\n".join(memory_lines) or "- 暂无可引用记忆"

    # public_attributes 格式化后走占位符注入，不再 dict str
    public_attrs_block = _format_public_attrs(public_attrs)

    # Part 2-2：expression_profile 渲染——动作倾向 / 台词长度 / 风格标签
    # orchestrator 已将 expression_profile 注入 context，直接读取即可
    expression_line = _build_character_expression(context)

    # 渲染（占位符式 {{VAR}}）
    template = _load_system_template()
    rendered = (
        template
        .replace("{{CHAR_NAME}}", str(character.get("name") or "角色"))
        .replace("{{CHAR_GENDER}}", str(character.get("gender") or "未知"))
        .replace("{{CHARACTER_FRAGMENT}}", fragment)
        .replace("{{SCENE_LOCATION}}", str(scene.get("location") or "未知地点"))
        .replace("{{SCENE_TIME}}", str(scene.get("narrative_time") or "未知时间"))
        .replace("{{SCENE_EXTRAS}}", scene_extras_text)
        .replace("{{PRESENT_LIST}}", "、".join(present_lines) if present_lines else "（只你一人）")
        .replace("{{USER_NAME}}", str(user.get("name") or "访客"))
        .replace("{{NINTH_PERSON_LINE}}", ninth_line)
        .replace("{{HOSTILITY_DESC}}", hostility_desc)
        .replace("{{SPEECH_STYLE}}", speech_style)
        .replace("{{RECENT_DIALOGUE}}", recent_dialogue)
        .replace("{{CAPABILITY_LINE}}", capability_line)
        .replace("{{KNOWLEDGE_LINE}}", knowledge_line)
        .replace("{{NETWORK_LINE}}", network_line)
        .replace("{{MAINLINE_LINE}}", mainline_line)
        .replace("{{USER_LORE_LINE}}", user_lore_line)
        .replace("{{PREFERENCE_LINE}}", preference_line)
        .replace("{{PLAN_LINE}}", plan_line)
        .replace("{{DRIVES_LINE}}", drives_line)
        .replace("{{SOCIAL_IDENTITY_LINE}}", social_identity_line)
        .replace("{{PENDING_CONCERN_LINE}}", pending_concern_line)
        .replace("{{PROACTIVE_ACTIONS_LINE}}", proactive_actions_line)
        .replace("{{ENVIRONMENT_LINE}}", environment_line)
        .replace("{{PROP_CONSTRAINT}}", prop_constraint)
        .replace("{{BODY_LINE}}", body_line)
        .replace("{{CONTACT_LINE}}", contact_line)
        .replace("{{RELATIONSHIP_LINE}}", relationship_line)
        .replace("{{BEHAVIOR_INTENT_LINE}}", behavior_intent_line)
        .replace("{{SUBJECTIVE_LINE}}", subjective_line)
        .replace("{{REFLECTION_LINE}}", reflection_line)
        .replace("{{META_TRACE_LINE}}", meta_trace_line)
        .replace("{{NARRATIVE_IDENTITY_LINE}}", identity_line)
        .replace("{{GOAL_STACK_LINE}}", goal_stack_line)
        .replace("{{PUBLIC_ATTRS}}", public_attrs_block)
        .replace("{{EXPRESSION_LINE}}", expression_line)
        .replace("{{BELIEFS}}", beliefs_block)
        .replace("{{MEMORIES}}", memories_block)
        # 兜底：把残余双花括号占位符清掉（模板里若有拼写错误不致 prompt 直接坏掉）
        .replace("{{", "").replace("}}", "")
    )
    # 10C-2 char-char：在 prompt 顶部明确标注「{{USER_NAME}} 此时是另一个角色，不是用户」，
    # 避免 target 角色把 speaker 当成用户（不得假设用户权限/档案/默认关系）。
    if str(context.get("speaker_type") or "") == "char":
        speaker_name = str(user.get("name") or "另一角色")
        notice = (
            f"【说话者身份提示】本轮与你对话的「{speaker_name}」是另一个角色，不是用户。"
            "请以角色之间的关系阶段、职业边界与场合规则回应；不得假设对方拥有用户权限或用户档案，"
            "也不得把对方当作你的默认对话用户。\n"
        )
        rendered = notice + rendered
    return rendered


def _confidence_label(conf: float) -> str:
    """把置信度数字映射成自然语言标签（不展示原始数字）。"""
    try:
        c = float(conf)
    except (TypeError, ValueError):
        return "半信半疑"
    if c >= 0.75:
        return "基本可信"
    elif c >= 0.45:
        return "半信半疑"
    else:
        return "略有耳闻"


def _speaker_label(speaker_entity_id: str) -> str:
    """把 speaker_entity_id 转换成自然标签。"""
    sid = str(speaker_entity_id or "").strip()
    if not sid:
        return "不知来源"
    if sid.startswith("user:"):
        return "用户"
    if sid.startswith("character:"):
        return "角色"
    if ":" in sid:
        return sid.split(":", 1)[-1]
    return sid


def _build_network_block(edges: List[Mapping[str, Any]]) -> str:
    """渲染【你目前知道的人/关系网络】段。

    只展示当前实体**可见**边（visibility + source 双重过滤由 store 保证），
    来源短句和置信度用自然语言标签（不展示原始 confidence 数字 / event_id / edge_id）。
    空 edges → 返回空字符串（不渲染该段）。
    """
    if not edges:
        return ""

    type_hints = {
        "knows": "认识",
        "heard_of": "听人提起过",
        "introduced_by": "被介绍认识",
        "recommended_to": "被推荐联系",
        "uncertain_claim": "隐约听过",
    }

    # 按 edge_type 分组，每组最多展示 4 条
    grouped: Dict[str, List[Mapping[str, Any]]] = {}
    for e in edges:
        et = str(e.get("edge_type") or "heard_of")
        grouped.setdefault(et, []).append(e)

    lines: List[str] = ["【你目前知道的人/关系网络】（未列出的不得假装认识；不得泄露他人秘密；不得编造未提供细节）"]
    for et, group in grouped.items():
        header = type_hints.get(et, f"[来源: {et}]")
        for e in group[:4]:
            target = str(e.get("target_name") or "")
            if not target:
                continue
            speaker = _speaker_label(str(e.get("speaker_entity_id") or ""))
            conf_tag = _confidence_label(float(e.get("confidence", 0.0)))
            line = f"- {header} {target}"
            if speaker != "不知来源":
                line += f"（来源：{speaker}说）"
            line += f" · {conf_tag}"
            # 若边带 quote（公开对话/转述的原文片段），一并语义化展示，
            # 让听者知道"具体听到了什么"。仅在 quote 非空时追加，不影响无 quote 的关系边。
            quote = str(e.get("quote") or "").strip()
            if quote:
                line += f"：{quote}"
            lines.append(line)
    lines.append("铁律：本段未列出的人/关系一律不得声称知晓；不得猜测他人的秘密或过往；不得编造本段未提供的细节。")
    return "\n".join(lines) + "\n"


def _build_user_lore_block(notes: List[Mapping[str, Any]]) -> str:
    """渲染【用户提及·未证实】段。

    明确：仅用户声称，不可当作客观事实；不可主动扩散/编造未提供细节。
    无 notes 时返回空字符串（不渲染该段）。
    """
    if not notes:
        return ""
    lines: List[str] = ["【用户提及·未证实】（以下仅为对方声称，未经核实，不可当作客观事实）"]
    for note in notes[:6]:
        name = str(note.get("claimed_name") or "").strip()
        if not name:
            continue
        relation = str(note.get("relation") or "").strip()
        status = str(note.get("status") or "draft")
        conf = float(note.get("confidence", 0.0))
        parts = [f"- {name}"]
        if relation:
            parts.append(f"（据称是用户的{relation}）")
        extra_tags = []
        if status == "provisional":
            extra_tags.append("初步共识")
        elif status == "draft":
            extra_tags.append(f"draft·提及{note.get('mention_count', 1)}次")
        if extra_tags:
            parts.append(f"[{'/'.join(extra_tags)}]")
        lines.append("".join(parts))
    lines.append("铁律：仅用户声称，不可当作客观事实，不可主动扩散/编造用户未提供的细节。")
    return "\n".join(lines) + "\n"


def _build_preference_block(preferences: List[Mapping[str, Any]]) -> str:
    """渲染【对话中提到的偏好】段。

    只渲染当前 char/user 相关且可见的偏好（owner/entity 隔离由 service 保证）。
    来源短句标注"来自对话记录/未证实"，不展示 event_id / confidence 数字。
    无偏好时返回空字符串（不渲染该段）。
    """
    if not preferences:
        return ""

    polarity_symbols = {
        "like": "喜欢",
        "dislike": "讨厌",
        "avoid": "不吃/避开",
    }

    lines: List[str] = ["【对方在对话中表达的偏好】（来自对话记录，仅供参考，不可当作确定事实）"]
    for pref in preferences[:8]:
        target = str(pref.get("target_name") or "").strip()
        if not target:
            continue
        polarity = str(pref.get("polarity") or "like")
        symbol = polarity_symbols.get(polarity, polarity)
        lines.append(f"- {symbol}：{target}")
    lines.append("铁律：不得凭空编造未列出的偏好；不得替对方做决定；不得把偏好当作确定事实。")
    return "\n".join(lines) + "\n"


def _build_plan_block(plans: List[Mapping[str, Any]]) -> str:
    """渲染【当前计划/约定】段。

    只渲染 active（proposed/confirmed）的相关计划。
    不展示 event_id / confidence / 内部 status 枚举名。
    无计划时返回空字符串（不渲染该段）。
    """
    if not plans:
        return ""

    status_labels = {
        "confirmed": "已确认",
        "proposed": "提议中",
    }

    lines: List[str] = ["【当前计划/约定】"]
    for plan in plans[:6]:
        goal = str(plan.get("goal") or "").strip()
        location = str(plan.get("location") or "").strip()
        time_text = str(plan.get("planned_time_text") or "").strip()
        status = str(plan.get("status") or "proposed")

        parts: List[str] = []
        if time_text:
            parts.append(time_text)
        if location:
            parts.append(f"在{location}")
        if goal:
            parts.append(goal)
        desc = " ".join(parts) if parts else "某件事"

        status_tag = status_labels.get(status, "提议中")
        lines.append(f"- {desc} [{status_tag}]")
    lines.append("铁律：不得凭空编造未列出的计划；不得替用户做决定（如擅自确认/取消）；只基于上述内容对话。")
    return "\n".join(lines) + "\n"


def _build_drives_block(
    notes: List[Mapping[str, Any]],
    drive_pressure: Optional[str] = None,
) -> str:
    """渲染【内在状态（你当前的驱动需求）】段。

    只渲染低阈值/高好奇的语义化描述；不含原始数字。
    若有 drive_pressure（最低且 < low_threshold 的 drive），作为首要需求提示。

    铁律：这些是你的内在状态，不得直接说出来，只影响你的语气和反应；
          不得把自己的需求强加给对方。
    """
    if not notes and drive_pressure is None:
        return ""

    # drive 中文名映射
    drive_cn = {
        "safety": "安全感",
        "connection": "联结感",
        "esteem": "被认可感",
        "curiosity": "好奇心",
    }

    lines: List[str] = ["【内在状态（你当前的驱动需求）】"]

    if drive_pressure:
        cn = drive_cn.get(str(drive_pressure), str(drive_pressure))
        lines.append(f"- 你现在最迫切的是满足{cn}")

    for note in notes[:5]:
        text = str(note.get("text") or "").strip()
        if text:
            lines.append(f"- {text}")

    lines.append("铁律：这些是你的内在状态，不得直接说出来，只影响你的语气和反应；不得把自己的需求强加给对方。")
    return "\n".join(lines) + "\n"


def _build_social_identity_block(notes: List[Mapping[str, Any]]) -> str:
    """渲染【场合与身份边界】段：语义化，无原始数字。"""
    if not notes:
        return ""
    lines = ["【场合与身份边界】"]
    for note in notes[:8]:
        text = str((note or {}).get("text") or "").strip()
        if text:
            lines.append(f"- {text}")
    if len(lines) == 1:
        return ""
    lines.append("铁律：场合与身份边界优先于个人关系；不得在公共场合做出不符合身份的行为。")
    return "\n".join(lines) + "\n"


def _build_pending_concern_block(notes: List[Mapping[str, Any]]) -> str:
    """渲染【你注意到对方的一些情况（尚未说出口）】段。

    observer-only：只有 observer 自己能看到；subject 不会调用此渲染。
    语义化文本：不展示 concern_id / 原始 ttl 数字。
    无 notes 时返回空字符串（不渲染）。

    铁律：只记录你自己的观察与想法，不得替对方决定或假设对方已知；
          不得直接要求对方行动。
    """
    if not notes:
        return ""

    lines: List[str] = ["【你注意到对方的一些情况（尚未说出口，对方可能不知道你注意到了）】"]
    for note in notes[:5]:
        text = str(note.get("text") or "").strip()
        if text:
            lines.append(f"- {text}")
    lines.append("铁律：这些只是你自己的观察，对方可能不知道；不得假设对方已知、不得替对方决定、不得直接要求对方行动。")
    return "\n".join(lines) + "\n"


def _build_proactive_block(notes: List[Mapping[str, Any]]) -> str:
    """渲染【对方不在的时候，你做了这些事】段：角色缺席期间的主动行为。

    只渲染当前 char 的 proactive actions；语义化，不出现 action_id / 原始 drive 数字。
    无 notes 时返回空字符串（占位符不渲染）。
    铁律：这些是你自己的经历，不是对方告诉你的；不得编造未列出的行动；不得假设对方知道你做了什么。
    """
    if not notes:
        return ""
    lines: List[str] = ["【对方不在的时候，你做了这些事】"]
    for note in notes[:5]:
        text = str((note or {}).get("text") or "").strip()
        if text:
            lines.append(f"- {text}")
    if len(lines) == 1:
        return ""
    lines.append("铁律：这些是你自己的经历，不是对方告诉你的；不得编造未列出的行动；不得假设对方知道你做了什么。")
    return "\n".join(lines) + "\n"


def _build_environment_block(notes: str) -> str:
    """渲染【环境感知（你所在场景的氛围）】段。

    notes 来自 environment_sense.render_environment_notes，语义化、无精确温度/天气数字。
    空 notes → 返回空字符串（不渲染该段）。
    铁律：只感知自己所在场景，不知道用户现实所在地实时天气；不得编造数值；不得当天气播报员。
    """
    text = str(notes or "").strip()
    if not text:
        return ""
    lines: List[str] = ["【环境感知（你所在场景的氛围）】", f"- {text}"]
    lines.append(
        "铁律：你只知道自己所在场景的环境氛围，不知道用户现实所在地的实时天气；"
        "不得编造精确温度/天气数值；不得把环境描述当作对方告知的信息；"
        "环境只影响你的语气与细节，不得变成天气播报员。"
    )
    return "\n".join(lines) + "\n"


def _mainline_block(scene: Mapping[str, Any]) -> str:
    status = str(scene.get("mainline_status") or "idle")
    if status != "active":
        return ""
    goal = str(scene.get("mainline_goal") or "当前任务").strip() or "当前任务"
    thread_id = str(scene.get("mainline_thread") or "main")
    turns = int(scene.get("mainline_turns") or 0)
    return (
        f"【当前主线】{goal}（线程 {thread_id}，已进行 {turns}/{MAX_MAINLINE_TURNS} 轮）。\n"
        "完成判据：用户明确说『到了 / 办完了 / 结束了 / 吃完了 / 算了 / 不去了』，"
        f"或本主线超过 {MAX_MAINLINE_TURNS} 轮，即视为完成。\n"
    )


# ---------- Part 2-2：expression_profile 渲染 ----------

_ACTION_DETAIL_LABELS = {
    "low": "动作描写按需出现，不强制每轮",
    "medium": "偶尔插入 1–2 个小动作",
    "high": "动作细节偏多且精准，一轮最多 1–2 个小细节",
}
_SPEECH_LENGTH_LABELS = {
    "short": "台词偏短，单句不超过 15 字，整体克制",
    "medium": "台词长度中等，自然对白",
    "long": "台词较长，愿意解释、愿意接话",
}


def _build_character_expression(context: Mapping[str, Any]) -> str:
    """从 context["expression_profile"] 渲染自然语言段落。

    orchestrator 已从 character_life 读取后注入；缺失时返回空字符串，不中断渲染链。
    """
    expr = context.get("expression_profile") if isinstance(context, Mapping) else None
    if not isinstance(expr, dict):
        return ""

    level = str(expr.get("action_detail_level") or "").strip().lower()
    length = str(expr.get("speech_length_tendency") or "").strip().lower()
    tags = expr.get("verbal_style_tags") or []
    patterns = expr.get("action_patterns") or []
    forbidden = expr.get("forbidden_patterns") or []

    if level not in _ACTION_DETAIL_LABELS:
        level = "low"
    if length not in _SPEECH_LENGTH_LABELS:
        length = "medium"
    if not isinstance(tags, list):
        tags = []
    if not isinstance(patterns, list):
        patterns = []
    if not isinstance(forbidden, list):
        forbidden = []

    lines: List[str] = []
    lines.append(f"- 动作倾向：{_ACTION_DETAIL_LABELS[level]}。")
    lines.append(f"- 台词长度：{_SPEECH_LENGTH_LABELS[length]}。")

    if tags:
        tag_str = "、".join(str(t).strip() for t in tags if str(t).strip())
        if tag_str:
            lines.append(f"- 风格标签：{tag_str}。")

    if patterns:
        pat_str = "、".join(str(p).strip() for p in patterns if str(p).strip())
        if pat_str:
            lines.append(f"- 常用动作：{pat_str}。")

    if forbidden:
        forb_str = "；".join(str(f).strip() for f in forbidden if str(f).strip())
        if forb_str:
            lines.append(f"- 禁止：{forb_str}。")

    return "\n".join(lines) + "\n"


def _build_relationship_block(relationship_stage: Mapping[str, Any]) -> str:
    """渲染【关系阶段】段。空或缺省返回空字符串（不渲染）。

    只展示语义化 label + attitude_hint + allowed/forbidden 行为边界，
    不展示 intimacy/trust 原始数字。
    """
    if not isinstance(relationship_stage, Mapping) or not relationship_stage:
        return ""
    label = str(relationship_stage.get("label") or relationship_stage.get("stage") or "").strip()
    if not label:
        return ""

    hint = str(relationship_stage.get("attitude_hint") or "").strip()
    allowed = list(relationship_stage.get("allowed_behaviors") or [])
    forbidden = list(relationship_stage.get("forbidden_behaviors") or [])

    lines: List[str] = [f"【你们的关系】（仅供参考，不得替对方做决定）"]
    lines.append(f"- 当前关系阶段：{label}")
    if hint:
        lines.append(f"- 相处态度：{hint}")

    behavior_labels = {
        "greet": "打招呼", "small_talk": "闲聊", "professional_contact": "职业接触",
        "gift": "送礼", "hand_hold": "牵手", "hug": "拥抱", "kiss": "亲吻",
        "confession": "表白", "proposal": "求婚", "marriage": "结婚", "sleep_together": "同眠",
    }

    if allowed:
        nice = [behavior_labels.get(b, b) for b in allowed]
        lines.append(f"- 可自然做：{'、'.join(nice)}")
    if forbidden:
        nice = [behavior_labels.get(b, b) for b in forbidden]
        lines.append(f"- 当前不宜：{'、'.join(nice)}")

    lines.append("铁律：以上是你对双方关系的感知边界，不得强加给对方，不得假设对方与你有相同想法。")
    return "\n".join(lines) + "\n"


def _build_subjective_block(subjective_notes: List[str]) -> str:
    """渲染【主观感受】段。"""
    if not subjective_notes:
        return ""
    safe = [str(n).strip() for n in subjective_notes if str(n).strip()]
    if not safe:
        return ""
    lines: List[str] = ["【你的主观感受】（从你的视角解读当下，可能有偏差）"]
    for n in safe[:5]:
        lines.append(f"- {n}")
    return "\n".join(lines) + "\n"


def _build_behavior_intent_block(behavior_intent_notes: List[str]) -> str:
    """渲染【行为意图感知】段（char 侧对 user 行为的解读）。"""
    if not behavior_intent_notes:
        return ""
    safe = [str(n).strip() for n in behavior_intent_notes if str(n).strip()]
    if not safe:
        return ""
    lines: List[str] = ["【你感知到对方的意图】（仅供你判断下一步如何回应，不得替对方做决定）"]
    for n in safe[:5]:
        lines.append(f"- {n}")
    return "\n".join(lines) + "\n"


def _build_reflection_block(reflection_notes: List[str]) -> str:
    """渲染【你的反思】段（高层归纳，可能有偏差）。"""
    if not reflection_notes:
        return ""
    safe = [str(n).strip() for n in reflection_notes if str(n).strip()]
    if not safe:
        return ""
    lines: List[str] = ["【你对过往对话的反思】（你自己的归纳，可能有偏差）"]
    for n in safe[:5]:
        lines.append(f"- {n}")
    return "\n".join(lines) + "\n"


def _build_meta_trace_block(meta_trace_notes: List[str]) -> str:
    """渲染【你的自发元认知】段（每轮自动生成的高层 trace，规则合成）。
    不展示 trace_id / 原始数字。"""
    if not meta_trace_notes:
        return ""
    safe = [str(n).strip() for n in meta_trace_notes if str(n).strip()]
    if not safe:
        return ""
    lines: List[str] = ["【你对自己状态的持续感知】（自动生成，仅供你参考）"]
    for n in safe[-5:]:  # 最新 5 条
        lines.append(f"- {n}")
    return "\n".join(lines) + "\n"


def _build_identity_block(narrative_identity: str) -> str:
    """渲染 narrative_identity — 明确告诉 LLM 这是持续认知，reply 不得与之核心价值矛盾。"""
    if not narrative_identity.strip():
        return ""
    return (
        "=== 这是你对自己的持续认知（reply 不得与其核心价值矛盾）===\n"
        f"{narrative_identity.strip()}\n"
    )


def _build_goal_stack_block(goal_stack_notes: List[str]) -> str:
    """渲染 active goals — 明确告诉 LLM 未列出的目标不得假装在做。"""
    if not goal_stack_notes:
        return ""
    safe = [str(n).strip() for n in goal_stack_notes if str(n).strip()]
    if not safe:
        return ""
    # 如果只有前缀（没有 items），也可以渲染前缀
    header = safe[0]
    items = safe[1:]
    lines = [header]
    for it in items[:5]:
        lines.append(it)
    lines.append("（未列出的目标不得假装在做）")
    return "\n".join(lines) + "\n"


def _build_body_block(body_notes: List[str]) -> str:
    """渲染【身体状态】段。空 notes 返回空字符串（不渲染）。

    body_notes 由 body_state.store.render_body_notes 生成——
    全部是语义化标签，不含任何原始数字（心率 72 → 心率正常）。
    """
    if not body_notes:
        return ""
    safe = [str(n).strip() for n in body_notes if str(n).strip()]
    if not safe:
        return ""
    lines: List[str] = ["【身体状态】（语义化描述，不含精确数值）"]
    for note in safe[:6]:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def _build_contact_block(contact_notes: List[str]) -> str:
    """渲染【接触感受】段。空 notes 返回空字符串（不渲染）。

    contact_notes 由 contact_percepts.store.render_contact_notes 生成——
    只描述"你自己"的触觉/感受，不含压力/温度数字。
    旁观者不会收到此段（外部调用方负责把旁观者过滤掉）。
    """
    if not contact_notes:
        return ""
    safe = [str(n).strip() for n in contact_notes if str(n).strip()]
    if not safe:
        return ""
    lines: List[str] = ["【接触感受】（以下是你自己的触觉/感受）"]
    for note in safe[:6]:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def _build_prop_constraint(scene: Mapping[str, Any], context: Mapping[str, Any]) -> str:
    """渲染道具/环境约束。

    orchestrator 已将 scene_props 注入 context（visible_items / forbidden_items / environment）；
    直接读取即可，不再反向 import events.scene_rules。
    """
    props = context.get("scene_props") if isinstance(context, Mapping) else None
    cfg_visible = list((props or {}).get("visible_items") or []) if isinstance(props, Mapping) else []
    cfg_forbidden = list((props or {}).get("forbidden_items") or []) if isinstance(props, Mapping) else []
    cfg_env = str((props or {}).get("environment") or "") if isinstance(props, Mapping) else ""

    # 2. 合并 scene / context 中的动态物品（item_lifecycle 等可能注入）
    dynamic_items: List[str] = []
    for key in ("present_items", "scene_items", "visible_items"):
        raw = scene.get(key) or context.get(key)
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, Mapping):
                    name = str(item.get("name") or item.get("entity_id") or "").strip()
                    if name:
                        dynamic_items.append(name)
                elif item:
                    dynamic_items.append(str(item))

    all_visible = list(cfg_visible)
    for name in dynamic_items:
        if name not in all_visible:
            all_visible.append(name)

    parts: List[str] = []
    if cfg_env:
        parts.append(f"环境：{cfg_env}")
    if all_visible:
        parts.append(f"场景中可见物品：{', '.join(all_visible)}")
    if cfg_forbidden:
        parts.append(f"严禁虚构：{', '.join(cfg_forbidden)}")

    if parts:
        # 保证铁律：不管有没有配置，都要显式声明"禁止虚构未列出的物品"
        parts.append("禁止虚构场景中未存在的具体道具（匕首、刻刀、病历、方向盘等跨场景物品），只基于在场者、公开档案和上述环境/物品描述对话。")
        return "道具约束：" + "；".join(parts)

    # 无任何配置 → 通用禁止虚构
    extra_wear = "；角色自己身上的穿戴、挂件、随身物品，除非在公开档案/记忆/角色片段里明确提到，否则不得虚构。"
    return extra_wear + "道具约束：禁止虚构场景中未存在的具体道具（匕首、书页、霜痕、刻刀、茶杯等），只基于在场者和公开档案对话。"
