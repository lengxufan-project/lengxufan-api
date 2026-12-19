"""整库导出与关系/实体 facets 测试。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from entities import EntityService, IdentityCore, JsonEntityRepository  # noqa: E402
from orchestrator import get_orchestrator, reset_orchestrator  # noqa: E402
from relations import JsonlRelationRepository, RelationRecord, RelationService  # noqa: E402
from services.entity_markdown import EntityMarkdownService  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    data = tmp_path / "data"
    world = tmp_path / "world"
    monkeypatch.setenv("VB_V2_DATA_DIR", str(data))
    monkeypatch.setenv("VB_WORLD_DIR", str(world))
    reset_orchestrator()

    entities = EntityService(JsonEntityRepository(str(data / "entities.json")))
    archive = EntityMarkdownService(entities=entities, world_dir=str(world))
    relations = RelationService(
        JsonlRelationRepository(str(data / "relations.jsonl")), entities
    )

    archive.create(name="潜龙学院", entity_type="faction", public_attributes={"驻地": "城北"})
    archive.create(name="夜巡司", entity_type="faction", public_attributes={"驻地": "内城"})
    archive.create(name="傅青崖", entity_type="character", public_attributes={"faction": "潜龙学院", "职位": "学员"})
    archive.create(name="沈见山", entity_type="character", public_attributes={"faction": "夜巡司", "职位": "守夜人"})
    archive.create(name="纪云开", entity_type="character", public_attributes={"faction": "潜龙学院"})

    relations.add_if_absent(RelationRecord(
        relation_id="rel_1", source_entity_id="character:傅青崖",
        target_entity_id="faction:潜龙学院", target_name="潜龙学院", type="隶属",
        reason="登记在册", source_type="character", target_type="faction",
    ))
    relations.add_if_absent(RelationRecord(
        relation_id="rel_2", source_entity_id="character:傅青崖",
        target_entity_id="character:纪云开", target_name="纪云开", type="同窗",
        reason="同住宿舍", source_type="character", target_type="character",
    ))
    relations.add_if_absent(RelationRecord(
        relation_id="rel_3", source_entity_id="character:沈见山",
        target_entity_id=None, target_name="未登记势力", type="敌对",
        reason="身份未登记", source_type="character", target_type=None,
    ))

    entities.create_entity(
        entity_id="character:旧草稿人",
        entity_type="character",
        name="旧草稿人",
        gender="未知",
        identity_core=IdentityCore(
            real_name="旧草稿人",
            real_identity="旧数据草稿占位身份",
            verified=False,
            source="test",
        ),
    )
    entities.update_profile(
        "character:旧草稿人",
        public_attributes={"old_data_draft": True, "draft_layer": "_Old_Draft"},
    )

    from flask import Flask

    from routes.export_routes import export_bp
    from routes.state_v2_routes import state_v2_bp

    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(state_v2_bp, url_prefix="/api")
    app.register_blueprint(export_bp, url_prefix="/api")
    try:
        yield app.test_client(), data
    finally:
        reset_orchestrator()


def test_world_bundle_markdown_excludes_drafts_and_is_stable(client):
    http, data = client
    first = http.get("/api/export/world_bundle")
    second = http.get("/api/export/world_bundle")
    assert first.status_code == 200
    assert first.mimetype == "text/markdown"
    assert first.data == second.data

    text = first.data.decode("utf-8")
    assert "# 世界档案总览" in text
    for name in ("潜龙学院", "夜巡司", "傅青崖", "沈见山", "纪云开"):
        assert name in text
    assert "旧草稿人" not in text
    assert "未登记势力（未挂载）" in text
    assert "统计：实体 15（势力 2 / 角色 11）" in text

    assert not (data / "events.jsonl").exists()
    scene = data / "scene.json"
    assert not scene.exists() or json.loads(scene.read_text(encoding="utf-8"))["tick"] == 0


def test_world_bundle_html_is_self_contained(client):
    http, _ = client
    response = http.get("/api/export/world_bundle?format=html")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    html = response.data.decode("utf-8")
    assert "<style>" in html
    assert "http://" not in html and "https://" not in html
    assert "<link" not in html.lower()
    assert "旧草稿人" not in html
    assert "冷旭帆" in html

    bad = http.get("/api/export/world_bundle?format=pdf")
    assert bad.status_code == 400


def test_relations_and_entity_facets_cover_graph_needs(client):
    http, _ = client
    rel = http.get("/api/v2/relations")
    assert rel.status_code == 200
    payload = rel.get_json()
    assert payload["total"] == 3
    item = next(i for i in payload["items"] if i["relation_id"] == "rel_1")
    assert item["source_name"] == "傅青崖"
    assert item["target_resolved"] is True
    unresolved = next(i for i in payload["items"] if i["relation_id"] == "rel_3")
    assert unresolved["target_resolved"] is False
    assert unresolved["target_entity_id"] is None

    facets = payload["facets"]
    assert facets["relation_types"] == {"隶属": 1, "同窗": 1, "敌对": 1}
    assert facets["source_types"] == {"character": 3}
    assert facets["target_types"]["faction"] == 1
    assert facets["target_types"]["character"] == 1
    assert facets["target_types"]["unresolved"] == 1
    assert facets["resolved_count"] == 2
    assert facets["unresolved_count"] == 1
    assert facets["unresolved_targets"] == [{"target_name": "未登记势力", "count": 1}]

    entities = http.get("/api/v2/entities?limit=200")
    assert entities.status_code == 200
    efacets = entities.get_json()["facets"]
    assert efacets["type_counts"]["character"] == 12
    assert efacets["type_counts"]["faction"] == 2
    assert efacets["type_counts"]["user"] == 1
    assert efacets["type_counts"]["item"] == 1
    faction_nodes = {node["name"]: node["member_count"] for node in efacets["factions"]}
    assert faction_nodes["潜龙学院"] == 2
    assert faction_nodes["夜巡司"] == 1
