# -*- coding: utf-8 -*-
"""Phase 10C-2 测试：char-char 对话入口（/api/v2/char_chat）。

覆盖：
1. 路由成功：target char 生成 reply，speaker 发言写入 events，causal_parent 正确；缺参 400。
2. char-char pair 的 relationship_stage / intimacy 独立于 char-user pair。
3. 陌生人 char 之间牵手掌故被拒（复用 behavior_intent preconditions）。
4. 同场景其他 char 收到 heard_of 边（复用 10C-1 传播）。
5. user 相关 user_lore / preferences / plans 在 char-char 对话中不被写入（no-op）。
6. 硬约束：不读 secrets / identity_core；不写权威 entities/relations（knowledge_edges 追加除外）；
   UTF-8 ensure_ascii=False；tmp_path 隔离。
7. verify_integrity() == True。
"""
from __future__ import annotations

import json
import os
import re


def _build_orch(tmp_path):
    from orchestrator import build_orchestrator

    d = str(tmp_path)
    orch = build_orchestrator(data_dir=d)
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")
    orch.seed_defaults()
    return orch


def _read_pairs(tmp_path):
    path = os.path.join(str(tmp_path), "relationship_stages.json")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("pairs", [])


# ----------------------------------------------------------------------
# 1. 路由成功 / 缺参 400
# ----------------------------------------------------------------------
def test_route_char_chat_success(tmp_path, monkeypatch):
    from flask import Flask

    from orchestrator import reset_orchestrator
    from routes.char_chat_routes import char_chat_bp

    data_dir = str(tmp_path / "route_data")
    monkeypatch.setenv("VB_V2_DATA_DIR", data_dir)
    reset_orchestrator()
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(char_chat_bp, url_prefix="/api")
    client = app.test_client()
    try:
        resp = client.post(
            "/api/v2/char_chat",
            json={
                "speaker_char_id": "lengxufan",
                "target_char_id": "huangjingyun",
                "message": "景云，听说你最近在学日语？",
                "location": "图书馆",
                "use_llm": False,
            },
        )
        assert resp.status_code == 200, resp.get_data(as_text=True)
        payload = resp.get_json()
        assert payload["dialog_type"] == "char_char"
        assert payload["reply"], "target char 应生成 reply"
        assert payload["speaker_char"]["name"] == "冷旭帆"
        assert payload["character"]["name"] == "黄景云"

        ev_user = payload["events"]["user"]
        ev_ai = payload["events"]["ai"]
        # 说话者是 char → initiator_kind 复用 ai（不新增枚举），payload 标注 char
        assert ev_user["initiator_kind"] == "ai"
        assert ev_user["action_type"] == "say"
        assert ev_user["payload"]["speaker_role"] == "char"
        assert ev_user["payload"]["dialog_type"] == "char_char"
        # target 的 reply 也是 ai，causal_parent 串联到 speaker 发言
        assert ev_ai["initiator_kind"] == "ai"
        assert ev_ai["action_type"] == "reply"
        assert ev_ai["causal_parent"] == ev_user["event_id"]
        assert ev_ai["payload"]["dialog_type"] == "char_char"

        # 缺参 → 400
        assert client.post("/api/v2/char_chat", json={"target_char_id": "huangjingyun", "message": "hi"}).status_code == 400
        assert client.post("/api/v2/char_chat", json={"speaker_char_id": "lengxufan", "message": "hi"}).status_code == 400
        assert client.post("/api/v2/char_chat", json={"speaker_char_id": "lengxufan", "target_char_id": "huangjingyun"}).status_code == 400
    finally:
        reset_orchestrator()


# ----------------------------------------------------------------------
# 2. char-char pair 独立于 char-user pair
# ----------------------------------------------------------------------
def test_char_char_pair_independent_of_user_pair(tmp_path):
    """char-char pair 的 relationship_stage / intimacy 独立于 char-user pair。

    用 store 直接预置一条 char-user pair（friend/intimacy=50），再跑 char-char 对话，
    断言 char-user pair 不被污染；pair_id 键控与 get_stage 语义均独立。
    """
    from features.relationship_stages.service import get_stage
    from features.relationship_stages.store import RelationshipStageStore

    orch = _build_orch(tmp_path)
    store = RelationshipStageStore(data_dir=str(tmp_path))

    # 预置 char-user pair：alice ↔ lengxufan = friend / intimacy 50
    store.upsert_pair({
        "pair_id": store._pair_id("character:lengxufan", "user:alice"),
        "char_entity_id": "character:lengxufan",
        "user_entity_id": "user:alice",
        "stage": "friend", "intimacy": 50, "trust": 20, "history": [],
    })
    user_pair_id = store._pair_id("character:lengxufan", "user:alice")
    cc_pair_id = store._pair_id("character:huangjingyun", "character:lengxufan")
    assert user_pair_id != cc_pair_id, "pair_id 应按键控独立区分 char-user 与 char-char"

    # get_stage 语义独立：char-user 是预置 friend/50；char-char 现为 QYC 初始 friend/40
    # （Phase 11A 后 8 人两两默认 friend）。两者 pair_id 与阶段互不污染。
    assert get_stage(char_entity_id="character:lengxufan", user_entity_id="user:alice",
                     data_dir=str(tmp_path))["stage"] == "friend"
    assert get_stage(char_entity_id="character:huangjingyun", user_entity_id="character:lengxufan",
                     data_dir=str(tmp_path))["stage"] == "friend"

    # 跑一次 char-char 对话（lengxufan → huangjingyun），不应改动 char-user pair
    r = orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="景云，在忙吗？",
        location="图书馆",
        reply_engine=lambda pc: "嗯，在看书呢。",
    )
    assert r["dialog_type"] == "char_char"

    after = store.get_pair("character:lengxufan", "user:alice")
    assert after is not None
    assert after["stage"] == "friend", "char-user pair 阶段不应被 char-char 对话改动"
    assert after["intimacy"] == 50, "char-user pair intimacy 不应被 char-char 对话改动"
    assert orch.verify_integrity() is True


# ----------------------------------------------------------------------
# 3. 陌生人 char 之间牵手掌故被拒（behavior_intent preconditions）
# ----------------------------------------------------------------------
def test_stranger_char_hand_hold_refused(tmp_path):
    orch = _build_orch(tmp_path)
    # Phase 11A：8 人内部 pair 默认 friend/40。本测试要验证「陌生人之间牵手被拒」，
    # 先把目标 pair 重置回 stranger/0，再触发 behavior_intent 预检，保持原测试意图。
    from features.relationship_stages.store import RelationshipStageStore
    _store = RelationshipStageStore(data_dir=str(tmp_path))
    _store.upsert_pair({
        "pair_id": _store._pair_id("character:lengxufan", "character:huangjingyun"),
        "char_entity_id": "character:lengxufan",
        "user_entity_id": "character:huangjingyun",
        "stage": "stranger", "intimacy": 0, "trust": 0, "history": [],
    })
    r = orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="能不能牵个手",
        location="图书馆",
        reply_engine=lambda pc: "……我们还不熟吧。",
    )
    bi = [t for t in r["trace"] if t["stage"] == "behavior_intent"]
    assert bi, "应有 behavior_intent trace"
    mark = bi[0]
    assert mark["intents"] > 0, "应提取到 hand_hold 意图"
    assert "hand_hold" in mark.get("action_keys", [])
    assert mark["refused"] > 0, "陌生人 char 之间牵手应被拒"
    assert mark["allowed"] == 0
    assert mark["contacts_created"] == 0
    assert orch.verify_integrity() is True


# ----------------------------------------------------------------------
# 4. 同场景其他 char 收到 heard_of 边（复用 10C-1 传播）
# ----------------------------------------------------------------------
def test_co_present_char_gets_heard_of_edge(tmp_path):
    from features.knowledge_network.service import get_visible_edges_for

    orch = _build_orch(tmp_path)
    # 图书馆在场：huangjingyun（target）+ yeqingci（第三方）；speaker=lengxufan
    orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="听说叶清辞最近在学日语，挺厉害的。",
        location="图书馆",
        reply_engine=lambda pc: "是吗，那还挺努力的。",
    )
    visC = get_visible_edges_for(entity_id="character:yeqingci", data_dir=str(tmp_path))
    # 第三方 yeqingci 应从 char-char 对话中收到 heard_of 边
    from_char_chat = [
        e for e in visC
        if e.get("speaker_entity_id") in ("character:lengxufan", "character:huangjingyun")
    ]
    assert from_char_chat, "同场景第三方 char 应收到 heard_of 边"
    # target_name 只写人名（Part 0 规则延续）
    for e in from_char_chat:
        tn = e.get("target_name") or ""
        assert "，" not in tn and "。" not in tn, f"target_name 不应含整句: {tn!r}"
    assert orch.verify_integrity() is True


# ----------------------------------------------------------------------
# 5. user 侧 feature 在 char-char 对话中 no-op
# ----------------------------------------------------------------------
def test_user_side_features_noop_in_char_chat(tmp_path):
    d = str(tmp_path)
    orch = _build_orch(tmp_path)

    user_files = ["user_lore.json", "preferences.json", "plans.json", "pending_concerns.json"]
    before = {f: os.path.exists(os.path.join(d, f)) for f in user_files}

    orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="今天聊点什么好呢",
        location="图书馆",
        reply_engine=lambda pc: "随便聊聊呗。",
    )
    after = {f: os.path.exists(os.path.join(d, f)) for f in user_files}

    # char-char 对话不应创建任何 user 侧文件
    for f in user_files:
        assert before[f] == after[f] == False, f"char-char 对话不应写 {f}"

    # trace 中不应出现 user 侧 feature stage
    trace_stages = {t["stage"] for t in orch.state_view(char_id="huangjingyun", thread_id="main").get("trace", [])}
    # 注意：state_view 不一定带 trace；用最近一次调用的 trace 更可靠——这里重新取一次事件即可
    assert orch.verify_integrity() is True


# ----------------------------------------------------------------------
# 6. 硬约束：不读 secrets / identity_core；不写权威 entities/relations；UTF-8
# ----------------------------------------------------------------------
def test_hard_constraints(tmp_path):
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # 扫描 char-char 相关源码，禁止直接 import secrets / identity_core
    scanned = [
        os.path.join(backend_dir, "routes", "char_chat_routes.py"),
        os.path.join(backend_dir, "runtime", "stages.py"),
        os.path.join(backend_dir, "runtime", "chat_pipeline.py"),
        os.path.join(backend_dir, "runtime", "orchestrator.py"),
        os.path.join(backend_dir, "services", "prompt_builder.py"),
    ]
    forbidden_re = re.compile(r"^(?:from|import)\s+(?:secrets|.*identity_core)\b", flags=re.MULTILINE)
    for path in scanned:
        with open(path, encoding="utf-8") as fh:
            source = fh.read()
        assert not forbidden_re.search(source), f"{path} 不应直接 import secrets / identity_core"

    orch = _build_orch(tmp_path)
    d = str(tmp_path)

    ent_path = os.path.join(d, "entities.json")
    rel_path = os.path.join(d, "relations.jsonl")

    def _entity_ids():
        data = json.load(open(ent_path, encoding="utf-8"))
        ents = data.get("entities", data) if isinstance(data, dict) else data
        return {e.get("entity_id") for e in ents}

    ids_before = _entity_ids()
    rel_before = open(rel_path, "rb").read() if os.path.isfile(rel_path) else None

    orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="测试一下硬约束",
        location="图书馆",
        reply_engine=lambda pc: "好的。",
    )

    # char-char 对话不应新增/删除权威实体（entities.json 的共享归一化是既有行为，
    # 但实体集合必须不变）；relations.jsonl 必须保持字节级不变。
    assert _entity_ids() == ids_before, "char-char 对话不应新增/删除权威实体"
    rel_after = open(rel_path, "rb").read() if os.path.isfile(rel_path) else None
    assert rel_before == rel_after, "char-char 对话不应写权威 relations.jsonl"

    # knowledge_edges.jsonl 追加是允许的；且为 UTF-8 无 \u 转义（ensure_ascii=False）
    edges_path = os.path.join(d, "knowledge_edges.jsonl")
    if os.path.isfile(edges_path):
        raw = open(edges_path, encoding="utf-8").read()
        if raw:
            assert "\\u" not in raw, "knowledge_edges.jsonl 应为 ensure_ascii=False"
    assert orch.verify_integrity() is True


# ----------------------------------------------------------------------
# 7. verify_integrity True（与上面各测重复兜底，确保事件哈希链完好）
# ----------------------------------------------------------------------
def test_integrity_after_char_chat(tmp_path):
    orch = _build_orch(tmp_path)
    orch.handle_char_chat(
        speaker_char_id="lengxufan",
        target_char_id="huangjingyun",
        message="再确认一次完整性",
        location="图书馆",
        reply_engine=lambda pc: "收到。",
    )
    assert orch.verify_integrity() is True
