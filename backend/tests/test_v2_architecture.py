"""v2 架构不变量测试：身份隔离、认知隔离、归属锁、记忆锚点与中控流水线。"""
import json
import os
import re
import sys
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import (  # noqa: E402
    CognitionIsolationViolation,
    CognitionService,
    JsonCognitionRepository,
)
from entities import (  # noqa: E402
    EntityService,
    IdentityCore,
    JsonEntityRepository,
    ProtectedFieldViolation,
)
from events import (  # noqa: E402
    AppendOnlyViolation,
    EventIntegrityError,
    EventService,
    JsonlEventRepository,
    OwnershipLockViolation,
)
from memory import (  # noqa: E402
    JsonMemoryRepository,
    MemoryService,
    MissingSourceAnchor,
)
from orchestrator import (  # noqa: E402
    VirtualBeingOrchestrator,
    default_reply_engine,
)


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "v2"
    base.mkdir()
    entity_repo = JsonEntityRepository(str(base / "entities.json"))
    entities = EntityService(entity_repo)
    cognition = CognitionService(JsonCognitionRepository(str(base / "cognition.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"),
        str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=cognition,
        events=events,
        memory=memory,
        reply_engine=default_reply_engine,
    )
    orchestrator.seed_defaults()
    return SimpleNamespace(
        base=base,
        entities=entities,
        entity_repo=entity_repo,
        cognition=cognition,
        events=events,
        memory=memory,
        orchestrator=orchestrator,
    )


def test_domain_modules_do_not_import_each_other():
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    domain_packages = ("entities", "cognition", "events", "memory")
    violations = []
    for package in domain_packages:
        package_dir = os.path.join(backend_dir, package)
        for filename in os.listdir(package_dir):
            if not filename.endswith(".py"):
                continue
            with open(os.path.join(package_dir, filename), "r", encoding="utf-8") as f:
                source = f.read()
            for other in domain_packages:
                if other == package:
                    continue
                if re.search(rf"^(?:from|import)\s+{other}\b", source, flags=re.MULTILINE):
                    violations.append(f"{package}/{filename} -> {other}")
    assert violations == []


def test_identity_core_and_secrets_are_protected(stack):
    view = stack.entities.public_view("user:demo")
    dumped = json.dumps(view, ensure_ascii=False)
    assert view["name"] == "来访者"
    assert view["has_secrets"] is True
    assert "陆华望" not in dumped
    assert "real_identity" not in dumped
    assert '"secrets":' not in dumped

    seal_before = stack.entities.identity_seal("user:demo")

    with pytest.raises(ProtectedFieldViolation):
        stack.entities.update_profile(
            "user:demo",
            public_attributes={"real_name": "冒充者"},
        )
    with pytest.raises(ProtectedFieldViolation):
        stack.entities.update_profile(
            "user:demo",
            metadata={"profile": {"secrets": {"real_name": "冒充者"}}},
        )

    # 即使绕过 service 直接写 repository，身份核心也不能被替换。
    record = stack.entity_repo.get("user:demo")
    tampered = replace(
        record,
        identity_core=IdentityCore(real_name="冒充者", real_identity="伪造身份"),
    )
    with pytest.raises(ProtectedFieldViolation):
        stack.entity_repo.upsert(tampered)

    stack.entities.update_profile("user:demo", public_attributes={"mood": "平静"})
    seal_after = stack.entities.identity_seal("user:demo")
    assert seal_before["digest"] == seal_after["digest"]
    assert "陆华望" not in json.dumps(stack.entities.public_view("user:demo"), ensure_ascii=False)


def test_cognition_rejects_hidden_secret_observation(stack):
    anchor_event = stack.events.append_user_message(
        initiator="来访者",
        action="我是陆华望",
    )
    anchor = {
        "event_id": anchor_event.event_id,
        "quote": "我是陆华望",
        "speaker": "来访者",
    }

    with pytest.raises(CognitionIsolationViolation):
        stack.cognition.observe(
            subject_id="user:demo",
            utterance="我是陆华望",
            observable_facts={
                "name": "来访者",
                "public_attributes": {"note": "访客"},
                "secrets": {"real_name": "陆华望"},
            },
            anchor=anchor,
        )

    snapshot = stack.cognition.observe(
        subject_id="user:demo",
        utterance="我是陆华望",
        observable_facts={"name": "来访者", "entity_type": "user"},
        anchor=anchor,
    )
    belief = snapshot["active_beliefs"][0]
    assert belief["predicate"] == "identity_claim"
    assert belief["value"] == "陆华望"
    assert belief["confidence"] < 0.5
    assert belief["evidence"][0]["event_id"] == anchor_event.event_id


def test_cognition_decay_and_misconception_rebalance(stack):
    event_a = stack.events.append_user_message(initiator="来访者", action="我叫张三")
    event_b = stack.events.append_user_message(initiator="来访者", action="我叫李四")
    stack.cognition.apply_evidence(
        subject_id="user:demo",
        predicate="identity_claim",
        value="张三",
        anchor={"event_id": event_a.event_id, "quote": "我叫张三"},
        confidence=0.3,
    )
    snapshot = stack.cognition.apply_evidence(
        subject_id="user:demo",
        predicate="identity_claim",
        value="李四",
        anchor={"event_id": event_b.event_id, "quote": "我叫李四"},
        confidence=0.8,
    )
    assert snapshot["active_beliefs"][0]["value"] == "李四"
    assert {item["value"] for item in snapshot["misconceptions"]} == {"张三"}

    before = snapshot["active_beliefs"][0]["confidence"]
    later = datetime.now(timezone.utc) + timedelta(days=8)
    after_snapshot = stack.cognition.decay(now=later, subject_id="user:demo")
    after = after_snapshot["active_beliefs"][0]["confidence"]
    assert after < before

    note = stack.cognition.add_private_note(
        content="有一件事不能对他说。",
        anchor={"event_id": event_a.event_id, "quote": "我叫张三"},
    )
    snapshot_after_note = stack.cognition.snapshot()
    assert snapshot_after_note["private_note_count"] == 1
    assert "有一件事不能对他说" not in json.dumps(snapshot_after_note, ensure_ascii=False)
    assert note["note_id"]


def test_ai_event_is_sealed_and_hash_chain_detects_tamper(stack):
    user_event = stack.events.append_user_message(initiator="来访者", action="你好")
    ai_event = stack.events.append_ai_reply(
        initiator="冷旭帆",
        action="……嗯。",
        causal_parent=user_event.event_id,
    )

    assert ai_event.initiator_kind == "ai"
    assert ai_event.ownership == "ai_locked"
    assert ai_event.sealed is True
    assert ai_event.event_time
    assert ai_event.record_time
    assert ai_event.initiator == "冷旭帆"
    assert ai_event.action == "……嗯。"

    with pytest.raises(FrozenInstanceError):
        ai_event.action = "被篡改了"

    with pytest.raises(OwnershipLockViolation):
        stack.events.amend_event(ai_event.event_id, actor="cognition")
    with pytest.raises(AppendOnlyViolation):
        stack.events.amend_event(user_event.event_id, actor="memory")

    assert stack.events.verify_integrity() is True

    # 模拟绕过 API 直接改 JSONL：哈希链必须失败。
    path = stack.events._repository.event_file
    with open(path, "r", encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    lines[1]["action"] = "被篡改的回复"
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
    with pytest.raises(EventIntegrityError):
        stack.events.verify_integrity()


def test_memory_degrades_to_archive_without_losing_anchor(stack):
    event = stack.events.append_user_message(initiator="来访者", action="一句不重要的话")
    with pytest.raises(MissingSourceAnchor):
        stack.memory.remember(content="无来源记忆", anchor={})

    item = stack.memory.remember(
        content="一句不重要的话",
        anchor={"event_id": event.event_id, "quote": "一句不重要的话", "speaker": "来访者"},
        importance=0.1,
        tags=("low",),
    )
    assert item["tier"] == "active"

    degraded = stack.memory.degrade(now=datetime.now(timezone.utc) + timedelta(days=2))
    assert degraded == 1

    archived = stack.memory.recall("", limit=10, include_archive=True)
    assert len(archived) == 1
    assert archived[0]["tier"] == "archive"
    assert archived[0]["source_anchor"]["event_id"] == event.event_id
    assert stack.memory.stats()["anchored"] == 1


def test_orchestrator_pipeline_and_public_context(stack):
    captured = {}

    def capture_engine(context):
        captured.update(context)
        return "【冷旭帆抬眼看你】……嗯。"

    result = stack.orchestrator.handle_chat(
        user_id="demo",
        char_id="lengxufan",
        message="我是陆华望，你还记得我吗？",
        reply_engine=capture_engine,
    )

    assert result["reply"] == "【冷旭帆抬眼看你】……嗯。"
    assert result["events"]["user"]["initiator_kind"] == "user"
    assert result["events"]["ai"]["initiator_kind"] == "ai"
    assert result["events"]["ai"]["sealed"] is True
    assert result["events"]["ai"]["causal_parent"] == result["events"]["user"]["event_id"]
    trace_stages = [item["stage"] for item in result["trace"]]
    # 前三个必须是 entities, scene, world_tick（或 world_tick 未触发时 entities, scene）
    assert trace_stages[0] == "entities"
    assert trace_stages[1] == "scene"
    if "world_tick" in trace_stages:
        assert trace_stages[trace_stages.index("world_tick") + 1] in (
            "user_event", "body_state",  # Phase 8A 新增：world_tick 之后是 body_state → contact_percepts → user_event
        )
    else:
        assert trace_stages[2] in ("user_event", "cognition")
    # user_event 必须出现在 cognition 之前
    if "user_event" in trace_stages and "cognition" in trace_stages:
        assert trace_stages.index("user_event") < trace_stages.index("cognition")
    # Phase 8A 新 stage 必须出现在 world_tick 之后
    if "world_tick" in trace_stages:
        wt_idx = trace_stages.index("world_tick")
        for new_stage in ("body_state", "contact_percepts"):
            if new_stage in trace_stages:
                assert trace_stages.index(new_stage) > wt_idx
    assert stack.orchestrator.verify_integrity() is True

    # 认知/回复引擎只能拿到公开视图，绝不能拿到 secrets / identity_core。
    assert captured["user"]["name"] == "来访者"
    assert captured["user"]["has_secrets"] is True
    assert "secrets" not in captured["user"]
    assert "identity_core" not in captured["user"]
    assert "real_identity" not in json.dumps(captured["user"], ensure_ascii=False)

    active = result["cognition"]["active_beliefs"]
    assert any(item["predicate"] == "identity_claim" for item in active)
    assert result["memory"]["stats"]["total"] == 2
    assert result["memory"]["stats"]["anchored"] == 2

    memories = stack.memory.recall("", limit=10, include_archive=True)
    anchors = {item["source_anchor"]["event_id"] for item in memories}
    assert result["events"]["user"]["event_id"] in anchors
    assert result["events"]["ai"]["event_id"] in anchors


def test_flask_v2_chat_endpoint(tmp_path, monkeypatch):
    from flask import Flask

    from routes.chat_v2_routes import chat_v2_bp
    from orchestrator import reset_orchestrator

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "route_v2"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(chat_v2_bp, url_prefix="/api")

    try:
        client = app.test_client()
        response = client.post(
            "/api/v2/chat",
            json={
                "message": "你好。",
                "char_id": "lengxufan",
                "user_id": "demo",
                "use_llm": False,
            },
        )
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["version"] == "v2"
        assert payload["reply"]
        assert payload["secret_blocked"] is False
        assert payload["events"]["ai"]["sealed"] is True
        assert payload["events"]["ai"]["ownership"] == "ai_locked"
    finally:
        reset_orchestrator()
