"""v2 秘密硬拦截测试：归一化匹配、落库前替换与 secret_blocked 契约。"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, IdentityCore, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import VirtualBeingOrchestrator  # noqa: E402
from services.secret_guard import (  # noqa: E402
    PLACEHOLDER,
    SAFE_REPLY,
    extract_reported_real_names,
    redact_secrets,
)

SECRET_NAME = "陆银"


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "secret_guard"
    base.mkdir()
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"),
        str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=memory,
    )
    orchestrator.seed_defaults()
    entities.create_entity(
        entity_id="user:tester",
        entity_type="user",
        name="来访者",
        gender="未知",
        identity_core=IdentityCore(
            real_name=SECRET_NAME,
            real_identity="未公开的真实身份。",
            source="authoritative_registry",
        ),
        secrets={"real_name": SECRET_NAME},
        public_attributes={"note": "真实身份未公开"},
    )
    return SimpleNamespace(
        base=base,
        entities=entities,
        events=events,
        memory=memory,
        orchestrator=orchestrator,
    )


def test_normalization_matches_full_width_whitespace_and_case():
    result = redact_secrets("你 叫 陆 银 ？", {"secrets.real_name": SECRET_NAME})
    assert result.blocked is True
    assert result.hits == 1
    assert "陆" not in result.text and "银" not in result.text
    assert PLACEHOLDER in result.text

    full_width = redact_secrets("ＡＢＣ 已经登记。", {"secrets.code": "abc"})
    assert full_width.blocked is True
    assert "ABC" not in full_width.text.upper()

    mixed_case = redact_secrets("ALICE 是本人。", {"secrets.code": "Alice"})
    assert mixed_case.blocked is True
    assert "ALICE" not in mixed_case.text.upper()

    # 单字 secret 不参与匹配，避免误伤。
    single = redact_secrets("他只说了一个字。", {"secrets.initial": "冷"})
    assert single.blocked is False
    assert single.text == "他只说了一个字。"


def test_extract_reported_real_names_patterns():
    incident = "你好我叫陆银儿（真实姓名：陆银）"
    assert extract_reported_real_names(incident) == ["陆银"]

    assert extract_reported_real_names("真名叫陆银") == ["陆银"]
    assert extract_reported_real_names("真实姓名是陆银。") == ["陆银"]
    assert extract_reported_real_names("我叫陆银儿") == []
    assert extract_reported_real_names("真实姓名：A") == []


def test_incident_replay_without_entity_secret(stack):
    """事故原句：用户实体的 secrets 里没有「陆银」，仍必须拦截。"""
    def clean_engine(context):
        return "【冷旭帆没有立刻接话】……你说你是陆银儿。我听见了，但这不等于我信。"

    result = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="你好我叫陆银儿（真实姓名：陆银）",
        reply_engine=clean_engine,
    )

    assert result["secret_blocked"] is True
    assert "陆银" not in result["reply"]
    assert PLACEHOLDER in result["reply"]
    assert "陆银" not in result["events"]["ai"]["action"]
    assert result["events"]["user"]["action"] == "你好我叫陆银儿（真实姓名：陆银）"

    # 本轮提取只进入拦截词表，不得改写实体 secrets。
    entity_secrets = stack.entities.secret_values("user:demo")
    assert all("陆银" not in value for value in entity_secrets.values())


def test_incident_replay_default_fallback(stack):
    """不走自定义引擎，直接走确定性兜底回复（等价 use_llm=false）。"""
    result = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="你好我叫陆银儿（真实姓名：陆银）",
    )
    assert result["secret_blocked"] is True
    assert "陆银" not in result["reply"]
    assert "陆银" not in result["events"]["ai"]["action"]


def test_safe_reply_when_visible_text_is_mostly_secret():
    result = redact_secrets("陆银", {"secrets.real_name": SECRET_NAME})
    assert result.blocked is True
    assert result.text == SAFE_REPLY

    partial = redact_secrets("你叫陆银，我记住了。", {"secrets.real_name": SECRET_NAME})
    assert partial.blocked is True
    assert partial.text == "你叫【该信息已加密】，我记住了。"


def test_secret_is_redacted_before_event_persistence(stack):
    def leak_engine(context):
        return f"你叫{ SECRET_NAME }，我记住了。"

    result = stack.orchestrator.handle_chat(
        user_id="tester",
        char_id="lengxufan",
        message="你好我叫陆银儿（真实姓名：陆银）",
        reply_engine=leak_engine,
    )

    assert result["secret_blocked"] is True
    assert SECRET_NAME not in result["reply"]
    assert PLACEHOLDER in result["reply"]

    ai_event = result["events"]["ai"]
    assert SECRET_NAME not in ai_event["action"]
    assert ai_event["sealed"] is True

    # 落库事件中，AI 事件必须是替换后的文本（用户原话本身仍保留明文）。
    with open(os.path.join(str(stack.base), "events.jsonl"), "r", encoding="utf-8") as f:
        persisted_events = [json.loads(line) for line in f if line.strip()]
    persisted_ai = [item for item in persisted_events if item["initiator_kind"] == "ai"]
    assert persisted_ai
    assert all(SECRET_NAME not in item["action"] for item in persisted_ai)

    # 记忆里保存的是替换后的文本。
    memories = stack.orchestrator._memory.recall("", limit=10, include_archive=True)
    ai_memories = [
        item for item in memories
        if item["source_anchor"]["origin"] == "ai_reply"
    ]
    assert ai_memories
    assert SECRET_NAME not in ai_memories[0]["content"]
    assert result["events"]["user"]["action"] == "你好我叫陆银儿（真实姓名：陆银）"


def test_no_secret_hit_keeps_reply_unchanged(stack):
    def clean_engine(context):
        return "【冷旭帆抬眼看你】……嗯。"

    result = stack.orchestrator.handle_chat(
        user_id="tester",
        char_id="lengxufan",
        message="今天天气不错。",
        reply_engine=clean_engine,
    )

    assert result["secret_blocked"] is False
    assert result["reply"] == "【冷旭帆抬眼看你】……嗯。"
    assert result["events"]["ai"]["action"] == result["reply"]
    assert json.dumps(result["character"], ensure_ascii=False).find(SECRET_NAME) == -1
    assert json.dumps(result["user"], ensure_ascii=False).find(SECRET_NAME) == -1
