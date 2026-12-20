"""Phase 12C+12D: 私聊 channel + 内心独白读接口 测试。

覆盖：
  1. handle_char_chat(channel="private") 后 trace 的 co_presence 段有 skipped=True（channel="public" 无该标记）
  2. channel 缺省默认 "public"（trace 无 skipped）
  3. GET /api/v2/interpretations 返回 200 + items 结构正确（用 tmp data dir）
  4. 文件不存在时返回空 items 不报错
  5. entity_id 过滤生效
  6. 不读 secrets（静态检查）

硬约束：不改 events 格式；不读 secrets；不后台线程；UTF-8 ensure_ascii=False。
"""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_BACKEND))

from orchestrator import build_orchestrator  # noqa: E402
from runtime import chat_pipeline as _cp  # noqa: E402


def _build_orch(tmp_path):
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")
    orch.seed_defaults()
    return orch


def _co_presence_marks(trace):
    """从 trace 中取 phase=char_reply 的 co_presence 标记（可能多个）。"""
    return [
        t for t in (trace or [])
        if t.get("stage") == "co_presence" and t.get("phase") == "char_reply"
    ]


# ======================================================================
# 1. private channel：trace 的 co_presence char_reply 段有 skipped=True
# ======================================================================

def test_private_channel_co_presence_skipped(tmp_path):
    """private channel → co_presence char_reply stage 标记 skipped=True。"""
    orch = _build_orch(tmp_path)

    # 先跑 private
    r_priv = orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="私密消息 1",
        channel="private",
        reply_engine=lambda pc: "收到。",
    )
    priv_marks = _co_presence_marks(r_priv.get("trace"))
    # private 应有 skipped=True
    assert any(m.get("skipped") is True for m in priv_marks), (
        f"private channel 的 co_presence char_reply 段应标记 skipped=True，但 marks={priv_marks}"
    )

    # 再跑 public
    r_pub = orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="公开消息 2",
        channel="public",
        reply_engine=lambda pc: "好的。",
    )
    pub_marks = _co_presence_marks(r_pub.get("trace"))
    # public 不应有 skipped=True
    assert not any(m.get("skipped") is True for m in pub_marks), (
        f"public channel 不应标记 skipped=True，但 marks={pub_marks}"
    )
    # 且 public 的 integrity 仍然完好
    assert orch.verify_integrity() is True


def test_private_channel_still_writes_events(tmp_path):
    """private channel 只跳过 co_presence，不影响 events.jsonl 正常写入。"""
    orch = _build_orch(tmp_path)
    r = orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="就算私聊 events 也要写",
        channel="private",
        reply_engine=lambda pc: "好的。",
    )
    assert r.get("events", {}).get("user"), "speaker 的 user 事件应被写入"
    assert r.get("events", {}).get("ai"), "target 的 ai 事件应被写入"
    assert orch.verify_integrity() is True


# ======================================================================
# 2. channel 缺省默认 "public"
# ======================================================================

def test_channel_defaults_to_public(tmp_path):
    orch = _build_orch(tmp_path)
    r = orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="默认应为 public",
        # 不传 channel
        reply_engine=lambda pc: "好的。",
    )
    marks = _co_presence_marks(r.get("trace"))
    assert not any(m.get("skipped") is True for m in marks), (
        f"channel 缺省应为 public，不应标记 skipped=True，但 marks={marks}"
    )


# ======================================================================
# 3-5: GET /api/v2/interpretations（用 Flask test client）
# ======================================================================

def _make_flask_client(tmp_path):
    """构造 Flask test client，注册 state_v2 蓝图，临时将 paths.V2_DATA_DIR 指向 tmp。

    返回 (client, paths_module, orig_v2_data_dir) —— 调用方负责 restore。
    """
    import flask
    import paths as _paths
    orig_v2 = _paths.V2_DATA_DIR
    _paths.V2_DATA_DIR = str(tmp_path)

    app = flask.Flask(__name__)
    app.config["TESTING"] = True
    from routes.state_v2_routes import state_v2_bp
    app.register_blueprint(state_v2_bp, url_prefix="/api")

    client = app.test_client()
    return client, _paths, orig_v2


def test_list_interpretations_structure_ok(tmp_path):
    rec = {
        "record_id": "intp_test_001",
        "entity_id": "character:lengxufan",
        "subject": "陆华望今天有点反常",
        "interpretation": "他可能在隐瞒什么",
        "confidence": 0.75,
        "source_event_id": "evt_fake",
        "profile_id": "default",
        "created_at": "2026-12-21T10:00:00",
    }
    p = tmp_path / "interpretations.jsonl"
    p.write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")

    client, paths_mod, orig = _make_flask_client(tmp_path)
    try:
        resp = client.get("/api/v2/interpretations")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["version"] == "v2"
        assert isinstance(data["total"], int) and data["total"] >= 1
        assert isinstance(data["items"], list) and len(data["items"]) >= 1
        item = data["items"][0]
        for key in ("entity_id", "subject", "interpretation", "confidence", "source_event_id", "created_at"):
            assert key in item, f"item 缺字段: {key}"
    finally:
        paths_mod.V2_DATA_DIR = orig


def test_list_interpretations_file_missing_returns_empty(tmp_path):
    client, paths_mod, orig = _make_flask_client(tmp_path)
    try:
        resp = client.get("/api/v2/interpretations")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total"] == 0
        assert data["items"] == []
    finally:
        paths_mod.V2_DATA_DIR = orig


def test_list_interpretations_entity_id_filter(tmp_path):
    lines = [
        {"record_id": "a", "entity_id": "character:lengxufan", "subject": "A", "interpretation": "intp A", "confidence": 0.8, "source_event_id": "e1", "profile_id": "default", "created_at": "2026-12-21T10:00:00"},
        {"record_id": "b", "entity_id": "character:huangjingyun", "subject": "B", "interpretation": "intp B", "confidence": 0.6, "source_event_id": "e2", "profile_id": "default", "created_at": "2026-12-21T11:00:00"},
        {"record_id": "c", "entity_id": "character:lengxufan", "subject": "C", "interpretation": "intp C", "confidence": 0.9, "source_event_id": "e3", "profile_id": "default", "created_at": "2026-12-21T12:00:00"},
    ]
    p = tmp_path / "interpretations.jsonl"
    p.write_text("".join(json.dumps(ln, ensure_ascii=False) + "\n" for ln in lines), encoding="utf-8")

    client, paths_mod, orig = _make_flask_client(tmp_path)
    try:
        resp = client.get("/api/v2/interpretations?entity_id=character:lengxufan")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total"] == 2
        assert len(data["items"]) == 2
        for item in data["items"]:
            assert item["entity_id"] == "character:lengxufan"
        # 降序
        assert data["items"][0]["created_at"] >= data["items"][1]["created_at"]

        # 再验证空过滤
        resp2 = client.get("/api/v2/interpretations?entity_id=character:unknown")
        assert resp2.status_code == 200
        data2 = resp2.get_json()
        assert data2["total"] == 0
        assert data2["items"] == []
    finally:
        paths_mod.V2_DATA_DIR = orig


# ======================================================================
# 6. 静态检查：不读 secrets
# ======================================================================

def _imported_modules(source: str):
    mods = set()
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("import "):
            tail = stripped[len("import "):].split("#", 1)[0].strip()
            for part in tail.split(","):
                m = part.strip().split()[0]
                if "." in m:
                    m = m.split(".")[0]
                mods.add(m)
        elif stripped.startswith("from "):
            tail = stripped[len("from "):].split("#", 1)[0].strip()
            head = tail.split(" import ")[0].strip()
            if head.startswith("."):
                continue
            m = head.split(".")[0]
            mods.add(m)
    return mods


def test_chat_pipeline_not_import_secrets():
    mods = _imported_modules(inspect.getsource(_cp))
    assert "secrets" not in mods, mods
    assert "identity_core" not in mods, mods


def test_state_v2_routes_not_import_secrets():
    from routes import state_v2_routes
    mods = _imported_modules(inspect.getsource(state_v2_routes))
    assert "secrets" not in mods, mods
    assert "identity_core" not in mods, mods
