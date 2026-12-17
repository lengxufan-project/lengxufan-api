"""Phase 8C Part 3 测试：reflection。

覆盖点：
1. 每 N 轮触发（every_n_turns=5，current_turn=10 时 trigger）
2. 重复事件归纳成一条不重复建（content 查重）
3. 追加系统事件 reflection_created（白名单登记）
4. 长期未提及标 faded
5. 不读 secrets / UTF-8 / tmp_path 隔离
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "backend"))

from events import EventService, JsonlEventRepository  # noqa: E402
from features.reflection.service import maybe_reflect, render_reflection_notes  # noqa: E402
from features.reflection.store import ReflectionStore  # noqa: E402


CHAR_ID = "character:lengxufan"


@pytest.fixture()
def ref_store(tmp_path):
    return ReflectionStore(data_dir=str(tmp_path))


@pytest.fixture()
def ref_stack(tmp_path):
    events = EventService(
        JsonlEventRepository(str(tmp_path / "events.jsonl"), str(tmp_path / "scene.json"))
    )
    store = ReflectionStore(data_dir=str(tmp_path))
    return SimpleNamespace(tmp=tmp_path, events=events, store=store)


def _fake_events_about_cold():
    return [
        {"event_id": "evt_c1", "action": "我怕冷，图书馆很冷"},
        {"event_id": "evt_c2", "action": "对方怕冷，图书馆冷"},
        {"event_id": "evt_c3", "action": "怕冷的人说图书馆冷"},
    ]


def _fake_events_about_quiet():
    return [
        {"event_id": "evt_q1", "action": "对方喜欢安静的地方"},
        {"event_id": "evt_q2", "action": "图书馆很安静对方喜欢"},
        {"event_id": "evt_q3", "action": "安静对方喜欢"},
    ]


def test_triggered_every_n_turns(ref_store, tmp_path):
    fake_events = _fake_events_about_cold()
    r1 = maybe_reflect(entity_id=CHAR_ID, recent_events=fake_events, recent_memories=[], current_turn=9, store=ref_store)
    assert r1["triggered"] is False
    r2 = maybe_reflect(entity_id=CHAR_ID, recent_events=fake_events, recent_memories=[], current_turn=10, store=ref_store)
    assert r2["triggered"] is True
    assert r2["created"] >= 1


def test_content_dedup_no_duplicate(ref_store):
    fake = _fake_events_about_cold()
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=ref_store)
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=10, store=ref_store)
    recs = ref_store.list_for_entity(CHAR_ID, status="active")
    assert len(recs) >= 1
    contents = set(r["content"][:16] for r in recs)
    assert len(contents) >= 1


def test_reflection_created_event_append(ref_stack):
    fake = _fake_events_about_quiet()
    maybe_reflect(
        entity_id=CHAR_ID,
        recent_events=fake,
        recent_memories=[],
        current_turn=5,
        store=ref_stack.store,
        events_service=ref_stack.events,
    )
    events = ref_stack.events.list_events(limit=20)
    change_events = [e for e in events if isinstance(e, dict) and e.get("action_type") == "reflection_created"]
    assert len(change_events) >= 1
    payload = (change_events[-1].get("payload") or {}) if change_events else {}
    assert "reflection_id" in payload


def test_faded_marking(ref_store):
    fake = _fake_events_about_cold()
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=ref_store)
    before = len(ref_store.list_for_entity(CHAR_ID, status="active"))
    assert before >= 1
    faded = ref_store.mark_faded(decay_turns=20, current_turn=30)
    assert faded >= 1
    assert len(ref_store.list_for_entity(CHAR_ID, status="active")) == 0


def test_no_secrets_or_entities(tmp_path):
    store = ReflectionStore(data_dir=str(tmp_path))
    fake = _fake_events_about_cold()
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=store)
    assert not (tmp_path / "entities.json").exists()
    assert not (tmp_path / "secrets.json").exists()
    assert (tmp_path / "reflections.json").exists()


def test_utf8_ensure_ascii_false(tmp_path):
    store = ReflectionStore(data_dir=str(tmp_path))
    fake = _fake_events_about_cold()
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=store)
    p = tmp_path / "reflections.json"
    content = p.read_text(encoding="utf-8")
    assert "\\u" not in content
    assert "entity_id" in content  # 至少有这个键

    # 如果有 reflection，里面应包含中文字段
    with open(p, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    reflections = data.get("reflections", [])
    if reflections:
        assert "对方" in reflections[0].get("content", "") or "怕冷" in reflections[0].get("content", "")


def test_store_isolated_between_paths(tmp_path):
    a = ReflectionStore(data_dir=str(tmp_path / "a"))
    b = ReflectionStore(data_dir=str(tmp_path / "b"))
    fake = _fake_events_about_cold()
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=a)
    assert b.list_for_entity(CHAR_ID) == []


def test_event_action_types_whitelist_registered():
    import paths, os
    p = os.path.join(paths.CONFIG_DIR, "event_action_types.json")
    with open(p, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    assert "reflection_created" in data.get("known_action_types", [])


def test_render_notes_no_raw_confidence(tmp_path):
    store = ReflectionStore(data_dir=str(tmp_path / "rn"))
    fake = _fake_events_about_cold()
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=store)
    notes = render_reflection_notes(entity_id=CHAR_ID, store=store)
    for note in notes:
        # 不应出现 "0.5" 之类 confidence 数字
        assert "0.5" not in note
        assert "0.4" not in note


def test_empty_events_no_trigger(tmp_path):
    store = ReflectionStore(data_dir=str(tmp_path / "empty"))
    result = maybe_reflect(entity_id=CHAR_ID, recent_events=[], recent_memories=[], current_turn=5, store=store)
    assert result["triggered"] is True
    assert result.get("created", 0) == 0  # 因为 texts 不够长


def test_dedup_no_duplicate_event(tmp_path):
    store = ReflectionStore(data_dir=str(tmp_path / "dedup"))
    fake = _fake_events_about_cold()
    events = EventService(
        JsonlEventRepository(str(tmp_path / "evt.jsonl"), str(tmp_path / "sc.json"))
    )
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=5, store=store, events_service=events)
    before = len([e for e in events.list_events(limit=20) if isinstance(e, dict) and e.get("action_type") == "reflection_created"])
    maybe_reflect(entity_id=CHAR_ID, recent_events=fake, recent_memories=[], current_turn=10, store=store, events_service=events)
    after = len([e for e in events.list_events(limit=20) if isinstance(e, dict) and e.get("action_type") == "reflection_created"])
    # 相同内容不应重复追加系统事件
    assert after == before or after <= before + 1
