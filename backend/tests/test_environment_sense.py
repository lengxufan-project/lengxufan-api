# -*- coding: utf-8 -*-
"""environment_sense 最小 MVP 测试 —— 覆盖 7 项硬约束。"""
import ast
import inspect
import json
import os
import re
from contextlib import contextmanager

import pytest

import features.environment_sense.config_loader as _es_cl
import features.environment_sense.service as _es_svc
import features.environment_sense.store as _es_store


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


@contextmanager
def patched_config(tmp_path, data):
    """临时把配置文件指向 tmp_path 下的一份 JSON；退出后恢复真实配置与缓存。"""
    p = tmp_path / "environment_sense.json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    old_path = _es_cl._CFG_PATH
    _es_cl._CFG_PATH = str(p)
    _es_cl._cache = None
    try:
        yield _es_cl.load_environment_config()
    finally:
        _es_cl._CFG_PATH = old_path
        _es_cl._cache = None
        _es_cl.load_environment_config()  # 恢复真实缓存


class _FakeEvents:
    """记录 append_event 调用，不写任何文件。"""

    def __init__(self):
        self.calls = []

    def append_event(self, **kwargs):
        self.calls.append(kwargs)


# ======================================================================
# 1. 配置加载 + 缺文件安全回退
# ======================================================================

def test_config_load_and_missing_file_fallback(tmp_path):
    # 部分配置 → 与默认合并
    with patched_config(tmp_path, {"enabled": False, "update_every_n_turns": 7}) as cfg:
        assert cfg["enabled"] is False
        assert cfg["update_every_n_turns"] == 7
        # 默认字段仍存在（合并，不丢失）
        assert cfg["defaults"]["season"] in ("spring", "summer", "autumn", "winter")
        assert isinstance(cfg["weather_cycle"], dict)

    # 缺文件 → 回退内置默认（可识别的缺失状态：enabled 默认 true）
    p = tmp_path / "nope"
    _es_cl._CFG_PATH = str(p / "x.json")
    _es_cl._cache = None
    try:
        cfg = _es_cl.load_environment_config()
        assert cfg["enabled"] is True
        assert cfg["update_every_n_turns"] == 3
        assert cfg["defaults"]["weather"] == "sunny"
    finally:
        _es_cl._cache = None
        _es_cl.load_environment_config()

    # 损坏文件 → 回退默认，不抛错
    bad = tmp_path / "bad.json"
    bad.write_text("{not valid json", encoding="utf-8")
    _es_cl._CFG_PATH = str(bad)
    _es_cl._cache = None
    try:
        cfg = _es_cl.load_environment_config()
        assert cfg["enabled"] is True
    finally:
        _es_cl._cache = None
        _es_cl.load_environment_config()


# ======================================================================
# 2. advance：scene 变化 / 达到 N 轮更新；同一状态不重复写事件
# ======================================================================

def test_advance_updates_on_change_and_no_duplicate_event(tmp_path):
    fake = _FakeEvents()
    # N=1，每轮都更新；weather 交替变化 → 每次真实变化都写事件
    cfg_data = {
        "update_every_n_turns": 1,
        "emit_event_on_change": True,
        "allow_external_override": False,
        "time_period_cycle": [],  # 固定 time_period，避免干扰 weather 变化判定
        "weather_cycle": {"spring": ["sunny", "rainy", "sunny", "rainy"]},
    }
    with patched_config(tmp_path, cfg_data):
        env0, c0 = _es_svc.advance_environment(
            {"location": "307室"}, turn=0, data_dir=str(tmp_path), events_service=fake
        )
        assert c0 is True and env0["weather"] == "sunny"
        env1, c1 = _es_svc.advance_environment(
            {"location": "307室"}, turn=1, data_dir=str(tmp_path), events_service=fake
        )
        assert c1 is True and env1["weather"] == "rainy"
        env2, c2 = _es_svc.advance_environment(
            {"location": "307室"}, turn=2, data_dir=str(tmp_path), events_service=fake
        )
        assert c2 is True and env2["weather"] == "sunny"
        # 三轮三次真实变化 → 三个 env_changed 事件
        assert len(fake.calls) == 3
        for call in fake.calls:
            assert call["action_type"] == "env_changed"
            payload = call["payload"]
            # payload 只含标签：天气/温度等不得是纯数字精确值（location "307室" 含数字属合法）
            for v in payload.values():
                assert re.fullmatch(r"\d+", str(v)) is None, v

        # 同一状态重复调用 → 不重复写事件（同 turn 再调一次，weather 仍 sunny）
        _es_svc.advance_environment(
            {"location": "307室"}, turn=2, data_dir=str(tmp_path), events_service=fake
        )
        assert len(fake.calls) == 3  # 仍是 3，未重复

    # 常量 cycle：达到 N 轮但状态没变 → 不写事件
    fake2 = _FakeEvents()
    cfg_data2 = {
        "update_every_n_turns": 1,
        "emit_event_on_change": True,
        "time_period_cycle": [],
        "weather_cycle": {"spring": ["sunny", "sunny", "sunny"]},
    }
    d2 = tmp_path / "d2"
    with patched_config(tmp_path, cfg_data2):
        _es_svc.advance_environment({"location": "307室"}, turn=0, data_dir=str(d2), events_service=fake2)
        _es_svc.advance_environment({"location": "307室"}, turn=1, data_dir=str(d2), events_service=fake2)
        _es_svc.advance_environment({"location": "307室"}, turn=2, data_dir=str(d2), events_service=fake2)
        # 只有首次（空→sunny）算变化，之后状态不变 → 仅 1 个事件
        assert len(fake2.calls) == 1

    # emit_event_on_change=false → 永远不写事件
    fake3 = _FakeEvents()
    d3 = tmp_path / "d3"
    with patched_config(tmp_path, {"update_every_n_turns": 1, "emit_event_on_change": False,
                                   "weather_cycle": {"spring": ["sunny", "rainy"]},
                                   "time_period_cycle": []}):
        for t in range(4):
            _es_svc.advance_environment({"location": "307室"}, turn=t, data_dir=str(d3), events_service=fake3)
        assert fake3.calls == []


# ======================================================================
# 3. render_environment_notes 语义化，无精确温度数字
# ======================================================================

def test_render_semantic_no_exact_numbers(tmp_path):
    # 空 → 空串
    assert _es_svc.render_environment_notes({}) == ""
    assert _es_svc.render_environment_notes(None) == ""

    with patched_config(tmp_path, {}):
        env, _ = _es_svc.advance_environment({"location": "307室"}, turn=0, data_dir=str(tmp_path))
        text = _es_svc.render_environment_notes(env)
        assert isinstance(text, str) and text.strip()
        # 铁律：不出现任何数字（精确温度/气象数值）
        assert not re.search(r"\d", text), text

        # outdoor 场景也无数字
        env2, _ = _es_svc.advance_environment({"location": "天台"}, turn=0, data_dir=str(tmp_path))
        text2 = _es_svc.render_environment_notes(env2)
        assert text2.strip()
        assert not re.search(r"\d", text2), text2


# ======================================================================
# 4. environment_override 仅在 allow_external_override=true 时生效，且不发起网络请求
# ======================================================================

def test_override_gating_and_no_network(tmp_path):
    # 静态：service / store / config_loader 不 import 任何网络模块
    network_modules = {"urllib", "requests", "http", "socket", "aiohttp", "httpx"}
    for mod in (_es_svc, _es_store, _es_cl):
        mods = _imported_modules(inspect.getsource(mod))
        assert not (mods & network_modules), (mod.__name__, mods)

    d = tmp_path / "gated"
    # allow=false → override 被忽略
    with patched_config(tmp_path, {"allow_external_override": False, "time_period_cycle": []}):
        env, _ = _es_svc.advance_environment(
            {"location": "307室"}, turn=0, data_dir=str(d),
            override={"weather": "snowy", "season": "winter"},
        )
        assert env["weather"] != "snowy"
        assert env["source"] != "override"

    # allow=true → override 生效（仍不访问网络）
    with patched_config(tmp_path, {"allow_external_override": True, "time_period_cycle": []}):
        env, _ = _es_svc.advance_environment(
            {"location": "307室"}, turn=0, data_dir=str(d),
            override={"weather": "snowy", "temperature_band": "cold"},
        )
        assert env["weather"] == "snowy"
        assert env["temperature_band"] == "cold"
        assert env["source"] == "override"
        # 未知字段不透传
        env2, _ = _es_svc.advance_environment(
            {"location": "307室"}, turn=0, data_dir=str(d),
            override={"weather": "rainy", "evil_field": "should_not_appear"},
        )
        assert "evil_field" not in env2


# ======================================================================
# 5. prompt 注入 {{ENVIRONMENT_LINE}}，无残余占位符，铁律包含指定语句
# ======================================================================

def test_prompt_environment_line_injection():
    from services.prompt_builder import _build_environment_block, build_v2_system_prompt

    # 单元：空不渲染
    assert _build_environment_block("") == ""

    block = _build_environment_block("屋里有点凉，夜里")
    assert "环境感知" in block
    assert "屋里有点凉" in block
    assert "不知道用户现实所在地的实时天气" in block

    # 端到端渲染：占位符被替换，无残余，无精确数字出现在环境段
    context = {
        "character": {"name": "冷旭帆", "entity_id": "character:lengxufan",
                      "public_attributes": {"speech_style": "克制"}},
        "user": {"name": "访客"},
        "scene": {"location": "307室"},
        "beliefs": [],
        "memories": [],
        "environment_notes": "屋里有点凉，夜里，安静",
    }
    prompt = build_v2_system_prompt(context)
    assert "{{ENVIRONMENT_LINE}}" not in prompt
    assert "环境感知" in prompt
    assert "不知道用户现实所在地的实时天气" in prompt
    # 环境段内不得出现数字
    idx = prompt.find("【环境感知")
    if idx >= 0:
        end = prompt.find("铁律", idx)
        seg = prompt[idx:end if end >= 0 else idx + 200]
    else:
        seg = ""
    assert not re.search(r"\d", seg), seg

    # 无 notes → 不渲染该段，占位符也被清掉
    context2 = dict(context)
    context2["environment_notes"] = ""
    prompt2 = build_v2_system_prompt(context2)
    assert "{{ENVIRONMENT_LINE}}" not in prompt2
    assert "【环境感知" not in prompt2


# ======================================================================
# 6. 硬约束：不读 secrets / 不写 entities/relations / UTF-8 / tmp 隔离
# ======================================================================

def test_hard_constraints(tmp_path):
    # 静态：service / store 不 import secrets / identity_core
    for mod in (_es_svc, _es_store):
        mods = _imported_modules(inspect.getsource(mod))
        assert "secrets" not in mods, mods
        assert "identity_core" not in mods, mods

    a = tmp_path / "a"
    with patched_config(tmp_path, {}):
        env, _ = _es_svc.advance_environment({"location": "307室"}, turn=0, data_dir=str(a))
    # 环境快照落盘
    assert (a / "environment_sense.json").is_file()
    # 不写权威主数据
    assert not (a / "entities.json").exists()
    assert not (a / "relations.jsonl").exists()
    # 不写 events（默认 events_service=None）
    assert not (a / "events.jsonl").exists()

    # UTF-8 ensure_ascii=False：中文标签原样落盘，无 \u 转义
    raw = (a / "environment_sense.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    assert data["location"] == "307室"
    assert "\\u" not in raw
    # 文件可被 UTF-8 解码（非 latin-1 乱码）
    assert "307室" in raw

    # tmp 隔离：不同 data_dir 互不影响
    b = tmp_path / "b"
    with patched_config(tmp_path, {"allow_external_override": True}):
        _es_svc.advance_environment(
            {"location": "图书馆"}, turn=5, data_dir=str(b), override={"weather": "rainy"},
        )
    data_b = json.loads((b / "environment_sense.json").read_text(encoding="utf-8"))
    assert data_b["location"] == "图书馆"
    # a 未被 b 污染
    data_a = json.loads((a / "environment_sense.json").read_text(encoding="utf-8"))
    assert data_a["location"] == "307室"


# ======================================================================
# 7. e2e：两轮 handle_chat trace 含 environment_sense + verify_integrity
# ======================================================================

def test_e2e_two_rounds_trace_and_integrity(tmp_path):
    from orchestrator import build_orchestrator

    _es_cl.reload_environment_config()
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.init_identity(user_id="alice", char_id="lengxufan", name="Alice")

    r1 = orch.handle_chat(user_id="alice", char_id="lengxufan", message="在吗")
    marks1 = [t for t in (r1.get("trace") or []) if t.get("stage") == "environment_sense"]
    assert marks1, "第一轮 trace 缺少 environment_sense mark"
    m1 = marks1[-1]
    assert isinstance(m1.get("weather"), str) and m1["weather"]
    assert isinstance(m1.get("temperature_band"), str) and m1["temperature_band"]
    assert m1.get("changed") is True  # 首次初始化算变化
    assert m1.get("source") in ("cycle", "config", "override")
    # trace 只给标签，不暴露精确数字
    assert not re.search(r"\d", str(m1.get("weather")))
    assert not re.search(r"\d", str(m1.get("temperature_band")))

    # 第二轮换地点 → 触发更新
    r2 = orch.handle_chat(user_id="alice", char_id="lengxufan", message="去图书馆", location="图书馆")
    marks2 = [t for t in (r2.get("trace") or []) if t.get("stage") == "environment_sense"]
    assert marks2
    m2 = marks2[-1]
    assert m2.get("changed") is True  # location 变化
    assert m2.get("weather")  # 仍有标签

    # 环境快照落盘且可解析
    snap_path = tmp_path / "environment_sense.json"
    assert snap_path.is_file()
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    assert snap["location"] == "图书馆"
    assert snap["source"] in ("cycle", "config", "override")

    # 哈希链未被污染
    assert orch.verify_integrity() is True
