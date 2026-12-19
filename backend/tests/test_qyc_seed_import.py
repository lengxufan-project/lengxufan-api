# -*- coding: utf-8 -*-
"""Phase 11A：QYC 8 人入库 + 第9人入场 + 初始关系 + secrets 分层 + 新场景 + 镜像参考库。

全部断言基于配置驱动，不写运行时权威 relations.jsonl；每个测试用 tmp_path 隔离，
且在涉及关系写入的断言后调用完整性校验。
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND = os.path.dirname(_HERE)
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

from orchestrator import build_orchestrator  # noqa: E402
from entities import IdentityCore  # noqa: E402

QYC_TEAM = [
    "character:lengxufan", "character:huangjingyun", "character:yeqingci",
    "character:luhuawang", "character:luhuaxi", "character:qinhuxi",
    "character:xiangyunzhou", "character:ranzhaoran",
]
QYC_BARE = [eid.split(":", 1)[1] for eid in QYC_TEAM]
SOFT_PAIRS = [
    ("character:luhuaxi", "character:qinhuxi"),
    ("character:lengxufan", "character:luhuawang"),
    ("character:yeqingci", "character:huangjingyun"),
    ("character:xiangyunzhou", "character:ranzhaoran"),
]
NEW_SCENES = ["天台", "训练场", "档案室", "影区", "接待中心", "潜龙学院"]


def _build(tmp_path):
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.seed_defaults()
    return orch


def _read_pairs(tmp_path):
    path = os.path.join(str(tmp_path), "relationship_stages.json")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("pairs", [])


def _find_pair(pairs, a, b):
    target = {a, b}
    for p in pairs:
        if {p["char_entity_id"], p["user_entity_id"]} == target:
            return p
    return None


def _store(tmp_path):
    from features.relationship_stages.store import RelationshipStageStore
    return RelationshipStageStore(data_dir=str(tmp_path))


def _verify_integrity(tmp_path):
    store = _store(tmp_path)
    for p in _read_pairs(tmp_path):
        a = p.get("char_entity_id")
        b = p.get("user_entity_id")
        if not store.get_pair(a, b):
            return False
    return True


# ---------- Part 2：实体入库与幂等 ----------

def test_seed_entity_counts_and_idempotency(tmp_path):
    orch = _build(tmp_path)
    items = orch.list_entities(limit=200)["items"]
    assert orch.list_entities(limit=200)["total"] == 10
    assert orch.list_entities(entity_type="character", limit=200)["total"] == 8
    ids = {e["entity_id"] for e in items}
    for eid in QYC_TEAM:
        assert eid in ids, eid
    assert "user:demo" in ids
    # 幂等：重复 seed 不增加、不覆盖
    orch.seed_defaults()
    assert orch.list_entities(limit=200)["total"] == 10
    assert orch.list_entities(entity_type="character", limit=200)["total"] == 8


def test_seed_does_not_overwrite_existing_or_delete_added(tmp_path):
    orch = _build(tmp_path)
    # 已存在实体不被覆盖：update_profile 为 merge，re-seed 后标记保留
    orch._entities.update_profile(
        "character:lengxufan", public_attributes={"qyc_test_marker": "kept"}
    )
    orch.seed_defaults()
    pv = orch._entities.public_view("character:lengxufan")
    assert pv["public_attributes"].get("qyc_test_marker") == "kept"
    # 非 seed 的新增实体在 re-seed 后不被删除
    orch._entities.create_entity(
        entity_id="character:qyc_legacy", entity_type="character", name="旧实体探针",
        gender="男",
        identity_core=IdentityCore(real_name="旧实体探针", real_identity="test", source="test"),
        public_attributes={"note": "legacy"},
    )
    n1 = orch.list_entities(limit=200)["total"]
    orch.seed_defaults()
    n2 = orch.list_entities(limit=200)["total"]
    assert n2 == n1
    ids = {e["entity_id"] for e in orch.list_entities(limit=200)["items"]}
    assert "character:qyc_legacy" in ids


# ---------- public_view 不含 secrets ----------

def test_public_view_excludes_secrets(tmp_path):
    orch = _build(tmp_path)
    # 对照基准：seed 实体至少带一条 secret 原文
    raw_secrets = set()
    for eid in QYC_TEAM + ["user:demo"]:
        secs = orch._entities.secret_values(eid) or {}
        for v in secs.values():
            raw_secrets.add(str(v))
    assert raw_secrets, "seed 实体应至少带一条 secret 作为对照基准"
    # 每个 public_view 都不暴露 secrets/identity_core/real_name，也不含任何 secret 原文
    for eid in QYC_TEAM + ["user:demo"]:
        pv = orch._entities.public_view(eid)
        dumped = json.dumps(pv, ensure_ascii=False)
        assert '"secrets"' not in dumped
        assert '"identity_core"' not in dumped
        assert '"real_name"' not in dumped
        for sec in raw_secrets:
            assert sec not in dumped, f"{eid} public_view 泄露 secret 原文: {sec}"


# ---------- Part 3：character_life 富字段 ----------

def test_character_life_all_eight_load_with_rich_fields(tmp_path):
    from features.character_life.config_loader import load_character_life, reset_cache
    reset_cache()
    for bare in QYC_BARE:
        life = load_character_life(bare, force_reload=True)
        assert life.get("goals"), bare
        ep = life["expression_profile"]
        assert ep["action_patterns"], bare
        assert ep["verbal_style_tags"], bare
        assert ep["forbidden_patterns"], bare
        assert ep["speech_length_tendency"] in {"short", "medium", "long"}, bare
    # 核心执念原文对齐
    goals = load_character_life("luhuaxi", force_reload=True)["goals"]
    assert any("让八个人都活着回家" in g for g in goals)
    # 既有约束不被覆盖破坏
    assert load_character_life("lengxufan", force_reload=True)["personality_type"] == "冷静克制型"
    assert load_character_life("huangjingyun", force_reload=True)["personality_type"] == "热情外向型"


# ---------- Part 4：secrets 分层（team_known 不拦截 / personal·hidden 拦截） ----------

def _make_probe(orch):
    orch._entities.create_entity(
        entity_id="character:qyc_probe", entity_type="character", name="探针",
        gender="男",
        identity_core=IdentityCore(real_name="探针", real_identity="test", source="test"),
        secrets={
            "team_fact": "team_known:九人宿舍旧频道K-7全队都知道",
            "priv_fact": "personal:只有自己知道的私钥片段Alpha7",
            "hid_fact": "hidden:无人知晓的暗门编号Z-9",
        },
    )


def test_secret_layering_redaction_map(tmp_path):
    orch = _build(tmp_path)
    _make_probe(orch)
    redacted = orch._redaction_secrets("character:qyc_probe")
    values = {str(v) for v in redacted.values()}
    # team_known 前缀：不进脱敏 map（团队内公开，不拦截）
    assert "九人宿舍旧频道K-7全队都知道" not in values
    # personal / hidden：剥离前缀后进入脱敏 map（会被拦截）
    assert "只有自己知道的私钥片段Alpha7" in values
    assert "无人知晓的暗门编号Z-9" in values


def test_secret_layering_team_known_not_blocked_in_reply(tmp_path):
    orch = _build(tmp_path)
    _make_probe(orch)
    # 仅含 team_known 文本：不被拦截，原文保留
    r_ok = orch.handle_chat(
        user_id="demo", char_id="qyc_probe", message="测试",
        reply_engine=lambda ctx: "九人宿舍旧频道K-7全队都知道，一切正常。",
    )
    assert r_ok["secret_blocked"] is False
    assert "K-7" in r_ok["reply"]
    # 含 personal 完整文本：被拦截，原文被抹除
    r_bad = orch.handle_chat(
        user_id="demo", char_id="qyc_probe", message="测试",
        reply_engine=lambda ctx: "这条消息提到：只有自己知道的私钥片段Alpha7，请注意不要外传。",
    )
    assert r_bad["secret_blocked"] is True
    assert "Alpha7" not in r_bad["reply"]
    # 含 hidden 完整文本：被拦截
    r_hidden = orch.handle_chat(
        user_id="demo", char_id="qyc_probe", message="测试",
        reply_engine=lambda ctx: "这条消息提到：无人知晓的暗门编号Z-9，请注意不要外传。",
    )
    assert r_hidden["secret_blocked"] is True
    assert "Z-9" not in r_hidden["reply"]


# ---------- Part 5：初始关系 28 对（4 close + 24 friend）+ 8 个用户对 ----------

def test_qyc_initial_relations_28_pairs(tmp_path):
    _build(tmp_path)
    pairs = _read_pairs(tmp_path)
    char_char = [
        p for p in pairs
        if p["char_entity_id"].startswith("character:")
        and p["user_entity_id"].startswith("character:")
    ]
    assert len(char_char) == 28, len(char_char)
    close = [p for p in char_char if p["stage"] == "close_friend"]
    friend = [p for p in char_char if p["stage"] == "friend"]
    assert len(close) == 4
    assert len(friend) == 24
    # 4 对软肋精确值
    for a, b in SOFT_PAIRS:
        p = _find_pair(char_char, a, b)
        assert p is not None, (a, b)
        assert p["stage"] == "close_friend"
        assert p["intimacy"] == 60
        assert p["trust"] == 50
    # 一个非软肋的通用 pair：friend/40/30
    generic = _find_pair(char_char, "character:lengxufan", "character:huangjingyun")
    assert generic["stage"] == "friend"
    assert generic["intimacy"] == 40
    assert generic["trust"] == 30
    # 8 个用户对：第9人 onboarding
    user_pairs = [
        p for p in pairs
        if p["user_entity_id"] == "user:demo" or p["char_entity_id"] == "user:demo"
    ]
    assert len(user_pairs) == 8
    for p in user_pairs:
        assert p["stage"] == "friend"
        assert p["intimacy"] == 40
    assert len(pairs) == 36
    assert _verify_integrity(tmp_path) is True


def test_user_ninth_pair_independent_of_internal_pairs(tmp_path):
    _build(tmp_path)
    store = _store(tmp_path)
    internal = store.get_pair("character:lengxufan", "character:huangjingyun")
    user_pair = store.get_pair("character:lengxufan", "user:demo")
    assert internal["pair_id"] != user_pair["pair_id"]
    assert internal["stage"] == "friend"
    assert user_pair["stage"] == "friend"
    # 修改用户对不影响内部对
    store.upsert_pair({
        "pair_id": user_pair["pair_id"],
        "char_entity_id": user_pair["char_entity_id"],
        "user_entity_id": user_pair["user_entity_id"],
        "stage": user_pair["stage"],
        "intimacy": 99,
        "trust": 99,
        "history": user_pair.get("history", []),
    })
    after_internal = store.get_pair("character:lengxufan", "character:huangjingyun")
    after_user = store.get_pair("character:lengxufan", "user:demo")
    assert after_internal["intimacy"] == 40  # 内部不变
    assert after_user["intimacy"] == 99  # 用户对被改
    assert _verify_integrity(tmp_path) is True


# ---------- Part 6：user_codename → 第9人语义 ----------

def test_user_codename_renders_ninth_person(tmp_path):
    from services.prompt_builder import build_v2_system_prompt
    ctx = {
        "character": {"entity_id": "character:lengxufan", "public_attributes": {}},
        "ninth_person_note": "用户是第9人，代号=渡鸦，真名未知，是团队空缺名额的新队友。",
    }
    prompt = build_v2_system_prompt(ctx)
    assert "【第9人】" in prompt
    assert "渡鸦" in prompt
    assert "{{NINTH_PERSON_LINE}}" not in prompt
    # 未注入：不渲染第9人行，且无残留占位符
    prompt2 = build_v2_system_prompt({"character": {"entity_id": "character:lengxufan",
                                                    "public_attributes": {}}})
    assert "【第9人】" not in prompt2
    assert "{{NINTH_PERSON_LINE}}" not in prompt2

    # 端到端：handle_chat 传 user_codename → pipeline 注入 ninth_person_note
    orch = _build(tmp_path)
    captured = {}

    def eng(ctx):
        captured["note"] = str(ctx.get("ninth_person_note") or "")
        return "收到。"

    orch.handle_chat(user_id="demo", char_id="lengxufan", message="你好",
                     user_codename="渡鸦", reply_engine=eng)
    assert "第9人" in captured["note"]
    assert "渡鸦" in captured["note"]
    # 不传 user_codename → 不注入
    captured2 = {}

    def eng2(ctx):
        captured2["note"] = str(ctx.get("ninth_person_note") or "")
        return "嗯。"

    orch.handle_chat(user_id="demo", char_id="lengxufan", message="你好", reply_engine=eng2)
    assert captured2["note"] == ""


# ---------- Part 7：新增 6 个场景 ----------

def test_new_scene_locations_present(tmp_path):
    from features.scenes.config_loader import load_scenes_config
    cfg = load_scenes_config(force_reload=True)
    locs = cfg["locations"]
    for name in NEW_SCENES:
        assert name in locs, name
        loc = locs[name]
        assert loc.get("environment"), name
        assert "info_channels" in loc, name
    # Part 1：307室改为九人宿舍，含第9人空缺名额语义
    env = locs["307室"]["environment"]
    assert "九人宿舍" in env
    assert "第9人" in env


# ---------- Part 8：镜像参考库加载但不自动激活 ----------

def test_mirror_relations_loaded_but_not_activated(tmp_path):
    from features.qyc_seed.config_loader import load_qyc_mirror_relations
    mirrors = load_qyc_mirror_relations()["mirrors"]
    assert len(mirrors) == 8
    mirror_ids = {m["mirror_id"] for m in mirrors}
    mirror_names = {m["name"] for m in mirrors}
    orch = _build(tmp_path)
    items = orch.list_entities(limit=200)["items"]
    entity_ids = {e["entity_id"] for e in items}
    entity_names = {e.get("name") for e in items if e.get("name")}
    assert not (entity_ids & mirror_ids)
    assert not (entity_names & mirror_names)
    # 关系中不应出现任何镜像参与方
    pairs = _read_pairs(tmp_path)
    participants = set()
    for p in pairs:
        participants.add(p["char_entity_id"])
        participants.add(p["user_entity_id"])
    assert not (participants & mirror_ids)
    for m in mirrors:
        assert m["mirror_id"] not in participants
