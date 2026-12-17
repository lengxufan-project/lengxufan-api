"""user_lore 提取器（规则驱动，不调 LLM）。

从用户 message 识别"我认识XX""XX是我室友""我朋友XX也住这里"等，
输出 claim candidate 列表。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

from features.user_lore.config_loader import load_user_lore_config


_NAME_PATTERN = r"([\u4e00-\u9fa5A-Za-z0-9·]{2,12})"

_RELATION_KEYWORDS = (
    "哥哥", "姐姐", "弟弟", "妹妹",
    "朋友", "室友", "同学", "同事",
    "家人", "亲戚",
)


def _is_valid_name(name: str, cfg: Mapping[str, Any]) -> bool:
    """过滤无效名称：过短、过长、代词、数字串、常见虚词、带代词前缀。"""
    if not name or not name.strip():
        return False
    name = name.strip()
    min_len = cfg.get("name_min_length", 2)
    max_len = cfg.get("name_max_length", 10)
    if len(name) < min_len or len(name) > max_len:
        return False
    forbidden = set(cfg.get("forbidden_pronouns") or [])
    forbidden.update({
        "我们", "你们", "他们", "她们",
        "室友", "朋友", "同学", "同事",
        "也住", "也在", "也来", "也去",
    })
    if name in forbidden:
        return False
    # 名字不能以代词开头
    leading_pronouns = ("他", "她", "它", "他们", "她们", "我们", "你们")
    if name.startswith(leading_pronouns):
        return False
    # 全数字
    if name.replace("·", "").replace(" ", "").isdigit():
        return False
    return True


def _infer_entity_type(text: str, cfg: Mapping[str, Any]) -> str:
    """从消息里猜实体类型。"""
    hints = cfg.get("keywords", {}).get("entity_type_hints") or {}
    for keyword, etype in hints.items():
        if keyword in text:
            return str(etype)
    return str(cfg.get("keywords", {}).get("entity_type_default", "person"))


def _scan_for_names_near_relations(text: str, cfg: Mapping[str, Any]) -> List[tuple]:
    """扫描"我{relation}{name}也..."这种结构的扩展模式。

    返回 [(name, relation), ...]
    """
    results: List[tuple] = []
    # 匹配 "我{relation}{name}也/还..."
    pattern = re.compile(
        r"我(?:的)?\s*(" + "|".join(_RELATION_KEYWORDS) + r")\s*" + _NAME_PATTERN +
        r"(?:\s*(?:也|还|就|却|又|仍|继续|已经))"
    )
    for match in pattern.finditer(text):
        relation = match.group(1)
        name = match.group(2).strip()
        if _is_valid_name(name, cfg):
            results.append((name, relation))
    return results


def _scan_plain_name_after_relation(text: str, cfg: Mapping[str, Any]) -> List[tuple]:
    """扫描"我{relation}{name}"结构（不一定有也/还）。"""
    results: List[tuple] = []
    pattern = re.compile(
        r"我(?:的)?\s*(" + "|".join(_RELATION_KEYWORDS) + r")\s*" + _NAME_PATTERN
    )
    for match in pattern.finditer(text):
        relation = match.group(1)
        name = match.group(2).strip()
        if _is_valid_name(name, cfg):
            results.append((name, relation))
    return results


def _scan_relation_before_name_no_wo(text: str, cfg: Mapping[str, Any]) -> List[tuple]:
    """扫描"{relation}{name}也/还..."结构（不一定有"我"字）。"""
    results: List[tuple] = []
    pattern = re.compile(
        r"(" + "|".join(_RELATION_KEYWORDS) + r")\s*" + _NAME_PATTERN +
        r"(?:\s*(?:也|还|就|却|又|仍|继续|已经|住|在))"
    )
    for match in pattern.finditer(text):
        relation = match.group(1)
        name = match.group(2).strip()
        if _is_valid_name(name, cfg):
            results.append((name, relation))
    return results


def extract_claims(
    message: str,
    char_name: str = "",
    cfg: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """从用户 message 中提取 claim candidates。"""
    text = str(message or "")
    if not text.strip():
        return []
    config = cfg or load_user_lore_config()
    if not config.get("enabled", True):
        return []

    claims: List[Dict[str, Any]] = []
    seen_names: set = set()

    def _add(name: str, relation: str = "", details: Optional[List[str]] = None) -> None:
        if not name or name in seen_names:
            return
        if char_name and name == char_name:
            return
        if not _is_valid_name(name, config):
            return
        seen_names.add(name)
        entity_type = _infer_entity_type(text, config)
        claims.append({
            "claimed_name": name,
            "claimed_entity_type": entity_type,
            "claimed_relation_to_user": relation,
            "details": (details or [])[:5],
        })

    # 1. 模式: 我认识{name} / 我听说过{name} / 我知道{name}
    for match in re.finditer(
        r"(?:我|咱们)(?:们)?(?:认识|听说过|知道|见过|了解)\s*" + _NAME_PATTERN,
        text,
    ):
        name = match.group(1).strip()
        _add(name)

    # 2. 模式: {name}是我{relation}
    for match in re.finditer(
        _NAME_PATTERN + r"\s*(?:是|就是|正是)\s*我(?:的)?\s*(" + "|".join(_RELATION_KEYWORDS) + r")",
        text,
    ):
        name = match.group(1).strip()
        relation = match.group(2)
        _add(name, relation)

    # 3. 模式: 我和{name}{relation}
    for match in re.finditer(
        r"我\s*(?:和|跟|与)\s*" + _NAME_PATTERN + r"\s*(" + "|".join(_RELATION_KEYWORDS) + r")",
        text,
    ):
        name = match.group(1).strip()
        relation = match.group(2)
        _add(name, relation)

    # 4. 模式: {name}也住{detail} / {name}也在{detail}
    for match in re.finditer(
        _NAME_PATTERN + r"\s*(?:也|还)\s*(?:住|在|来过|去过)\s*([\u4e00-\u9fa5A-Za-z0-9·]{1,15})",
        text,
    ):
        name = match.group(1).strip()
        detail = match.group(2).strip()
        _add(name, details=[detail])

    # 5. 扩展模式: 我{relation}{name}也... (先调用扩展扫描)
    for name, relation in _scan_for_names_near_relations(text, config):
        _add(name, relation)

    # 6. 兜底模式: 我{relation}{name}（没有也/还的情况）
    for name, relation in _scan_plain_name_after_relation(text, config):
        _add(name, relation)

    # 7. 多名字句式: "我认识{name1}、{name2}、{name3}"
    for match in re.finditer(
        r"(?:我|咱们)(?:们)?(?:认识|听说过|知道)\s*" + _NAME_PATTERN + r"[、,，]\s*" + _NAME_PATTERN,
        text,
    ):
        _add(match.group(1).strip())
        _add(match.group(2).strip())

    # 8. "同学{name}也住..." 结构（关系词在名字前，不一定有"我"）
    for name, relation in _scan_relation_before_name_no_wo(text, config):
        _add(name, relation)

    return claims
