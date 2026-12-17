"""理念矩阵生成器测试：网格合成、种子可复现、原型切换、降级、幂等与只读性。"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from matrix import MatrixError, MatrixService  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import OrchestrationError, VirtualBeingOrchestrator  # noqa: E402
from relations import JsonlRelationRepository, RelationService  # noqa: E402


DIMENSIONS = [
    {
        "key": "authority",
        "label": "执法立场",
        "options": [
            {"value": "official", "label": "官方执法"},
            {"value": "unofficial", "label": "非官方"},
        ],
    },
    {
        "key": "legal_awareness",
        "label": "合法性认知",
        "options": [
            {"value": "aware", "label": "知法"},
            {"value": "unaware", "label": "不知法"},
        ],
    },
]

SLICES = [
    {"key": "authority", "value": "unofficial", "label": "非官方"},
    {"key": "legal_awareness", "value": "unaware", "label": "不知法"},
]


class FakeLLM:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def __call__(self, messages):
        self.calls += 1
        if not self._responses:
            return ""
        return self._responses.pop(0)


@pytest.fixture()
def base(tmp_path):
    root = tmp_path / "matrix"
    root.mkdir()
    return root


@pytest.fixture()
def stack(base):
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"),
        str(base / "scene.json"),
    ))
    relations = RelationService(
        JsonlRelationRepository(str(base / "relations.jsonl")),
        entities,
    )
    orchestrator = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=MemoryService(JsonMemoryRepository(str(base / "memories.json"))),
        relations=relations,
    )
    orchestrator.seed_defaults()
    matrix = MatrixService(
        entities=entities,
        relations=relations,
        stories_file=str(base / "matrix_stories.json"),
        llm_client=lambda messages: "",
    )
    orchestrator._matrix = matrix
    return SimpleNamespace(
        base=base,
        entities=entities,
        events=events,
        relations=relations,
        matrix=matrix,
        orchestrator=orchestrator,
    )


def test_compose_cartesian_product_and_cell_cap(stack):
    files_before = {path.name for path in stack.base.iterdir()}
    result = stack.matrix.compose(dimensions=DIMENSIONS)

    assert result["cell_count"] == 4
    assert len(result["cells"]) == 4
    assert len({cell["cell_id"] for cell in result["cells"]}) == 4
    assert result["dimensions_echo"][0]["key"] == "authority"

    target = next(
        cell for cell in result["cells"]
        if {(item["key"], item["value"]) for item in cell["slices"]} == {
            ("authority", "unofficial"),
            ("legal_awareness", "unaware"),
        }
    )
    assert target["tension"] == "law_enforcement"
    assert "非官方" in target["title"] and "不知法" in target["title"]
    assert "无意识的违法者" in target["title"]

    assert {path.name for path in stack.base.iterdir()} == files_before

    too_many = [
        {"key": f"d{i}", "label": f"维度{i}",
         "options": [{"value": f"v{j}", "label": f"选项{j}"} for j in range(4)]}
        for i in range(3)
    ]
    with pytest.raises(MatrixError) as exc:
        stack.matrix.compose(dimensions=too_many)
    assert exc.value.status_code == 400
    assert "24" in str(exc.value)


def test_same_seed_produces_identical_structure(stack):
    first = stack.matrix.generate(
        slices=SLICES, entity_type="character", seed=7, use_llm=False
    )
    second = stack.matrix.generate(
        slices=SLICES, entity_type="character", seed=7, use_llm=False
    )

    assert first["seed"] == 7
    assert first["archetype"] == second["archetype"]
    assert first["entity"]["name"] == second["entity"]["name"]
    assert first["story"] == second["story"]
    assert first["parse_mode"] == "rule"
    assert second["parse_mode"] == "rule"

    attrs_a = dict(first["entity"]["public_attributes"])
    attrs_b = dict(second["entity"]["public_attributes"])
    attrs_a.pop("generated_at")
    attrs_b.pop("generated_at")
    assert attrs_a == attrs_b
    assert attrs_a["origin"] == "matrix"
    assert attrs_a["seed"] == 7
    assert attrs_a["archetype"] == first["archetype"]
    assert len(attrs_a["slice_tags"]) == 2


def test_different_seed_can_switch_archetype(stack):
    seen = {}
    for seed in range(30):
        result = stack.matrix.generate(
            slices=SLICES, entity_type="character", seed=seed, use_llm=False, dry_run=True
        )
        seen.setdefault(result["archetype"]["key"], seed)

    assert len(seen) >= 2
    assert "lawless_actor" in seen
    assert "street_survivor" in seen


def test_llm_bad_json_retries_then_falls_back_to_rule(base, stack):
    llm = FakeLLM(["not json", "still not json", ""])
    matrix = MatrixService(
        entities=stack.entities,
        relations=stack.relations,
        stories_file=str(base / "matrix_stories.json"),
        llm_client=llm,
    )
    result = matrix.generate(
        slices=SLICES, entity_type="character", seed=11, use_llm=True, dry_run=True
    )

    assert result["parse_mode"] == "rule"
    assert llm.calls == 2
    assert result["story"]["title"]


def test_llm_recovers_on_second_attempt(base, stack):
    llm = FakeLLM([
        "```json\n{broken",
        json.dumps({
            "name": "裴见山",
            "identity": "在城郊修锁为生",
            "story": {
                "title": "锁匠",
                "summary": "裴见山不声不响地替人开门。",
                "dialogue_hint": "话少，先动手再开口。",
                "conflict_reason": "他开的每一把锁都在执法者眼里算数。",
            },
        }, ensure_ascii=False),
    ])
    matrix = MatrixService(
        entities=stack.entities,
        relations=stack.relations,
        stories_file=str(base / "matrix_stories.json"),
        llm_client=llm,
    )
    result = matrix.generate(
        slices=SLICES, entity_type="character", seed=3, use_llm=True
    )

    assert result["parse_mode"] == "llm"
    assert llm.calls == 2
    assert result["entity"]["name"] == "裴见山"
    assert result["story"]["title"] == "锁匠"
    assert result["entity"]["public_attributes"]["model"] == "llm"
    assert result["entity"]["public_attributes"]["origin"] == "matrix"


def test_dry_run_writes_nothing(stack):
    entities_before = stack.entities.public_views()
    result = stack.matrix.generate(
        slices=SLICES, entity_type="character", seed=5, use_llm=False, dry_run=True
    )

    assert result["dry_run"] is True
    assert result["entity"]["name"]
    assert result["story"]["summary"]
    assert stack.entities.public_views() == entities_before
    assert not (stack.base / "relations.jsonl").exists()
    assert not (stack.base / "matrix_stories.json").exists()


def test_tension_creates_conflict_edge_and_is_idempotent(stack):
    first = stack.matrix.generate(slices=SLICES, entity_type="character", seed=9, use_llm=False)
    second = stack.matrix.generate(slices=SLICES, entity_type="character", seed=9, use_llm=False)

    assert len(first["relations"]) == 1
    edge = first["relations"][0]
    assert edge["type"] == "conflict"
    assert edge["target_entity_id"] is None
    assert edge["target_name"] == "秩序执法者"
    assert edge["source_anchor"]["file"] == "<matrix>"
    assert edge["confidence"] == 0.5

    assert len(second["relations"]) == 1
    assert second["relations"][0]["duplicate"] is True
    assert second["relations"][0]["relation_id"] == edge["relation_id"]
    assert len(stack.relations.list_relations(limit=200)["items"]) == 1

    stored = json.loads(
        (stack.base / "relations.jsonl").read_text(encoding="utf-8").strip().splitlines()[0]
    )
    assert stored["type"] == "conflict"
    assert stored["source_anchor"]["file"] == "<matrix>"


def test_matrix_never_writes_v2_event_chain_or_clock(stack):
    tick_before = stack.events.scene_snapshot()["tick"]
    stack.matrix.generate(slices=SLICES, entity_type="character", seed=13, use_llm=False)

    assert stack.events.list_events(limit=0) == []
    assert stack.events.scene_snapshot()["tick"] == tick_before
    assert not (stack.base / "events.jsonl").exists()

    stories = json.loads((stack.base / "matrix_stories.json").read_text(encoding="utf-8"))
    assert len(stories["stories"]) == 1
    assert stories["stories"][0]["origin"] == "matrix"


def test_matrix_routes_compose_generate_and_validation(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.matrix_routes import matrix_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "matrix_route"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "matrix_world"))
    reset_orchestrator()
    app = Flask(__name__)
    app.register_blueprint(matrix_bp, url_prefix="/api")

    try:
        client = app.test_client()
        composed = client.post("/api/world/matrix/compose", json={"dimensions": DIMENSIONS})
        assert composed.status_code == 200
        assert composed.get_json()["cell_count"] == 4

        generated = client.post("/api/world/generate_from_matrix", json={
            "slices": SLICES,
            "entity_type": "character",
            "seed": 21,
            "use_llm": False,
        })
        assert generated.status_code == 200
        payload = generated.get_json()
        assert payload["parse_mode"] == "rule"
        assert payload["entity"]["entity_type"] == "character"
        assert len(payload["relations"]) == 1

        assert client.post("/api/world/generate_from_matrix", json={
            "slices": SLICES, "entity_type": "item", "seed": 1, "use_llm": False,
        }).status_code == 400
        assert client.post("/api/world/generate_from_matrix", json={
            "slices": SLICES, "entity_type": "character", "seed": -1, "use_llm": False,
        }).status_code == 400
        assert client.post("/api/world/matrix/compose", json={
            "dimensions": [{"key": "d", "label": "d",
                            "options": [{"value": f"v{i}", "label": str(i)} for i in range(30)]}],
        }).status_code == 400
    finally:
        reset_orchestrator()
