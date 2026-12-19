"""规则交叉推演引擎测试：命中、缺字段跳过、幂等、独立存储、只读与路由。"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from engine import RulesEngine  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import OrchestrationError, VirtualBeingOrchestrator  # noqa: E402


RULE_ATTRS = {
    "character:lengxufan": {
        "moral_spectrum": "守序",
        "resource_point": "307物资",
        "resource_demand": 5,
        "belief_core": "秩序",
    },
    "character:huangjingyun": {
        "moral_spectrum": "混沌",
        "resource_point": "307物资",
        "resource_demand": 5,
        "belief_core": "自由",
    },
    "character:yeqingci": {
        "moral_spectrum": "守序",
        "resource_point": "东廊",
        "resource_demand": 2,
        "belief_core": "中立",
    },
    # Phase 11A：8 角色入库后，rules_engine 要求所有 character 视图均具备必填字段，
    # 否则整条规则被跳过。以下 5 人取中性占位值：唯一 resource_point（不与任何人同域）、
    # moral_spectrum/belief_core 取「中立」、resource_demand=1（不触发 gte=4），
    # 既满足「字段不缺失」，又不会产生额外匹配事件，保留原 3 条事件语义。
    "character:luhuawang": {"moral_spectrum": "中立", "resource_point": "占位_luhuawang", "resource_demand": 1, "belief_core": "中立"},
    "character:luhuaxi": {"moral_spectrum": "中立", "resource_point": "占位_luhuaxi", "resource_demand": 1, "belief_core": "中立"},
    "character:qinhuxi": {"moral_spectrum": "中立", "resource_point": "占位_qinhuxi", "resource_demand": 1, "belief_core": "中立"},
    "character:xiangyunzhou": {"moral_spectrum": "中立", "resource_point": "占位_xiangyunzhou", "resource_demand": 1, "belief_core": "中立"},
    "character:ranzhaoran": {"moral_spectrum": "中立", "resource_point": "占位_ranzhaoran", "resource_demand": 1, "belief_core": "中立"},
}


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "rules_engine"
    base.mkdir()
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"),
        str(base / "scene.json"),
    ))
    rules = RulesEngine(
        entities=entities,
        events=events,
        events_file=str(base / "rules_events.jsonl"),
    )
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=MemoryService(JsonMemoryRepository(str(base / "memories.json"))),
        rules_engine=rules,
    )
    orchestrator.seed_defaults()
    return SimpleNamespace(
        base=base,
        entities=entities,
        events=events,
        rules=rules,
        orchestrator=orchestrator,
    )


def _add_rule_attrs(stack):
    for entity_id, attrs in RULE_ATTRS.items():
        stack.entities.update_profile(entity_id, public_attributes=attrs)


def test_rule_hit_generates_conflict_event_without_secrets(stack):
    _add_rule_attrs(stack)

    result = stack.orchestrator.evaluate_rules()

    assert result["version"] == "v2"
    assert result["rules_evaluated"] == 3
    assert len(result["events"]) == 3
    by_rule = {item["rule_id"]: item for item in result["events"]}
    assert set(by_rule) == {"rule_moral_clash", "rule_resource_race", "rule_belief_clash"}

    moral = by_rule["rule_moral_clash"]
    assert moral["kind"] == "moral_conflict"
    assert [item["entity_id"] for item in moral["participants"]] == [
        "character:huangjingyun",
        "character:lengxufan",
    ]
    assert moral["tick"] == 0
    assert moral["causes"]
    assert moral["narrative"]
    assert {item["field"] for item in moral["evidence"]} >= {
        "moral_spectrum",
        "resource_point",
    }

    dumped = json.dumps(result, ensure_ascii=False)
    for forbidden in ('"secrets":', '"identity_core":', '"real_name":'):
        assert forbidden not in dumped


def test_missing_fields_skip_rule_and_record_reason(stack):
    result = stack.orchestrator.evaluate_rules()

    assert result["events"] == []
    assert len(result["skipped"]) == 3
    assert all("字段缺失" in item["reason"] for item in result["skipped"])
    reasons = {item["rule_id"]: item["reason"] for item in result["skipped"]}
    assert "moral_spectrum" in reasons["rule_moral_clash"]
    assert "resource_demand" in reasons["rule_resource_race"]
    assert "belief_core" in reasons["rule_belief_clash"]


def test_evaluate_is_idempotent_for_same_participants_and_rule(stack):
    _add_rule_attrs(stack)

    first = stack.orchestrator.evaluate_rules()
    second = stack.orchestrator.evaluate_rules()

    assert len(first["events"]) == 3
    assert second["events"] == []
    assert len(second["duplicates"]) == 3
    assert {item["event_id"] for item in first["events"]} == {
        item["event_id"] for item in second["duplicates"]
    }
    assert len(stack.rules.repository.all()) == 3


def test_rule_events_never_enter_v2_event_chain(stack):
    _add_rule_attrs(stack)
    events_before = stack.events.list_events(limit=0)
    tick_before = stack.events.scene_snapshot()["tick"]
    event_file = stack.base / "events.jsonl"

    result = stack.orchestrator.evaluate_rules()

    assert len(result["events"]) == 3
    assert stack.events.list_events(limit=0) == events_before
    assert stack.events.list_events(limit=200) == events_before
    assert stack.events.scene_snapshot()["tick"] == tick_before
    assert not event_file.exists() or event_file.read_text(encoding="utf-8").strip() == ""

    rules_file = stack.base / "rules_events.jsonl"
    assert rules_file.exists()
    lines = [line for line in rules_file.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 3
    assert all(json.loads(line)["source"] == "rules_engine" for line in lines)


def test_evaluate_char_filter_and_unknown_char(stack):
    _add_rule_attrs(stack)

    result = stack.orchestrator.evaluate_rules(char_id="huangjingyun")
    assert len(result["events"]) == 3
    assert all(
        "character:huangjingyun" in {
            item["entity_id"] for item in event["participants"]
        }
        for event in result["events"]
    )

    with pytest.raises(OrchestrationError) as exc:
        stack.orchestrator.evaluate_rules(char_id="nobody")
    assert exc.value.status_code == 404


def test_rules_routes_and_world_event_listing(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.rules_routes import rules_bp
    from routes.state_v2_routes import state_v2_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "rules_route"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "world_route"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(state_v2_bp, url_prefix="/api")
    app.register_blueprint(rules_bp, url_prefix="/api")

    try:
        client = app.test_client()
        for entity_id, attrs in RULE_ATTRS.items():
            response = client.put(
                f"/api/v2/entities/{entity_id}",
                json={"public_attributes": attrs},
            )
            assert response.status_code == 200, response.get_json()

        evaluated = client.post("/api/rules/evaluate", json={})
        assert evaluated.status_code == 200
        assert len(evaluated.get_json()["events"]) == 3

        listing = client.get("/api/world/events?limit=2&offset=0")
        assert listing.status_code == 200
        payload = listing.get_json()
        assert payload["version"] == "v2"
        assert payload["total"] == 3
        assert len(payload["items"]) == 2

        filtered = client.get("/api/world/events?rule_id=rule_moral_clash")
        assert filtered.status_code == 200
        assert filtered.get_json()["total"] == 1

        assert client.get("/api/world/events?limit=0").status_code == 400
        assert client.get("/api/world/events?limit=201").status_code == 400
        assert client.get("/api/world/events?offset=-1").status_code == 400
        assert client.get("/api/world/events?limit=abc").status_code == 400
        assert client.get("/api/world/events?offset=abc").status_code == 400

        missing = client.post("/api/rules/evaluate", json={"char_id": "nobody"})
        assert missing.status_code == 404
    finally:
        reset_orchestrator()
