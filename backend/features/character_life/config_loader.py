"""character_life 配置加载器。

从 backend/config/character_life/<char_id>.json 读取；
文件缺失时回退 default.json；default.json 也缺失则返回内置最小字典。
只读查询；不读 secrets，不写入。

Part 2-1 扩展：
- 支持 preset 模板：角色配置可声明 "preset": "ice_blade"，预设定义在 _presets.json
- 加载时先合并 preset.expression_profile → 再用角色自身 expression_profile 字段级覆盖
- expression_profile 新 schema：action_detail_level / speech_length_tendency /
  verbal_style_tags / action_patterns / forbidden_patterns
"""
from __future__ import annotations

import copy
import json
import os
from typing import Any, Dict, Optional

from paths import CONFIG_DIR

_CHARACTER_LIFE_DIR = os.path.join(CONFIG_DIR, "character_life")
_PRESETS_PATH = os.path.join(_CHARACTER_LIFE_DIR, "_presets.json")

# expression_profile 完整字段（新 schema，用于字段级 merge 时的已知键集合）
_EXPRESSION_PROFILE_FIELDS = (
    "action_detail_level",      # low | medium | high
    "speech_length_tendency",   # short | medium | long
    "verbal_style_tags",        # list[str]，如 ["克制", "方言", "松弛"]
    "action_patterns",          # list[str]，通用动作倾向
    "forbidden_patterns",       # list[str]，禁止动作/表述
)
_EXPRESSION_PROFILE_ENUM_LEVELS = frozenset({"low", "medium", "high"})
_EXPRESSION_PROFILE_ENUM_LENGTH = frozenset({"short", "medium", "long"})

# 字段说明（文档注释，非硬编码字段集合；实际字段来自 JSON）：
# duties: 角色的日常职责/任务列表
# schedule: 日常时间表
# goals: 目标/追求
# resource_constraints: 资源约束（钱/时间/体力）
# info_boundaries: 信息边界（知道什么/不知道什么）
# relationship_stage_defaults: 关系阶段默认值
# personality_type: 人格类型标签
# dependency_level: 依赖等级（0-3，数字越大越依赖他人）
# objective_triggers: 客观触发点
# subjective_impulses: 主观冲动
# restraint_style: 克制风格
# life_cost: 生活成本（资源消耗率近似）
# cooldown_baseline: 冷却基线（两轮间回复倾向收敛的阈值）
# expression_profile: 表情/表达偏好（预留标签字段，当前不驱动逻辑）

_DEFAULT_LIFE: Dict[str, Any] = {
    "preset": "",
    "duties": [],
    "schedule": {},
    "goals": [],
    "resource_constraints": {},
    "info_boundaries": {},
    "relationship_stage_defaults": {},
    "personality_type": "",
    "dependency_level": 1,
    "objective_triggers": [],
    "subjective_impulses": [],
    "restraint_style": "",
    "life_cost": 1.0,
    "cooldown_baseline": 0.3,
    "expression_profile": {
        "action_detail_level": "low",
        "speech_length_tendency": "medium",
        "verbal_style_tags": [],
        "action_patterns": [],
        "forbidden_patterns": [],
    },
}

_cache: Dict[str, Dict[str, Any]] = {}
_presets_cache: Optional[Dict[str, Any]] = None


def _resolve_dir() -> str:
    return _CHARACTER_LIFE_DIR


def _load_file(char_id: str) -> Optional[Dict[str, Any]]:
    safe = str(char_id or "").strip().lower()
    if not safe:
        return None
    path = os.path.join(_resolve_dir(), f"{safe}.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _load_presets() -> Dict[str, Any]:
    """加载 _presets.json；缺失或损坏返回空 dict；只读。"""
    global _presets_cache
    if _presets_cache is not None:
        return _presets_cache
    try:
        if os.path.isfile(_PRESETS_PATH):
            with open(_PRESETS_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                _presets_cache = data
                return data
    except (OSError, json.JSONDecodeError):
        pass
    _presets_cache = {}
    return {}


def _apply_preset_merge(data: Dict[str, Any]) -> Dict[str, Any]:
    """根据角色配置中的 preset 字段，合并 preset.expression_profile。

    合并策略：preset 模板为基础 → 角色自身 expression_profile 字段级覆盖。
    结果保证 expression_profile 包含 _EXPRESSION_PROFILE_FIELDS 中所有已知键。
    """
    preset_name = str(data.get("preset") or "").strip()
    if not preset_name:
        _normalize_expression_profile(data)
        return data
    presets = _load_presets()
    preset_template = presets.get(preset_name)
    if not isinstance(preset_template, dict):
        # preset 不存在 → 跳过，只做字段校验
        _normalize_expression_profile(data)
        return data

    # 1. 从 preset 取 expression_profile 作为基础
    preset_expr = preset_template.get("expression_profile")
    if not isinstance(preset_expr, dict):
        preset_expr = {}

    # 2. 角色自身 expression_profile 字段级覆盖
    role_expr = data.get("expression_profile")
    if not isinstance(role_expr, dict):
        role_expr = {}

    merged = dict(preset_expr)
    for key in _EXPRESSION_PROFILE_FIELDS:
        if key in role_expr and role_expr[key] not in (None, "", [], {}):
            merged[key] = role_expr[key]

    # 3. 兜底：确保所有字段存在（用内置默认值补）
    _normalize_expression_profile(data, merged_override=merged)
    return data


def _normalize_expression_profile(data: Dict[str, Any], *, merged_override: Optional[Dict[str, Any]] = None) -> None:
    """把 data 里的 expression_profile 补全为完整 schema。

    merged_override 非空时用它直接替换 expression_profile（preset 合并场景）。
    否则在 data["expression_profile"] 上原地补字段。
    """
    if merged_override is not None:
        target = dict(merged_override)
    else:
        target = dict(data.get("expression_profile") or {})

    # 枚举值校验 + 补默认
    level = str(target.get("action_detail_level") or "low").strip()
    target["action_detail_level"] = level if level in _EXPRESSION_PROFILE_ENUM_LEVELS else "low"

    length = str(target.get("speech_length_tendency") or "medium").strip()
    target["speech_length_tendency"] = length if length in _EXPRESSION_PROFILE_ENUM_LENGTH else "medium"

    for list_key in ("verbal_style_tags", "action_patterns", "forbidden_patterns"):
        raw = target.get(list_key)
        if not isinstance(raw, list):
            raw = []
        target[list_key] = [str(x).strip() for x in raw if str(x).strip()]

    data["expression_profile"] = target


def load_character_life(
    char_id: str,
    *,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """加载角色生活卡；缺省回退 default.json；default.json 也缺失则返回内置默认。

    Part 2-1：加载 preset 模板（若配置了 preset 字段），合并到 expression_profile。
    角色自身 expression_profile 字段级覆盖 preset 默认值，保证每个已知字段都有值。
    """
    cache_key = str(char_id or "").strip().lower() or "__default__"
    if not force_reload and cache_key in _cache:
        return _cache[cache_key]

    # 尝试按 char_id 加载
    data = _load_file(char_id)
    # 回退 default.json
    if data is None:
        data = _load_file("default")
    # 最后回退内置默认
    if data is None:
        data = dict(_DEFAULT_LIFE)

    # 确保所有关键字段存在
    for key in _DEFAULT_LIFE:
        if key not in data:
            data[key] = copy.deepcopy(_DEFAULT_LIFE[key])

    # Part 2-1：preset 模板合并（如果配置了 preset 字段）
    _apply_preset_merge(data)

    _cache[cache_key] = data
    return data


def reset_cache() -> None:
    global _cache, _presets_cache
    _cache.clear()
    _presets_cache = None
