"""prompt_builder 结构断言（模板外置 + public_attributes 格式化 + 角色片段 + 最近对话）。

不依赖 orchestrator，直接构造 context 调 build_v2_system_prompt。
验证：
- 铁律里无"用【】写一个简短动作"（旧强制动作句必须删掉）；
- 铁律里有新自然对白句；
- 含角色片段标题（## 说话风格 / ## 动作倾向）；
- 【公开档案】是"键：值"行，不是 dict repr；
- 含【角色当前状态】【最近对话】；
- 模板缺失（paths.PROMPTS_DIR 临时改掉）时回退内置默认，不报错。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import paths  # noqa: E402
from services.prompt_builder import build_v2_system_prompt, resolve_capability_tier  # noqa: E402


def _context(
    *,
    public_attrs=None,
    hostility=20,
    char_id="lengxufan",
    recent_dialogue="**用户**：你好\n**AI · 冷旭帆**：……嗯。",
):
    attrs = dict(public_attrs or {})
    attrs.setdefault("hostility", hostility)
    return {
        "character": {
            "name": "冷旭帆",
            "gender": "男",
            "entity_id": f"character:{char_id}",
            "public_attributes": attrs,
        },
        "user": {"name": "访客"},
        "scene": {
            "location": "307宿舍",
            "narrative_time": "2026-12-16 09:00",
            "present_entities": [{"name": "冷旭帆"}, {"name": "访客"}],
            "info_channels": ["闲聊"],
            "mainline_status": "idle",
        },
        "beliefs": [],
        "memories": [],
        "recent_dialogue": recent_dialogue,
        "character_state": {
            "hostility": hostility,
            "speech_style": attrs.get("speech_style", ""),
            "char_name": "冷旭帆",
        },
    }


def test_no_forced_action_sentence():
    """铁律里不能有旧强制动作句。"""
    prompt = build_v2_system_prompt(_context())
    assert "用【】写一个简短动作" not in prompt


def test_natural_dialogue_sentence_present():
    prompt = build_v2_system_prompt(_context())
    assert "以自然对白为主" in prompt


def test_character_fragment_present():
    prompt = build_v2_system_prompt(_context(char_id="lengxufan"))
    assert "## 说话风格" in prompt
    assert "## 动作倾向" in prompt


def test_character_fragment_huangjingyun_present():
    prompt = build_v2_system_prompt(_context(char_id="huangjingyun"))
    # 黄景云片段里有"松弛"或"方言"
    assert ("松弛" in prompt) or ("方言" in prompt) or ("噻" in prompt) or ("咯" in prompt)


def test_public_attrs_key_value_lines_not_dict_repr():
    """public_attributes 应逐行"键：值"，不能有 {...} repr 残留。"""
    prompt = build_v2_system_prompt(_context(public_attrs={
        "age": "19",
        "academy": "潜龙学院",
        "speech_style": "短句、克制",
        "capability_tier": "genius",
    }))
    # dict repr 残留检查
    assert "{'age'" not in prompt
    assert '"age":' not in prompt
    # 应有的键值对
    assert "年龄" not in prompt  # age 不翻译，直接 key 名
    assert "- academy：潜龙学院" in prompt
    assert "- 说话风格：短句、克制" in prompt


def test_hostility_and_recent_dialogue_in_prompt():
    prompt = build_v2_system_prompt(_context(hostility=42))
    assert "敌意指数" in prompt
    assert "最近对话" in prompt


def test_template_missing_fallback_does_not_crash(tmp_path, monkeypatch):
    """PROMPTS_DIR 指向空目录时回退内置默认，build_v2_system_prompt 仍正常。"""
    monkeypatch.setattr(paths, "PROMPTS_DIR", str(tmp_path / "no_such_dir"))
    prompt = build_v2_system_prompt(_context())
    assert "你是冷旭帆" in prompt
    assert "以自然对白为主" in prompt


def test_resolve_capability_tier_aliases():
    assert resolve_capability_tier({"capability_tier": "天才"}) == "genius"
    assert resolve_capability_tier({"capability_tier": "学渣"}) == "struggling"
    assert resolve_capability_tier({}) == "ordinary"
    assert resolve_capability_tier({"capability_tier": "unknown_tier"}) == "ordinary"


def test_recent_dialogue_falls_back_to_when_empty():
    prompt = build_v2_system_prompt(_context(recent_dialogue=""))
    assert "无最近对话" in prompt


def _char_chat_context():
    """char-char 对话的最小 context：target=黄景云，speaker=冷旭帆。"""
    ctx = _context(char_id="huangjingyun", recent_dialogue="**冷旭帆**：你好\n**黄景云**：嗯。")
    ctx["character"] = {
        "name": "黄景云",
        "gender": "女",
        "entity_id": "character:huangjingyun",
        "public_attributes": {"hostility": 20},
    }
    ctx["user"] = {"name": "冷旭帆"}  # 渲染层把 speaker char 放进 user 字段
    ctx["speaker_type"] = "char"
    ctx["dialog_type"] = "char_char"
    ctx["speaker_char"] = {
        "name": "冷旭帆",
        "entity_id": "character:lengxufan",
        "public_attributes": {"hostility": 20},
    }
    ctx["speaker_char_entity_id"] = "character:lengxufan"
    return ctx


def test_char_chat_speaker_notice_present():
    """char-char 对话：prompt 顶部必须有说话者身份提示，明确 speaker 不是用户。"""
    prompt = build_v2_system_prompt(_char_chat_context())
    assert "说话者身份提示" in prompt
    assert "冷旭帆" in prompt          # speaker char 名（占位符渲染为 speaker）
    assert "不是用户" in prompt
    assert prompt.startswith("【说话者身份提示】")


def test_user_chat_no_speaker_notice():
    """user-char 对话：prompt 不应出现 char-char 说话者提示。"""
    prompt = build_v2_system_prompt(_context())
    assert "说话者身份提示" not in prompt
