"""shadow_entities.simulation：影子角色模拟扮演 MVP（不劫持主聊天）。

硬约束：
- 不读 secrets / identity_core，只使用 public_attributes + shadow 公开属性
- 默认不调 LLM（依赖注入时才调）；无 LLM 时返回确定性保守短句
- 不自动写 events 或 entities，只返回纯文本回复 + notes
- 每次调用返回新的 trace/notes，供调用方决定是否使用
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional


_SECRET_LEAK_SIGNALS = [
    "密码", "secret", "密钥", "银行账户", "私房钱",
    "只有你知道", "我没告诉过别人", "别告诉别人",
]


def _build_soft_prompt(shadow: Mapping[str, Any], user_message: str) -> str:
    """构造给 LLM 的影子角色 prompt（保守措辞）。

    明确禁止编造：未提供的重大身份/秘密/权威角色秘密一律不许提。
    """
    name = str(shadow.get("name") or "某个人")
    attrs = shadow.get("public_attributes") or {}
    claimed_relations = attrs.get("claimed_relations") or []
    details = shadow.get("details") or []
    mentions = int(shadow.get("mention_count", 1))
    confidence = float(shadow.get("confidence", 0.0))

    parts: List[str] = [
        f"【角色身份】你是{name}。",
        f"【公开属性】这是你被提及的公开信息（可能不完整）：",
    ]
    if claimed_relations:
        parts.append(f"  - 声称的关系：{', '.join(str(r) for r in claimed_relations)}")
    if details:
        parts.append(f"  - 被提及的细节：{'; '.join(str(d) for d in details[:3])}")
    parts.append(
        f"  - 被提及 {mentions} 次，来源可信度约 {'较高' if confidence > 0.6 else '中等' if confidence > 0.3 else '较低'}。"
    )
    parts.append(
        "【铁律】"
        "你只能依据以上给定的公开属性和细节说话，禁止编造未提供的重大身份、秘密、关系。"
        "不得声称知道任何权威角色的秘密。"
        "不得引用不属于你的观点或话语。"
        "回复自然简短（1-3 句）。"
    )
    parts.append(f"【对方对你说】{user_message}")
    parts.append("【你的回应】")
    return "\n".join(parts)


def _fallback_reply(shadow: Mapping[str, Any], user_message: str) -> str:
    """无 LLM 时的确定性保守短句（不编造）。"""
    name = str(shadow.get("name") or "那个人")
    attrs = shadow.get("public_attributes") or {}
    claimed_relations = attrs.get("claimed_relations") or []
    if claimed_relations:
        rel = str(claimed_relations[0])
        return f"（{name}？……关于{rel}的事，你说得太模糊，我拿不准，不能随便接话。）"
    return f"（{name}？……这个人我听说过，但了解不多，不敢乱说。）"


def simulate_shadow_reply(
    *,
    shadow_id: str = "",
    name: str = "",
    user_message: str,
    data_dir: Optional[str] = None,
    store: Optional[Any] = None,
    llm_engine: Optional[Any] = None,
    extra_context: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """影子角色模拟回复。

    返回：
      {
        "reply": str（纯文本，1-3 句）,
        "source": "llm" | "fallback",
        "prompt": str,
        "trace": list[dict],
        "notes": list[str],   # 含"未使用 LLM" / "影子属性不完整" 等提示
        "contains_secrets": bool,  # 输出检测
      }
    """
    from features.shadow_entities.store import ShadowEntitiesStore
    store = store or ShadowEntitiesStore(data_dir=data_dir)

    shadow: Optional[Dict[str, Any]] = None
    if shadow_id:
        shadow = store.get_by_id(str(shadow_id))
    if shadow is None and name:
        shadow = store.get_by_name(str(name).strip())
    if shadow is None:
        return {
            "reply": f"（没找到影子实体 {shadow_id or name or ''}，无法模拟。）",
            "source": "fallback",
            "prompt": "",
            "trace": [{"stage": "simulate_shadow", "error": "shadow not found"}],
            "notes": [f"shadow {shadow_id or name or ''} not found"],
            "contains_secrets": False,
        }

    notes: List[str] = []
    trace: List[Dict[str, Any]] = [
        {"stage": "simulate_shadow", "shadow_id": shadow.get("shadow_id"), "name": shadow.get("name")}
    ]

    # 硬约束：不读 secrets / identity_core。shadow 实体 store 根本没有这两个字段，默认已满足。
    # 我们只读取 public_attributes / details / name / mention_count / confidence。
    prompt = _build_soft_prompt(shadow, user_message)
    trace.append({"stage": "prompt_built", "prompt_len": len(prompt)})

    # 调用 LLM（可选）
    reply_text: str = ""
    source = "fallback"
    if llm_engine is not None:
        try:
            # 优先看 engine 是否有 chat()
            if hasattr(llm_engine, "chat"):
                result = llm_engine.chat(prompt, system="")
                reply_text = str(result or "").strip()
            elif hasattr(llm_engine, "reply"):
                reply_text = str(llm_engine.reply(prompt, context=extra_context) or "").strip()
            else:
                # callable
                reply_text = str(llm_engine(prompt) or "").strip()
            if reply_text:
                source = "llm"
                trace.append({"stage": "llm_called", "engine_type": type(llm_engine).__name__})
            else:
                reply_text = ""
        except Exception as exc:
            notes.append(f"LLM 调用失败，回退保守短句: {exc}")
            trace.append({"stage": "llm_failed", "error": str(exc)[:120]})

    if not reply_text:
        reply_text = _fallback_reply(shadow, user_message)
        source = "fallback"
        notes.append("未使用 LLM，返回确定性保守短句")

    # 强制截断（不超过 3 句）
    sentences = re.split(r"(?<=[。！？!?])\s*", reply_text.strip())
    sentences = [s for s in sentences if s.strip()]
    if len(sentences) > 3:
        reply_text = "".join(sentences[:3])

    # 硬约束：输出检测 secrets 泄漏
    contains_secrets = any(sig in reply_text for sig in _SECRET_LEAK_SIGNALS)
    if contains_secrets:
        notes.append("检测到潜在 secrets 泄漏信号，建议审核后再注入")
        trace.append({"stage": "secret_check_hit"})

    # 影子属性完整性提示
    if int(shadow.get("mention_count", 0)) < 3:
        notes.append(f"影子提及数较少（{shadow.get('mention_count')} 次），回复可信度有限")

    return {
        "reply": reply_text,
        "source": source,
        "prompt": prompt,
        "trace": trace,
        "notes": notes,
        "contains_secrets": contains_secrets,
    }
