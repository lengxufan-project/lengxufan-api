"""极简导入、关系存储与势力实体测试。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from entities import EntityService, IdentityCore, JsonEntityRepository  # noqa: E402
from orchestrator import get_orchestrator, reset_orchestrator  # noqa: E402
from relations import JsonlRelationRepository, RelationService  # noqa: E402
from services.text_import import TextImportService  # noqa: E402


LENG_MD = """# 冷旭帆

## 类型
角色

## 种族
人类

## 道德光谱
守序

## 隶属势力
潜龙学院

## 属性
- room: 999室
- 学号: A-01

## 关系
- 黄景云 | 同窗 | 307室同住
- 青云宗 | 敌对 | 争夺307物资
"""

FACTION_MD = """# 青云宗

## 类型
势力

## 属性
- 山门: 潜龙学院后山
- 信条: 以规矩换安稳
"""


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    from flask import Flask

    from routes.import_routes import import_bp
    from routes.state_v2_routes import state_v2_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "import_data"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "world"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(state_v2_bp, url_prefix="/api")
    app.register_blueprint(import_bp, url_prefix="/api")
    try:
        yield app.test_client()
    finally:
        reset_orchestrator()


def test_import_file_limits_return_413(app_client):
    too_many = [
        {"name": f"f{i}.md", "content": "# 实体\n"}
        for i in range(11)
    ]
    response = app_client.post(
        "/api/import/parse_text",
        json={"files": too_many, "use_llm": False},
    )
    assert response.status_code == 413
    assert "最多 10 个文件" in response.get_json()["error"]

    too_long = [{"name": "long.md", "content": "# 长文\n" + "字" * 20000}]
    response = app_client.post(
        "/api/import/parse_text",
        json={"files": too_long, "use_llm": False},
    )
    assert response.status_code == 413
    assert "单文件上限 20000" in response.get_json()["error"]

    missing = app_client.post(
        "/api/import/parse_text",
        json={"files": [], "use_llm": False},
    )
    assert missing.status_code == 400


def test_rule_import_merges_entities_and_is_idempotent(app_client):
    response = app_client.post(
        "/api/import/parse_text",
        json={
            "files": [
                {"name": "leng.md", "content": LENG_MD},
                {"name": "faction.md", "content": FACTION_MD},
            ],
            "use_llm": False,
            "batch_note": "样例世界",
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["parse_mode"] == "rule"
    assert payload["imported"]["entities"] == 2
    assert payload["imported"]["relations"] == 2
    assert payload["skipped"] == []

    entities_by_name = {item["name"]: item for item in payload["items"]["entities"]}
    assert entities_by_name["冷旭帆"]["import_action"] == "merged"
    assert entities_by_name["青云宗"]["entity_type"] == "faction"
    assert entities_by_name["冷旭帆"]["confidence"] == 0.5
    for item in payload["items"]["entities"]:
        assert item["source_anchor"]["file"]
        assert item["source_anchor"]["quote"]
        assert item["source_anchor"]["heading"].startswith("#")

    assert entities_by_name["冷旭帆"]["public_attributes"]["room"] == "307室→影-09"
    assert entities_by_name["冷旭帆"]["public_attributes"]["学号"] == "A-01"
    assert entities_by_name["冷旭帆"]["public_attributes"]["moral_spectrum"] == "守序"

    faction_list = app_client.get("/api/v2/entities?type=faction")
    assert faction_list.status_code == 200
    assert faction_list.get_json()["total"] == 1
    assert faction_list.get_json()["items"][0]["entity_id"] == "faction:青云宗"

    relation_items = payload["items"]["relations"]
    assert len(relation_items) == 2
    assert all(item["source_anchor"]["file"] == "leng.md" for item in relation_items)
    assert all(0.0 <= item["confidence"] <= 1.0 for item in relation_items)

    listed = app_client.get("/api/v2/relations?source=character:lengxufan")
    assert listed.status_code == 200
    assert listed.get_json()["total"] == 2
    by_target = {item["target_name"]: item for item in listed.get_json()["items"]}
    assert by_target["黄景云"]["target_entity_id"] == "character:huangjingyun"
    assert by_target["青云宗"]["target_entity_id"] == "faction:青云宗"

    duplicate = app_client.post(
        "/api/import/parse_text",
        json={
            "files": [
                {"name": "leng.md", "content": LENG_MD},
                {"name": "faction.md", "content": FACTION_MD},
            ],
            "use_llm": False,
        },
    )
    assert duplicate.status_code == 200
    duplicate_payload = duplicate.get_json()
    assert duplicate_payload["imported"] == {"entities": 0, "relations": 0}
    assert len(duplicate_payload["skipped"]) == 2
    assert all("已导入" in item["reason"] for item in duplicate_payload["skipped"])


def test_import_does_not_touch_event_chain_or_scene(app_client, tmp_path):
    response = app_client.post(
        "/api/import/parse_text",
        json={"files": [{"name": "leng.md", "content": LENG_MD}], "use_llm": False},
    )
    assert response.status_code == 200

    data_dir = tmp_path / "import_data"
    events_file = data_dir / "events.jsonl"
    assert not events_file.exists() or events_file.read_text(encoding="utf-8").strip() == ""
    scene_file = data_dir / "scene.json"
    if scene_file.exists():
        scene = json.loads(scene_file.read_text(encoding="utf-8"))
        assert scene["tick"] == 0
    else:
        assert not scene_file.exists()

    relations_file = data_dir / "relations.jsonl"
    assert relations_file.exists()
    assert len([line for line in relations_file.read_text(encoding="utf-8").splitlines() if line]) == 2


def test_llm_bad_json_retries_once_then_falls_back(tmp_path):
    calls = {"count": 0}

    def bad_llm(messages):
        calls["count"] += 1
        return "这不是 JSON"

    entities = EntityService(JsonEntityRepository(str(tmp_path / "entities.json")))
    relations = RelationService(
        JsonlRelationRepository(str(tmp_path / "relations.jsonl")),
        entities,
    )
    service = TextImportService(
        entities=entities,
        relations=relations,
        ledger_file=str(tmp_path / "ledger.jsonl"),
        llm_client=bad_llm,
    )

    result = service.parse_text(
        files=[{"name": "fallback.md", "content": "# 测试角色\n\n## 种族\n人类\n"}],
        use_llm=True,
    )

    assert calls["count"] == 2
    assert result["parse_mode"] == "rule"
    assert result["imported"]["entities"] == 1
    assert any(item["code"] == "llm_degraded" for item in result["issues"])
    view = result["items"]["entities"][0]
    assert view["name"] == "测试角色"
    assert view["source_anchor"]["file"] == "fallback.md"
    assert view["confidence"] == 0.5


def test_relation_target_stays_null_until_entity_exists(tmp_path):
    entities = EntityService(JsonEntityRepository(str(tmp_path / "entities.json")))
    entities.create_entity(
        entity_id="character:lengxufan",
        entity_type="character",
        name="冷旭帆",
        gender="男",
        identity_core=IdentityCore(
            real_name="冷旭帆",
            real_identity="测试角色",
            source="test",
        ),
        secrets={},
        public_attributes={},
    )
    relations = RelationService(
        JsonlRelationRepository(str(tmp_path / "relations.jsonl")),
        entities,
    )
    service = TextImportService(
        entities=entities,
        relations=relations,
        ledger_file=str(tmp_path / "ledger.jsonl"),
    )

    result = service.parse_text(
        files=[{
            "name": "edge.md",
            "content": "# 冷旭帆\n\n## 关系\n- 影子组织 | 敌对 | 尚未接触\n",
        }],
        use_llm=False,
    )

    assert result["imported"]["relations"] == 1
    relation = result["items"]["relations"][0]
    assert relation["target_entity_id"] is None
    assert relation["target_name"] == "影子组织"
    assert any(item["code"] == "relation_target_unresolved" for item in result["issues"])

    entities.create_entity(
        entity_id="faction:影子组织",
        entity_type="faction",
        name="影子组织",
        gender="未知",
        identity_core=IdentityCore(
            real_name="影子组织",
            real_identity="测试势力",
            source="test",
        ),
        secrets={},
        public_attributes={},
    )

    listed = relations.list_relations(source="character:lengxufan")
    item = listed["items"][0]
    assert item["target_entity_id"] == "faction:影子组织"
    assert item["target_type"] == "faction"
    assert item["target_resolved"] is True


def test_relation_key_value_pipe_format_is_parsed(app_client):
    content = (
        "# 示例角色\n\n## 关系\n"
        "- 目标: 示例势力 | 类型: 敌对 | 原因: 争夺物资\n"
    )
    response = app_client.post(
        "/api/import/parse_text",
        json={"files": [{"name": "kv.md", "content": content}], "use_llm": False},
    )
    assert response.status_code == 200
    relation = response.get_json()["items"]["relations"][0]
    assert relation["target_name"] == "示例势力"
    assert relation["type"] == "敌对"
    assert relation["reason"] == "争夺物资"


def test_relations_listing_filters_and_validation(app_client):
    app_client.post(
        "/api/import/parse_text",
        json={
            "files": [
                {"name": "leng.md", "content": LENG_MD},
                {"name": "faction.md", "content": FACTION_MD},
            ],
            "use_llm": False,
        },
    )

    by_type = app_client.get("/api/v2/relations?type=同窗")
    assert by_type.status_code == 200
    assert by_type.get_json()["total"] == 1
    assert by_type.get_json()["items"][0]["target_name"] == "黄景云"

    by_name = app_client.get("/api/v2/relations?source=冷旭帆")
    assert by_name.status_code == 200
    assert by_name.get_json()["total"] == 2

    assert app_client.get("/api/v2/relations?limit=0").status_code == 400
    assert app_client.get("/api/v2/relations?limit=201").status_code == 400
    assert app_client.get("/api/v2/relations?offset=-1").status_code == 400
    assert app_client.get("/api/v2/relations?limit=abc").status_code == 400


def test_import_sensitive_attribute_is_skipped(app_client):
    response = app_client.post(
        "/api/import/parse_text",
        json={
            "files": [{
                "name": "secret.md",
                "content": "# 秘密角色\n\n## 属性\n- secrets: 不可导入\n",
            }],
            "use_llm": False,
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["imported"]["entities"] == 0
    assert any(item["code"] == "entity_sensitive_field" for item in payload["issues"])
    assert app_client.get("/api/v2/entities?q=秘密角色").get_json()["total"] == 0
