"""回复前一致性闸门（Consistency Gate）。

在 orchestrator.handle_chat() 里，reply 生成后、AI 事件写入前被调用，
检测 reply 是否与当前活跃信念 / 高显著记忆发生语义冲突。
冲突时返回 conservative_reply，让后续事件流里写入的是降级后的保守回复，
而不是已经泄露冲突的原始 reply。

本模块不调 LLM，只用确定性关键词规则 + 否定词对匹配，保证可解释、无外部依赖。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

# ---- 否定词模式 ----
# 用于判定 reply 中是否对某一信念值或记忆关键词做了明确否定。
_NEGATION_PATTERNS = (
    "不是", "没有", "没", "别", "不要", "绝非", "根本不是", "根本没",
    "早就", "才不是", "并非", "不像", "哪是", "可不是",
)


@dataclass
class GateResult:
    """闸门输出。"""
    passed: bool
    conflicts: List[Dict[str, Any]] = field(default_factory=list)
    conservative_reply: str = ""
    trace_entry: Dict[str, Any] = field(default_factory=dict)


def _clamp_confidence(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _keyword_tokens(text: str) -> set:
    """抽取中文单字 + 相邻双字 + 英数字组合作为匹配 token。"""
    normalized = re.sub(r"\s+", "", str(text or "").lower())
    chars = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", normalized)
    tokens = set(chars)
    tokens.update(a + b for a, b in zip(chars, chars[1:]))
    tokens.update(re.findall(r"[a-z0-9]{2,}", normalized))
    return tokens


def _negates(text: str, keyword: str) -> bool:
    """判断 text 中是否存在「否定词 + 关键词」语义组合。

    MVP 实现：
      - 精确子串匹配（否定词直接跟关键词）
      - 同句近似匹配（否定词在关键词之前，中间不超过 6 个字符，
        且关键词未被引号/括号包裹）
    两种模式任一命中即返回 True。
    """
    if not keyword or not text:
        return False
    lowered_text = str(text)
    # 模式 A：精确子串
    for neg in _NEGATION_PATTERNS:
        if neg + keyword in lowered_text:
            return True
    # 模式 B：近似位置匹配（否定词在关键词前 ≤ 6 字）
    kw_idx = lowered_text.find(keyword)
    if kw_idx < 0:
        return False
    window_start = max(0, kw_idx - 6)
    window = lowered_text[window_start:kw_idx]
    for neg in _NEGATION_PATTERNS:
        if neg in window:
            return True
    return False


class ConsistencyGate:
    def __init__(self, config: Optional[Mapping[str, Any]] = None):
        cfg = dict(config or {})
        gate_cfg = cfg.get("consistency_gate") if isinstance(cfg.get("consistency_gate"), Mapping) else cfg
        gate_cfg = dict(gate_cfg or {})

        self.enabled = bool(gate_cfg.get("enabled", True))
        self.belief_conflict_threshold = float(gate_cfg.get("belief_conflict_threshold", 0.65))
        self.salience_contradiction_threshold = float(
            gate_cfg.get("salience_contradiction_threshold", 0.7)
        )

    # ---- 入口 ----

    def check(
        self,
        reply: str,
        active_beliefs: List[Mapping[str, Any]],
        recalled_memories: List[Mapping[str, Any]],
        *,
        character_view: Optional[Mapping[str, Any]] = None,
    ) -> GateResult:
        """执行一致性校验。

        character_view 用于生成保守降级回复（speech_style 取极简角色短句）；
        不传入时保守回复退化到 identity_claim / "……" / 通用兜底。
        """
        reply = str(reply or "").strip()
        beliefs = list(active_beliefs or [])
        memories = list(recalled_memories or [])

        if not self.enabled or not reply:
            return GateResult(
                passed=True,
                trace_entry={"enabled": self.enabled, "passed": True, "reason": "gate_disabled_or_empty_reply"},
            )

        conflicts: List[Dict[str, Any]] = []

        # 1. 信念冲突：若 reply 否定 belief.value 的任一语义子串（完整值 / 后缀片段）
        for belief in beliefs:
            pred = str(belief.get("predicate") or "")
            value = str(belief.get("value") or "").strip()
            conf = _clamp_confidence(belief.get("confidence", 0))
            if not value or conf < 0.3:
                continue
            # 候选关键词：完整值 + 后缀片段（≥ 2 字），先长后短
            keyword_candidates = [value]
            for k in range(len(value) - 1, 1, -1):
                suffix = value[-k:]
                if suffix not in keyword_candidates:
                    keyword_candidates.append(suffix)
            negated_by = None
            for kw in keyword_candidates:
                if _negates(reply, kw):
                    negated_by = kw
                    break
            if negated_by:
                conflicts.append({
                    "belief_id": str(belief.get("belief_id") or pred),
                    "predicate": pred,
                    "value": value[:40],
                    "confidence": round(conf, 3),
                    "negated_by": negated_by[:20],
                    "reason": "reply_negates_belief",
                })

        # 2. 高显著记忆冲突：取所有 ≥ 2 字 token（长度稳定排序），被 reply 否定则记冲突
        for mem in memories:
            salience = _clamp_confidence(mem.get("salience", mem.get("importance", 0)))
            content = str(mem.get("content") or "").strip()
            if salience < self.salience_contradiction_threshold or not content:
                continue
            # 所有 ≥ 2 字 token（长度降序 → 字母序，稳定覆盖）
            raw_tokens = list(_keyword_tokens(content))
            candidates = sorted(
                (t for t in raw_tokens if len(t) >= 2),
                key=lambda t: (-len(t), t),
            ) + sorted(
                (t for t in raw_tokens if len(t) == 1),
            )[:3]
            for tok in candidates:
                if _negates(reply, tok):
                    conflicts.append({
                        "memory_id": str(mem.get("memory_id") or ""),
                        "salience": round(salience, 3),
                        "keyword": tok,
                        "reason": "reply_negates_high_salience_memory",
                    })
                    break  # 每条记忆只记一次冲突

        # 3. 冲突是否超过阈值
        threshold = self.belief_conflict_threshold
        total_signals = len(beliefs) + sum(
            1 for m in memories
            if _clamp_confidence(m.get("salience", m.get("importance", 0))) >= self.salience_contradiction_threshold
        )
        trigger = (
            total_signals > 0
            and len(conflicts) / max(1, total_signals) >= threshold
        ) or len(conflicts) >= 2

        if not trigger:
            return GateResult(
                passed=True,
                trace_entry={
                    "enabled": True,
                    "passed": True,
                    "conflict_count": len(conflicts),
                    "threshold": threshold,
                },
            )

        # 4. 生成保守回复：按 user 要求的优先级链
        conservative = self._build_conservative_reply(beliefs, character_view)
        trace_entry = {
            "enabled": True,
            "passed": False,
            "conflict_count": len(conflicts),
            "threshold": threshold,
            "conservative_triggered": True,
            "conservative_length": len(conservative),
            "conflict_summary": [c.get("reason") for c in conflicts[:3]],
        }
        return GateResult(
            passed=False,
            conflicts=conflicts,
            conservative_reply=conservative,
            trace_entry=trace_entry,
        )

    # ---- 保守回复生成（按优先级链） ----

    @staticmethod
    def _build_conservative_reply(
        beliefs: List[Mapping[str, Any]],
        character_view: Optional[Mapping[str, Any]] = None,
    ) -> str:
        """优先级：最高 confidence 的 identity_claim 值 → speech_style 极简短句 → '……' → 通用兜底。

        所有分支最终必须返回 str，严禁把 dict/list 当作 belief 的 value 直接拼接进去
        （否则会出现 JavaScript 版的 [object Object] 类似问题）。
        """
        conservative: Any = ""

        # Level 1: identity_claim，最高 confidence 的 value（强制 str 化）
        identity_claim: Optional[str] = None
        best_conf = -1.0
        for belief in beliefs:
            if str(belief.get("predicate") or "") != "identity_claim":
                continue
            conf = _clamp_confidence(belief.get("confidence", 0))
            raw_value = belief.get("value")
            # 强制 str，严禁拼接 dict/list
            if isinstance(raw_value, (dict, list)):
                value_text = str(raw_value.get("value", raw_value.get("name", ""))) if isinstance(raw_value, dict) else ""
            else:
                value_text = str(raw_value or "").strip()
            if conf > best_conf and value_text:
                best_conf = conf
                identity_claim = value_text
        if identity_claim and best_conf >= 0.5:
            conservative = f"……{identity_claim}。我先这样记着。"

        # Level 2: character.public_attributes.speech_style → 极简短句
        if not conservative and character_view:
            attrs = character_view.get("public_attributes") or {}
            style_keyword = str(attrs.get("speech_style") or "").strip()
            char_name = str(character_view.get("name") or "他").strip()[:6]
            simple_stub = _SimpleSpeechStyle.lookup(style_keyword)
            if simple_stub:
                conservative = f"【{char_name}{simple_stub}】……"

        # Level 3: 极简兜底
        if not conservative:
            conservative = "……"

        # 最终类型防御：任何非 str 一律 str(None) 兜底
        if conservative is None:
            conservative = "……"
        if not isinstance(conservative, str):
            conservative = str(conservative)
        return conservative


# ---- 极简 speech_style 映射（不调 LLM，只做关键词匹配） ----
#
# orchestrator 里 seed 的 speech_style 例子：
#   "短句、克制，用动作代替解释"
#   "松弛、爱用方言"
#   "安静、慢半拍"
# 这里抽取每个关键词对应的极简动作描述，让保守回复看起来角色一致。

class _SimpleSpeechStyle:
    _MAP: Tuple[Tuple[str, str], ...] = (
        ("克制", "沉默了一下"),
        ("短句", "没立刻接话"),
        ("动作代替解释", "视线飘开"),
        ("松弛", "慢悠悠地"),
        ("方言", "换了口音说"),
        ("安静", "只嗯了一声"),
        ("慢半拍", "过了会儿才开口"),
        ("尖锐", "冷笑了一下"),
        ("温柔", "轻声说"),
        ("冷淡", "语气没变"),
        ("警觉", "眼神动了动"),
    )

    @classmethod
    def lookup(cls, style_text: str) -> str:
        if not style_text:
            return ""
        matches: List[str] = []
        for keyword, stub in cls._MAP:
            if keyword in style_text:
                matches.append(stub)
        return matches[0] if matches else ""
