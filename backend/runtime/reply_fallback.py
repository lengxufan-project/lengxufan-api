"""reply 兜底引擎 + 辅助函数 —— 从 orchestrator.py 拆出。"""
from __future__ import annotations

from typing import Any, Callable, Dict, Mapping, Optional


def default_reply_engine(context: Mapping[str, Any]) -> str:
    """无模型时的确定性兜底，只使用认知与记忆，不读取任何秘密。"""
    char_name = str((context.get("character") or {}).get("name") or "他")
    beliefs = list(context.get("beliefs") or [])
    memories = list(context.get("memories") or [])

    identity = next(
        (item for item in beliefs if item.get("predicate") == "identity_claim"),
        None,
    )
    if identity:
        confidence = float(identity.get("confidence", 0))
        value = identity.get("value", "")
        if confidence >= 0.6:
            return f"【{char_name}看了你一会儿】……{value}。好，我先这样记着。"
        return (
            f"【{char_name}没有立刻接话】……你说你是{value}。"
            "我听见了，但这不等于我信。"
        )

    if memories:
        content = str(memories[0].get("content") or "").replace("\n", " ")[:28]
        return f"【{char_name}的视线停了一下】……「{content}」这件事，我记着。"
    return f"【{char_name}看了你一眼】……嗯。"


def _normalize_identity_tags(tags: Any) -> Dict[str, int]:
    """把前端隐藏标签收敛为 0-10 的整数；非法值直接忽略，不污染实体。"""
    if not isinstance(tags, Mapping):
        return {}
    result: Dict[str, int] = {}
    for key in ("chaos", "law", "deception"):
        if key not in tags:
            continue
        try:
            value = int(tags.get(key))
        except (TypeError, ValueError):
            continue
        result[key] = max(0, min(10, value))
    return result


ReplyEngine = Callable[[Dict[str, Any]], str]
