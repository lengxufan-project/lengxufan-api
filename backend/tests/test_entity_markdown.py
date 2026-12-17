"""实体创建与 Markdown 双模绑定测试（YAML frontmatter 模板）。"""
import os
import sys

import pytest
import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator import OrchestrationError, get_orchestrator, reset_orchestrator


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    from flask import Flask

    from routes.state_v2_routes import state_v2_bp

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "entity_data"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "world"))
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(state_v2_bp, url_prefix="/api")
    try:
        yield app.test_client()
    finally:
        reset_orchestrator()


def _create(client, name="档案测试角色", attrs=None, **extra):
    payload = {
        "name": name,
        "entity_type": "character",
        "public_attributes": attrs or {
            "race": "人类",
            "moral_spectrum": "中立",
            "faction": "青云宗",
            "note": "初始备注",
        },
    }
    payload.update(extra)
    return client.post("/api/v2/entities", json=payload)


def _split(text):
    lines = text.splitlines(keepends=True)
    assert lines[0].strip() == "---"
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "".join(lines[1:index]), "".join(lines[index + 1:])
    raise AssertionError("frontmatter 未闭合")


def test_create_entity_writes_yaml_frontmatter(app_client, tmp_path):
    response = _create(app_client)
    assert response.status_code == 200
    payload = response.get_json()
    entity_id = payload["entity"]["entity_id"]
    assert entity_id == "character:档案测试角色"
    assert payload["markdown_path"] == "characters/character_档案测试角色.md"

    path = tmp_path / "world" / payload["markdown_path"]
    text = path.read_text(encoding="utf-8")
    frontmatter_text, body = _split(text)
    frontmatter = yaml.safe_load(frontmatter_text)
    assert frontmatter["entity_id"] == "character_档案测试角色"
    assert frontmatter["entity_type"] == "character"
    assert frontmatter["name"] == "档案测试角色"
    assert frontmatter["race"] == "人类"
    assert frontmatter["moral_spectrum"] == "中立"
    assert frontmatter["faction"] == "青云宗"
    assert frontmatter["note"] == "初始备注"
    assert "updated_at" in frontmatter
    assert body.startswith("\n# 档案测试角色\n")
    assert "secrets" not in text
    assert "identity_core" not in text

    markdown = app_client.get(f"/api/v2/entities/{entity_id}/markdown")
    assert markdown.status_code == 200
    assert markdown.mimetype == "text/markdown"
    assert markdown.get_data(as_text=True) == text

    listed = app_client.get("/api/v2/entities?type=character&q=档案测试")
    assert listed.status_code == 200
    assert listed.get_json()["total"] == 1
    assert listed.get_json()["items"][0]["entity_id"] == entity_id


def test_duplicate_create_returns_409(app_client):
    assert _create(app_client).status_code == 200
    duplicate = _create(app_client)
    assert duplicate.status_code == 409
    assert "实体已存在" in duplicate.get_json()["error"]


def test_existing_markdown_gets_suffix_not_overwritten(app_client, tmp_path):
    name = "手工档案"
    world = tmp_path / "world" / "characters"
    world.mkdir(parents=True, exist_ok=True)
    target = world / "character_手工档案.md"
    original = "# 掌柜手写档案\n\n不要覆盖。\n"
    target.write_text(original, encoding="utf-8")

    created = _create(app_client, name=name)
    assert created.status_code == 200
    payload = created.get_json()
    assert payload["markdown_path"] == "characters/character_手工档案_2.md"
    assert target.read_text(encoding="utf-8") == original
    assert (tmp_path / "world" / payload["markdown_path"]).exists()


def test_put_rewrites_frontmatter_and_preserves_body_bytes(app_client, tmp_path):
    response = _create(app_client)
    entity_id = response.get_json()["entity"]["entity_id"]
    path = tmp_path / "world" / response.get_json()["markdown_path"]

    hand_written = "\n## 私人批注\n这是掌柜手写内容，不要动。\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(hand_written)
    original = path.read_text(encoding="utf-8")
    _fm, body_before = _split(original)

    updated = app_client.put(
        f"/api/v2/entities/{entity_id}",
        json={"public_attributes": {"moral_spectrum": "守序", "note": "更新后的备注"}},
    )
    assert updated.status_code == 200
    payload = updated.get_json()
    assert payload["updated_fields"] == ["moral_spectrum", "note"]
    assert payload["entity"]["public_attributes"]["moral_spectrum"] == "守序"

    text = path.read_text(encoding="utf-8")
    _fm, body_after = _split(text)
    assert body_after == body_before
    frontmatter = yaml.safe_load(_split(text)[0])
    assert frontmatter["moral_spectrum"] == "守序"
    assert frontmatter["note"] == "更新后的备注"
    assert frontmatter["race"] == "人类"
    assert frontmatter["faction"] == "青云宗"

    markdown = app_client.get(f"/api/v2/entities/{entity_id}/markdown")
    assert markdown.status_code == 200
    assert markdown.get_data(as_text=True) == text


def test_put_creates_markdown_for_seed_entity(app_client, tmp_path):
    response = app_client.put(
        "/api/v2/entities/character:lengxufan",
        json={"public_attributes": {"moral_spectrum": "守序"}},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["markdown_created"] is True
    path = tmp_path / "world" / payload["markdown_path"]
    assert path.exists()
    frontmatter = yaml.safe_load(_split(path.read_text(encoding="utf-8"))[0])
    assert frontmatter["moral_spectrum"] == "守序"

    missing = app_client.get("/api/v2/entities/character:huangjingyun/markdown")
    assert missing.status_code == 404


def test_path_traversal_is_rejected(app_client):
    orchestrator = get_orchestrator()
    for entity_id in ("character:..", "character:../../evil", "../blacksmith"):
        with pytest.raises(OrchestrationError) as exc:
            orchestrator.entity_markdown(entity_id)
        assert exc.value.status_code == 400
        assert "entity_id 不合法" in str(exc.value)

    traversal = app_client.get("/api/v2/entities/character:../markdown")
    assert traversal.status_code == 400


def test_faction_creation_and_invalid_payloads(app_client):
    faction = _create(app_client, name="青云宗", **{"entity_type": "faction"})
    assert faction.status_code == 200
    assert faction.get_json()["entity"]["entity_type"] == "faction"
    assert faction.get_json()["markdown_path"] == "factions/faction_青云宗.md"

    listed = app_client.get("/api/v2/entities?type=faction")
    assert listed.status_code == 200
    assert listed.get_json()["total"] == 1
    assert listed.get_json()["items"][0]["name"] == "青云宗"

    no_name = app_client.post(
        "/api/v2/entities",
        json={"name": "", "entity_type": "character"},
    )
    assert no_name.status_code == 400

    bad_type = _create(app_client, name="物品", **{"entity_type": "item"})
    assert bad_type.status_code == 400

    bad_attrs = app_client.post(
        "/api/v2/entities",
        json={
            "name": "坏档案",
            "entity_type": "character",
            "public_attributes": ["not", "object"],
        },
    )
    assert bad_attrs.status_code == 400

    sensitive = app_client.post(
        "/api/v2/entities",
        json={
            "name": "秘密档案",
            "entity_type": "character",
            "public_attributes": {"secrets": {"mother_death": "六岁"}},
        },
    )
    assert sensitive.status_code == 400
    assert "受保护字段" in sensitive.get_json()["error"]


def test_markdown_roundtrip_and_frontmatter(app_client, tmp_path):
    response = _create(app_client, name="往返测试", attrs={"race": "人类", "code": "C-01"})
    entity_id = response.get_json()["entity"]["entity_id"]
    path = tmp_path / "world" / response.get_json()["markdown_path"]

    text = app_client.get(f"/api/v2/entities/{entity_id}/markdown").get_data(as_text=True)
    assert text == path.read_text(encoding="utf-8")

    frontmatter = yaml.safe_load(_split(text)[0])
    assert frontmatter["entity_id"] == "character_往返测试"
    assert frontmatter["race"] == "人类"
    assert frontmatter["code"] == "C-01"


def test_tags_and_moral_spectrum_types_are_validated(app_client):
    tags = _create(app_client, name="标签角色", attrs={"tags": ["妖族", "部落"]})
    assert tags.status_code == 200
    text = app_client.get(
        f"/api/v2/entities/{tags.get_json()['entity']['entity_id']}/markdown"
    ).get_data(as_text=True)
    assert "tags: [妖族, 部落]" in text

    numeric = _create(app_client, name="数值角色", attrs={"moral_spectrum": 20})
    assert numeric.status_code == 200
    assert "moral_spectrum: 20" in app_client.get(
        f"/api/v2/entities/{numeric.get_json()['entity']['entity_id']}/markdown"
    ).get_data(as_text=True)

    bad_tags = app_client.post(
        "/api/v2/entities",
        json={"name": "坏标签", "entity_type": "character",
              "public_attributes": {"tags": "不是数组"}},
    )
    assert bad_tags.status_code == 400
    assert "tags" in bad_tags.get_json()["error"]


def test_update_unknown_entity_returns_404(app_client):
    assert app_client.put(
        "/api/v2/entities/character:不存在",
        json={"public_attributes": {"race": "人类"}},
    ).status_code == 404
