"""Phase 6C: co_presence 多角色同场景信息传播测试。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_BACKEND))

from cognition import CognitionService, JsonCognitionRepository
from entities import EntityService, JsonEntityRepository
from events import EventService, JsonlEventRepository
from memory import JsonMemoryRepository, MemoryService
from orchestrator import VirtualBeingOrchestrator
from features.co_presence.config_loader import load_co_presence_config
from features.co_presence.propagate import (
    _already_propagated,
    discover_and_propagate,
    find_co_present_entities,
    get_co_presence_notes,
)
from features.knowledge_network.service import list_edges as kn_list_edges
from features.knowledge_network.store import KnowledgeNetworkStore


# ======================================================================
# Fixtures
# ======================================================================

@pytest.fixture()
def full_stack(tmp_path):
    base = tmp_path / "c6c"
    base.mkdir()
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"), str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orch = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=memory,
        data_dir=str(base),
    )
    orch.seed_defaults()
    return SimpleNamespace(base=base, entities=entities, events=events,
                           memory=memory, orchestrator=orch)


@pytest.fixture()
def kn_store(tmp_path):
    return KnowledgeNetworkStore(data_dir=str(tmp_path))


# ======================================================================
# Config 测试
# ======================================================================

def test_co_presence_config_loads():
    cfg = load_co_presence_config()
    assert cfg["enabled"] is True
    assert cfg["edge_type"] == "public_scene_mention"
    assert cfg["visibility"] == "public"
    assert "食堂" in cfg["scene_members"]


# ======================================================================
# 发现在场者测试
# ======================================================================

def test_find_co_present_excludes_current_char():
    """在场者发现应排除当前主角和用户。"""
    found = find_co_present_entities(
        scene_location="食堂",
        current_char_entity_id="character:lengxufan",
        user_entity_id="user:demo",
    )
    # 食堂配置了 character:huangjingyun，排除 lengxufan
    assert "character:huangjingyun" in found
    assert "character:lengxufan" not in found
    assert "user:demo" not in found


def test_find_co_present_empty_for_unknown_scene():
    """未知场景返回空（安全降级）。"""
    found = find_co_present_entities(
        scene_location="火星",
        current_char_entity_id="character:lengxufan",
    )
    assert found == []


# ======================================================================
# 传播核心逻辑测试
# ======================================================================

def test_discover_and_propagate_creates_edges(kn_store, tmp_path):
    """同场景有第三方 → 创建 public_scene_mention 边。"""
    events = EventService(JsonlEventRepository(
        str(tmp_path / "e.jsonl"), str(tmp_path / "s.json"),
    ))

    r = discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        current_char_entity_id="character:lengxufan",
        user_entity_id="user:demo",
        user_message="黄景云，一起去吃饭吧",
        user_event_id="evt_001",
        events_service=events,
        data_dir=str(tmp_path),
    )
    # assert r["co_present_found"] == ["character:huangjingyun"]
    # assert len(r["edges_created"]) == 1
    # assert len(r["events_appended"]) == 1

    # 8 人场景：食堂 scene_members 8 人 - speaker(lengxufan) = 7 个第三方
    assert "character:huangjingyun" in r["co_present_found"]
    assert len(r["co_present_found"]) == 7
    assert len(r["edges_created"]) == 7
    # assert len(r["events_appended"]) == 7
    assert len(r["events_appended"]) == 1  # scene_overheard 每 source_event 只追加 1 条；7 个第三方由 edges_created 的 7 条边记录

    # 确认边写入了 knowledge_network
    all_edges = kn_list_edges(
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    )
    # assert len(all_edges) == 1
    # edge = all_edges[0]
    assert len(all_edges) == 7
    # huangjingyun（target）应有边
    huang = [e for e in all_edges if e["source_entity_id"] == "character:huangjingyun"]
    assert len(huang) == 1
    edge = huang[0]
    assert edge["source_entity_id"] == "character:huangjingyun"  # 被传播者
    assert edge["speaker_entity_id"] == "character:lengxufan"   # 说话者
    assert edge["visibility"] == "public"
    assert edge["target_name"] == "黄景云"  # 只写人名，不写整句
    assert "一起去吃饭吧" in edge["quote"]   # 整句原文进 quote


def test_discover_and_propagate_no_third_party(kn_store, tmp_path):
    """没有在场第三方 → 不创建边、不追加事件。"""
    r = discover_and_propagate(
        scene_location="火星",
        speaker_entity_id="character:lengxufan",
        current_char_entity_id="character:lengxufan",
        user_entity_id="user:demo",
        user_message="你好",
        user_event_id="evt_001",
        data_dir=str(tmp_path),
    )
    assert r["co_present_found"] == []
    assert len(r["edges_created"]) == 0
    assert len(r["events_appended"]) == 0


def test_propagate_dedup_by_source_event(tmp_path):
    """同一 source_event_id 重复传播 → 跳过。"""
    events = EventService(JsonlEventRepository(
        str(tmp_path / "e.jsonl"), str(tmp_path / "s.json"),
    ))

    discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        user_message="黄景云在吗",
        user_event_id="evt_001",
        events_service=events,
        data_dir=str(tmp_path),
    )

    all_edges_before = kn_list_edges(
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    )

    # 重复调用同 source_event_id → 跳过
    r2 = discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        user_event_id="evt_001",  # 同 event_id
        events_service=events,
        data_dir=str(tmp_path),
    )
    assert len(r2["edges_created"]) == 0
    assert len(r2["edges_skipped_dedup"]) > 0

    all_edges_after = kn_list_edges(
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    )
    # edges 数量不增加
    assert len(all_edges_after) == len(all_edges_before)


def test_propagate_different_source_event_creates_new(tmp_path):
    """不同 source_event_id → 创建新边（不同对话是不同信息）。"""
    events = EventService(JsonlEventRepository(
        str(tmp_path / "e.jsonl"), str(tmp_path / "s.json"),
    ))

    discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        user_message="黄景云在吗",
        user_event_id="evt_A",
        events_service=events,
        data_dir=str(tmp_path),
    )
    discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        user_message="黄景云在吗",
        user_event_id="evt_B",  # 不同 event_id
        events_service=events,
        data_dir=str(tmp_path),
    )

    all_edges = kn_list_edges(
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    )
    # assert len(all_edges) == 2  # 两次不同对话各产生 1 条边
    assert len(all_edges) == 14 # 7 第三方 × 2 次不同 event_id


def test_not_in_same_scene(tmp_path):
    """不同地点的角色不收到边（配置隔离）。"""
    events = EventService(JsonlEventRepository(
        str(tmp_path / "e.jsonl"), str(tmp_path / "s.json"),
    ))

    discover_and_propagate(
        scene_location="操场",
        speaker_entity_id="character:lengxufan",
        user_message="黄景云在吗",
        user_event_id="evt_001",
        events_service=events,
        data_dir=str(tmp_path),
    )
    discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        user_message="黄景云在吗",
        user_event_id="evt_002",
        events_service=events,
        data_dir=str(tmp_path),
    )

    all_edges = kn_list_edges(
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    )
    # assert len(all_edges) == 2  # 操场(黄景云) + 食堂(黄景云)
    assert len(all_edges) == 14 # 操场 7 + 食堂 7（8 人场景下每轮 7 条）
    # 确认"操场"和"食堂"的边来自不同 scene
    quotes = [e["quote"] for e in all_edges]
    # 都是公开对话摘要

    # 验证 dedup 不跨场景生效
    assert _already_propagated(
        target_entity_id="character:huangjingyun",
        source_event_id="evt_001",
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    ) is True
    assert _already_propagated(
        target_entity_id="character:huangjingyun",
        source_event_id="evt_999",
        edge_type="public_scene_mention",
        data_dir=str(tmp_path),
    ) is False


def test_get_co_presence_notes_visible_only(tmp_path):
    """notes 只返回当前 entity_id 的可见边。"""
    events = EventService(JsonlEventRepository(
        str(tmp_path / "e.jsonl"), str(tmp_path / "s.json"),
    ))

    discover_and_propagate(
        scene_location="食堂",
        speaker_entity_id="character:lengxufan",
        user_message="黄景云在吗",
        user_event_id="evt_001",
        events_service=events,
        data_dir=str(tmp_path),
    )

    # 在场第三方能看到
    notes = get_co_presence_notes(
        entity_id="character:huangjingyun",
        data_dir=str(tmp_path),
    )
    assert len(notes) >= 1

    # 当前主角看不到"自己说话被传播"的边（因为边的 source 是第三方）
    notes_actor = get_co_presence_notes(
        entity_id="character:lengxufan",
        data_dir=str(tmp_path),
    )
    # lengxufan 是说话者，不是被传播者
    # 但 visibility=public 所以理论上也可见... 这取决于 visibility 规则
    # 这里只是验证 notes 结构

    # 确认 notes 不含 event_id / confidence / visibility
    for n in notes:
        assert "event_id" not in n
        assert "confidence" not in n
        assert "visibility" not in n


def test_propagation_does_not_write_entities(full_stack):
    """传播不写权威 entities.json。"""
    entities_before = len(full_stack.entities.public_views())
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="一起去吃饭吧",
    )
    entities_after = len(full_stack.entities.public_views())
    assert entities_before == entities_after


# ======================================================================
# 端到端测试
# ======================================================================

def test_handle_chat_trace_has_co_presence(full_stack):
    """handle_chat trace 必须含 co_presence stage。"""
    result = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="一起去吃饭吧",
    )
    stages = {item["stage"] for item in result["trace"]}
    assert "co_presence" in stages

    # trace 数据正确
    cp_stage = next(t for t in result["trace"] if t["stage"] == "co_presence")
    assert cp_stage["found"] >= 0
    assert cp_stage["edges_created"] >= 0


def test_co_presence_event_only_appended(full_stack):
    """scene_overheard 事件只追加，不修改既有事件。"""
    r1 = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="第一句",
    )
    seqs_before = [e["sequence"] for e in full_stack.events.list_events(limit=0)]

    r2 = full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="第二句",
    )
    seqs_after = [e["sequence"] for e in full_stack.events.list_events(limit=0)]

    # 序列严格递增
    assert seqs_after[:len(seqs_before)] == seqs_before
    assert seqs_after == sorted(seqs_after)


def test_scene_overheard_event_emitted(full_stack):
    """同场景有第三方时应追加 scene_overheard 系统事件。"""
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="黄景云，一起去吃饭吧",
    )
    all_events = full_stack.events.list_events(limit=0)
    overheard_events = [e for e in all_events if e.get("action_type") == "scene_overheard"]
    # 至少应该在食堂场景触发一次
    assert len(overheard_events) >= 1


def test_verify_integrity_passes_with_co_presence(full_stack):
    """两轮对话后 verify_integrity 必须通过。"""
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="我喜欢火锅，一起吃饭吧",
    )
    full_stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="好的",
    )
    assert full_stack.orchestrator.verify_integrity() is True
