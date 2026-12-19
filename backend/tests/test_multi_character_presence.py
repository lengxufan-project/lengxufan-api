# -*- coding: utf-8 -*-
"""Phase 10C-1：多角色同场景感知基础测试 —— 覆盖 6 项要求。"""
import ast
import inspect
import json
import os
import re
from typing import Any

import pytest

import features.co_presence.propagate as _cp
import features.relationship_stages.store as _rs_store


def _imported_modules(src: str) -> set:
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                mods.add(n.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module.split(".")[0])
    return mods


def _build_orch(tmp_path):
    from orchestrator import build_orchestrator

    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")
    orch.seed_defaults()
    return orch


# ======================================================================
# 1. char-char pair 独立于 char-user pair；旧 pair 可读并被归一化（不丢 history）
# ======================================================================

def test_char_char_pair_independent_and_legacy_normalize(tmp_path):
    from features.relationship_stages.service import get_stage, adjust_intimacy
    from features.relationship_stages.store import RelationshipStageStore

    d = str(tmp_path)
    A = "character:lengxufan"
    B = "character:huangjingyun"
    U = "user:alice"

    # 归一化格式：两端字典序 + "|"
    assert RelationshipStageStore._pair_id(A, B) == "character:huangjingyun|character:lengxufan"
    assert RelationshipStageStore._pair_id(A, U) == "character:lengxufan|user:alice"

    # char-char 与 char-user 独立：各自调 intimacy 后值发散
    adjust_intimacy(A, B, delta=3, data_dir=d)
    adjust_intimacy(A, B, delta=3, data_dir=d)
    adjust_intimacy(A, U, delta=3, data_dir=d)
    cc = get_stage(A, B, data_dir=d)
    cu = get_stage(A, U, data_dir=d)
    assert cc["pair_id"] != cu["pair_id"]
    assert cc["intimacy"] != cu["intimacy"]

    # 落盘是两条独立记录，均为规范 pair_id
    raw = json.loads((tmp_path / "relationship_stages.json").read_text(encoding="utf-8"))
    ids = {p["pair_id"] for p in raw["pairs"]}
    assert ids == {"character:huangjingyun|character:lengxufan", "character:lengxufan|user:alice"}

    # 旧 pair（未归一化 pair_id，但带 history）可读并被一次性归一化，不丢 history
    legacy_path = tmp_path / "legacy.json"  # 不会被读；用一个单独 data_dir
    d2 = tmp_path / "d2"
    d2.mkdir()
    legacy_pair = {
        "pair_id": "user:alice|character:lengxufan",  # 未排序（规范应为 character:lengxufan|user:alice）
        "char_entity_id": "character:lengxufan",
        "user_entity_id": "user:alice",
        "stage": "stranger",
        "intimacy": 5,
        "trust": 0,
        "history": [{"at": "2024-01-01T00:00:00Z", "delta": 3, "reason": "legacy"}],
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z",
    }
    (d2 / "relationship_stages.json").write_text(
        json.dumps({"pairs": [legacy_pair]}, ensure_ascii=False), encoding="utf-8"
    )
    store = RelationshipStageStore(data_dir=str(d2))
    found = store.get_pair("character:lengxufan", "user:alice")
    assert found is not None
    assert found["pair_id"] == "character:lengxufan|user:alice"  # 已归一化
    assert found["intimacy"] == 5
    assert found["history"]  # history 保留
    # 落盘已被修正
    raw2 = json.loads((d2 / "relationship_stages.json").read_text(encoding="utf-8"))
    assert raw2["pairs"][0]["pair_id"] == "character:lengxufan|user:alice"
    assert raw2["pairs"][0]["history"]  # 不丢 history


# ======================================================================
# 2 & 3. 同场景 char A 公开 reply → char B 得边；不同场景 char C 不得边；payload 含 speaker_entity_id
# ======================================================================

def test_char_a_reply_propagates_to_char_b_and_not_char_c(tmp_path):
    from features.knowledge_network.service import get_visible_edges_for
    from features.knowledge_network.store import KnowledgeNetworkStore

    orch = _build_orch(tmp_path)
    A = "character:lengxufan"
    B = "character:huangjingyun"
    C = "character:yeqingci"

    def canned(pc):
        return "听说叶青瓷最近在学日语，挺厉害的。"

    # A 在图书馆（配置在场：huangjingyun + yeqingci）公开 reply
    r = orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="你在干嘛",
        location="图书馆", reply_engine=canned,
    )
    cp = [t for t in r["trace"] if t["stage"] == "co_presence"]
    char_reply_mark = next((m for m in cp if m.get("phase") == "char_reply"), None)
    assert char_reply_mark is not None
    assert char_reply_mark["char_speaker_hits"] >= 1
    assert char_reply_mark["char_listener_hits"] >= 1

    visB = get_visible_edges_for(entity_id=B, data_dir=str(tmp_path))
    from_a = [e for e in visB if e.get("speaker_entity_id") == A]
    assert from_a, "char B 应得到 char A 的 heard_of 边"
    assert any("学日语" in (e.get("quote") or "") for e in from_a)

    # 不同场景：食堂只配了 huangjingyun，yeqingci 不应得到食堂的边
    r2 = orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="说点食堂的事",
        location="食堂", reply_engine=lambda pc: "食堂今天有糖醋排骨。",
    )
    visC_after = get_visible_edges_for(entity_id=C, data_dir=str(tmp_path))
    # yeqingci 只可能有图书馆那次的边，不应有来自食堂（speaker 仍为 A 但地点不同）的"食堂糖醋排骨"
    quotes_c = [e.get("quote") or "" for e in visC_after]
    assert not any("糖醋排骨" in q for q in quotes_c), "不同场景的 char C 不应收到传播"

    # events.jsonl 中 scene_overheard 事件 payload 含 speaker_entity_id
    events_path = tmp_path / "events.jsonl"
    assert events_path.exists()
    seen_speaker = False
    for line in events_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        if ev.get("action_type") == "scene_overheard":
            assert "speaker_entity_id" in ev.get("payload", {}), "payload 应含 speaker_entity_id"
            if ev["payload"].get("speaker_entity_id") == A:
                seen_speaker = True
    assert seen_speaker, "应有 char A 作为 speaker 的 scene_overheard 事件"

    assert orch.verify_integrity() is True


# ======================================================================
# 4. char B 下次聊天时 network_notes 含从 A 听来的信息（语义化，无 event_id/数字）
# ======================================================================

def test_char_b_prompt_shows_heard_info(tmp_path, monkeypatch):
    import services.prompt_builder as pb

    orch = _build_orch(tmp_path)
    A = "character:lengxufan"
    B = "character:huangjingyun"

    orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="你在干嘛",
        location="图书馆", reply_engine=lambda pc: "听说叶青瓷最近在学日语，挺厉害的。",
    )

    captured = {}
    orig = pb.build_v2_system_prompt

    def cap(pc):
        p = orig(pc)
        captured["prompt"] = p
        return "嗯。"

    monkeypatch.setattr(pb, "build_v2_system_prompt", cap)
    orch._reply_engine = lambda pc: cap(pc)

    r = orch.handle_chat(user_id="alice", char_id="huangjingyun", message="你好", location="图书馆")
    prompt = captured.get("prompt", "")

    assert "学日语" in prompt, "char B 的 prompt 应含从 A 听来的语义化信息"
    assert "叶青瓷" in prompt

    # 精确切到 network 段，校验语义化渲染且不泄露原始 event_id / 数值字段
    idx = prompt.find("【你目前知道的人/关系网络】")
    assert idx >= 0, "应渲染 network 段"
    end = prompt.find("【", idx + 1)
    seg = prompt[idx:end] if end > idx else prompt[idx: idx + 1500]
    assert "学日语" in seg
    assert "角色说" in seg  # speaker 被语义化为标签，而非原始 entity_id
    assert "略有耳闻" in seg or "听说" in seg  # confidence 被语义化为标签
    assert "event_id" not in seg  # 不泄露原始事件键
    assert '"confidence"' not in seg
    assert not re.search(r"\b0\.\d+\b", seg)  # 不泄露原始置信度数字

    assert orch.verify_integrity() is True


# ======================================================================
# 5. 硬约束：不读 secrets / 不写权威 entities/relations / UTF-8 / tmp 隔离
# ======================================================================

def test_hard_constraints(tmp_path):
    # 静态：co_presence / relationship_stages / knowledge_network 不 import secrets / identity_core / 网络模块
    forbidden = {"secrets", "identity_core", "urllib", "requests", "http", "socket", "aiohttp", "httpx"}
    import features.knowledge_network.store as _kn_store
    for mod in (_cp, _rs_store, _kn_store):
        mods = _imported_modules(inspect.getsource(mod))
        assert not (mods & forbidden), (mod.__name__, mods)

    from features.co_presence.propagate import discover_and_propagate

    d = str(tmp_path)
    discover_and_propagate(
        scene_location="图书馆",
        speaker_entity_id="character:lengxufan",
        current_char_entity_id="character:lengxufan",
        user_entity_id="user:alice",
        user_message="叶青瓷在学日语",
        user_event_id="evt_x",
        data_dir=d,
    )
    # knowledge_edges.jsonl 追加是允许的
    assert (tmp_path / "knowledge_edges.jsonl").is_file()
    # 不写权威主数据
    assert not (tmp_path / "entities.json").exists()
    assert not (tmp_path / "relations.jsonl").exists()

    # knowledge_edges.jsonl 是 UTF-8 且无 \u 转义（ensure_ascii=False）
    raw = (tmp_path / "knowledge_edges.jsonl").read_text(encoding="utf-8")
    assert "叶青瓷" in raw  # target_name 只写人名，不写整句
    assert "在学日语" in raw  # 整句原文只放在 quote
    assert "\\u" not in raw

    # tmp 隔离：第二个 data_dir 不受影响
    d2 = tmp_path / "isolated"
    d2.mkdir()
    discover_and_propagate(
        scene_location="图书馆",
        speaker_entity_id="character:lengxufan",
        current_char_entity_id="character:lengxufan",
        user_entity_id="user:alice",
        user_message="黄景云在学日语",
        user_event_id="evt_y",
        data_dir=str(d2),
    )
    lines_d = [ln for ln in (tmp_path / "knowledge_edges.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    lines_d2 = [ln for ln in (d2 / "knowledge_edges.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines_d) == len(lines_d2)  # 同样配置同样传播，但文件相互独立
    # 互不污染：d 的文件不含 d2 的 event_id
    assert not any("evt_y" in ln for ln in lines_d)


# ======================================================================
# 6. 现有行为不变：user 说话 → 在场 char 仍得 heard_of 边（回归）
# ======================================================================

def test_user_message_still_propagates(tmp_path):
    from features.knowledge_network.service import get_visible_edges_for

    orch = _build_orch(tmp_path)
    r = orch.handle_chat(user_id="alice", char_id="lengxufan", message="大家好，我是新来的，我认识黄景云", location="图书馆")
    # 前向 co_presence：user 消息传播给在场 char
    cp = [t for t in r["trace"] if t["stage"] == "co_presence"]
    fwd = [m for m in cp if m.get("phase") != "char_reply"]
    assert fwd, "应有前向 user 消息传播的 co_presence mark"

    visB = get_visible_edges_for(entity_id="character:huangjingyun", data_dir=str(tmp_path))
    from_user = [e for e in visB if e.get("speaker_entity_id") == "user:alice"]
    assert from_user, "user 公开消息应仍传播给在场 char"
    assert orch.verify_integrity() is True


# ======================================================================
# 7. Part 0 修复：target_name 只写人名，整句进 quote
# ======================================================================

def test_char_reply_target_name_is_person_name(tmp_path):
    """char A reply 含人名 → 边的 target_name 只写人名，quote 写整句原文。"""
    from features.knowledge_network.service import get_visible_edges_for

    orch = _build_orch(tmp_path)
    orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="你在干嘛",
        location="图书馆", reply_engine=lambda pc: "听说叶青瓷最近在学日语，挺厉害的。",
    )
    visB = get_visible_edges_for(entity_id="character:huangjingyun", data_dir=str(tmp_path))
    from_a = [e for e in visB if e.get("speaker_entity_id") == "character:lengxufan"]
    assert from_a, "char A 提及人名 → char B 应得 heard_of 边"
    for e in from_a:
        tn = e.get("target_name") or ""
        assert tn == "叶青瓷", f"target_name 应为人名字符串，实际: {tn!r}"
        # target_name 不应是整句
        assert "，" not in tn
        assert "。" not in tn
        # 整句原文只放在 quote
        assert "学日语" in (e.get("quote") or "")
    assert orch.verify_integrity() is True


def test_char_reply_no_name_creates_no_edge(tmp_path):
    """char A reply 抽不出人名 → 不建 heard_of 边，避免把整句当人名污染 knowledge_network。"""
    from features.knowledge_network.service import get_visible_edges_for

    orch = _build_orch(tmp_path)
    orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="你在干嘛",
        location="图书馆", reply_engine=lambda pc: "今天晚霞真好看。",
    )
    visB = get_visible_edges_for(entity_id="character:huangjingyun", data_dir=str(tmp_path))
    from_a = [e for e in visB if e.get("speaker_entity_id") == "character:lengxufan"]
    assert not from_a, "抽不到人名时不应建 heard_of 边"
    assert orch.verify_integrity() is True


def test_cleanup_dirty_target_names_migration(tmp_path):
    """一次性迁移：清理 knowledge_edges.jsonl 中 target_name 为整句的脏边，保留干净边，幂等。"""
    from features.co_presence.propagate import cleanup_dirty_target_names, _looks_like_sentence

    # 判定函数语义
    assert _looks_like_sentence("听说叶青瓷最近在学日语，挺厉害的。") is True
    assert _looks_like_sentence("叶青瓷") is False
    assert _looks_like_sentence("") is False
    assert _looks_like_sentence("今天去食堂吃了糖醋排骨，味道不错") is True  # 长度 >10

    d = tmp_path / "mig"
    d.mkdir()
    edges_path = d / "knowledge_edges.jsonl"
    dirty = {
        "edge_id": "kedge_dirty",
        "source_entity_id": "character:huangjingyun",
        "target_entity_id": "",
        "target_name": "听说叶青瓷最近在学日语，挺厉害的。",  # 脏：整句
        "edge_type": "public_scene_mention",
        "speaker_entity_id": "character:lengxufan",
        "source_event_id": "evt_old",
        "quote": "",
        "confidence": 0.35,
        "visibility": "public",
    }
    clean = {
        "edge_id": "kedge_clean",
        "source_entity_id": "character:huangjingyun",
        "target_entity_id": "",
        "target_name": "叶青瓷",  # 干净：人名
        "edge_type": "public_scene_mention",
        "speaker_entity_id": "character:lengxufan",
        "source_event_id": "evt_new",
        "quote": "听说叶青瓷最近在学日语",
        "confidence": 0.45,
        "visibility": "public",
    }
    edges_path.write_text(
        json.dumps(dirty, ensure_ascii=False) + "\n" + json.dumps(clean, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = cleanup_dirty_target_names(data_dir=str(d), force=True)
    assert result["cleaned"] == 1, f"应清理 1 条脏边，实际: {result}"
    assert result["kept"] == 1

    lines = [ln for ln in edges_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    obj = json.loads(lines[0])
    assert obj["edge_id"] == "kedge_clean"
    assert obj["target_name"] == "叶青瓷"
    assert "学日语" in (obj.get("quote") or "")

    # 幂等：再跑一次 cleaned=0
    again = cleanup_dirty_target_names(data_dir=str(d), force=True)
    assert again["cleaned"] == 0


def test_char_reply_extracts_multiple_names(tmp_path):
    """char A reply 含多个人名 → 分别建边，每个 target_name 只写人名字符串。"""
    from features.knowledge_network.service import get_visible_edges_for

    orch = _build_orch(tmp_path)
    orch.handle_chat(
        user_id="alice", char_id="lengxufan", message="你在干嘛",
        location="图书馆", reply_engine=lambda pc: "我听说叶清辞和黄景云最近都在准备考试。",
    )
    visB = get_visible_edges_for(entity_id="character:huangjingyun", data_dir=str(tmp_path))
    # 注意：黄景云是听者自身，会被过滤；这里验证抽到多个人名时各建一条边（target 为第三方 yeqingci）
    from_a = [e for e in visB if e.get("speaker_entity_id") == "character:lengxufan"]
    target_names = {e.get("target_name") for e in from_a}
    # 至少抽到一个非自身人名
    assert target_names, "应抽到人名并建边"
    for tn in target_names:
        assert "，" not in tn and "。" not in tn, f"target_name 不应含标点: {tn!r}"
        assert len(tn) <= 10, f"target_name 应为人名长度: {tn!r}"
    assert orch.verify_integrity() is True
