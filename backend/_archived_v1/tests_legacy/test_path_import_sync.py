"""新增路由与 hostility 的回归测试：from_path / world_sync / state 快照。

覆盖：
- 绝对路径白名单（..、跨盘符、白名单外目录一律 403）；
- 合法路径静默导入 + 二次调用幂等；
- world/sync 的 added / changed / removed 增量；
- /api/v2/state 的 hostility 字段与对话后的近似更新。
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator import get_orchestrator, reset_orchestrator  # noqa: E402
from services import path_import  # noqa: E402


def _make_app(monkeypatch, tmp_path, *blueprints):
    from flask import Flask

    monkeypatch.setenv("VB_V2_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("VB_WORLD_DIR", str(tmp_path / "world"))
    monkeypatch.setenv("VB_V2_USE_LLM", "0")
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    for blueprint in blueprints:
        app.register_blueprint(blueprint, url_prefix="/api")
    return app


@pytest.fixture()
def app_client(monkeypatch, tmp_path):
    from routes.chat_v2_routes import chat_v2_bp
    from routes.import_routes import import_bp
    from routes.state_v2_routes import state_v2_bp
    from routes.world_routes import world_bp

    app = _make_app(monkeypatch, tmp_path, chat_v2_bp, import_bp, state_v2_bp, world_bp)
    try:
        yield app.test_client()
    finally:
        reset_orchestrator()


# ---------------------------------------------------------------------------
# 白名单
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        r"C:\Users\25497\Desktop\世界引擎\..\..\Windows\System32",
        r"D:\secret\data",
        r"C:\Users\25497\Desktop\随机目录\a.md",
        r"世界引擎",
        "C:relative",
        r"\\server\share\a.md",
    ],
)
def test_whitelist_rejects_out_of_bounds(raw):
    with pytest.raises(path_import.PathImportError) as excinfo:
        path_import.resolve_allowed_path(raw)
    assert excinfo.value.status_code == 403


def test_whitelist_accepts_known_source():
    resolved = path_import.resolve_allowed_path(r"C:\Users\25497\Desktop\世界引擎")
    assert os.path.isabs(resolved)


# ---------------------------------------------------------------------------
# POST /api/import/from_path
# ---------------------------------------------------------------------------


def test_from_path_imports_and_is_idempotent(monkeypatch, tmp_path, app_client):
    source = tmp_path / "allowed_source"
    source.mkdir()
    (source / "角色卡.md").write_text("# 角色\n旧数据原稿 A", encoding="utf-8")
    (source / "设定.txt").write_text("旧数据原稿 B", encoding="utf-8")
    (source / "cover.png").write_bytes(b"\x89PNG")
    monkeypatch.setattr(path_import, "ALLOWED_ROOTS", (str(source),))

    first = app_client.post("/api/import/from_path", json={"paths": [str(source)]})
    assert first.status_code == 200
    body = first.get_json()
    assert body["imported"] == 2
    assert body["skipped_non_text"] == 1
    assert body["truncated"] == 0
    assert body["errors"] == 0
    assert body["md_total"] >= 2

    second = app_client.post("/api/import/from_path", json={"path": str(source)})
    assert second.status_code == 200
    assert second.get_json()["imported"] == 0


def test_from_path_out_of_bounds_returns_403(app_client):
    response = app_client.post(
        "/api/import/from_path",
        json={"path": r"C:\Users\25497\Desktop\世界引擎\..\..\..\Windows"},
    )
    assert response.status_code == 403
    assert "白名单" in response.get_json()["error"] or ".." in response.get_json()["error"]


# ---------------------------------------------------------------------------
# POST /api/world/sync
# ---------------------------------------------------------------------------


_SYNC_DOC = """---
{{entity_type: character, name: 同步角色, faction: 测试势力}}
---

# 同步角色

初始正文。
"""


def test_world_sync_added_changed_removed(tmp_path, app_client):
    world = tmp_path / "world"
    target = world / "characters" / "sync_role.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_SYNC_DOC, encoding="utf-8")

    added = app_client.post("/api/world/sync").get_json()
    assert added["added"] == ["characters/sync_role.md"]
    assert added["changed"] == []
    assert added["removed"] == []

    repeat = app_client.post("/api/world/sync").get_json()
    assert repeat["added"] == []
    assert repeat["changed"] == []
    assert repeat["removed"] == []

    target.write_text(_SYNC_DOC.replace("初始正文。", "改过的正文。"), encoding="utf-8")
    changed = app_client.post("/api/world/sync").get_json()
    assert changed["changed"] == ["characters/sync_role.md"]
    assert changed["added"] == []

    target.unlink()
    removed = app_client.post("/api/world/sync").get_json()
    assert removed["removed"] == ["characters/sync_role.md"]


# ---------------------------------------------------------------------------
# GET /api/world/file
# ---------------------------------------------------------------------------


def _write_world_doc(tmp_path, rel_path: str, content: str):
    target = tmp_path / "world" / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def test_world_file_reads_relative_and_absolute(tmp_path, app_client):
    target = _write_world_doc(tmp_path, "_Old_Draft/小说创作/片段.md", "# 片段\n\n正文内容。")

    relative = app_client.get(
        "/api/world/file", query_string={"path": "_Old_Draft/小说创作/片段.md"}
    )
    assert relative.status_code == 200
    body = relative.get_json()
    assert "正文内容。" in body["content"]
    assert body["truncated"] is False
    assert body["world_path"] == "_Old_Draft/小说创作/片段.md"

    absolute = app_client.get("/api/world/file", query_string={"path": str(target)})
    assert absolute.status_code == 200
    assert absolute.get_json()["content"] == body["content"]


def test_world_file_rejects_traversal_and_outside(tmp_path, app_client):
    _write_world_doc(tmp_path, "_Old_Draft/a.md", "x")
    traversal = app_client.get(
        "/api/world/file", query_string={"path": "_Old_Draft/../../secret.md"}
    )
    assert traversal.status_code == 403

    outside = app_client.get("/api/world/file", query_string={"path": r"C:\Windows\win.ini"})
    assert outside.status_code == 403


def test_world_file_missing_and_non_text(tmp_path, app_client):
    missing = app_client.get(
        "/api/world/file", query_string={"path": "_Old_Draft/不存在.md"}
    )
    assert missing.status_code == 404

    _write_world_doc(tmp_path, "_Old_Draft/cover.png", "not an image")
    binary = app_client.get("/api/world/file", query_string={"path": "_Old_Draft/cover.png"})
    assert binary.status_code == 415


def test_world_file_truncates_long_content(tmp_path, app_client):
    _write_world_doc(tmp_path, "_Old_Draft/长文.md", "甲" * 6000)
    response = app_client.get("/api/world/file", query_string={"path": "_Old_Draft/长文.md"})
    assert response.status_code == 200
    body = response.get_json()
    assert body["truncated"] is True
    assert body["chars"] == 6000
    assert len(body["content"]) == 5000


# ---------------------------------------------------------------------------
# hostility
# ---------------------------------------------------------------------------


def test_state_returns_hostility_and_chat_updates_it(app_client):
    state = app_client.get("/api/v2/state?char_id=lengxufan").get_json()
    before = state["character"]["public_attributes"]["hostility"]
    assert isinstance(before, int)
    assert 0 <= before <= 100

    reply = app_client.post(
        "/api/v2/chat",
        json={"char_id": "lengxufan", "message": "我要杀了你，滚。", "use_llm": False},
    )
    assert reply.status_code == 200
    after = reply.get_json()["character"]["public_attributes"]["hostility"]
    assert after > before
    assert after <= 100

    refreshed = app_client.get("/api/v2/state?char_id=lengxufan").get_json()
    assert refreshed["character"]["public_attributes"]["hostility"] == after
