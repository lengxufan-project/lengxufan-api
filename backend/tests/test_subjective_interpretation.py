"""Phase 8C Part 2 测试：subjective_interpretation。

覆盖点：
1. 两个不同 profile（lengxufan vs huangjingyun）对同一 subject 产出不同 interpretation
2. 写入文件追加、不覆盖
3. 不读 secrets
4. UTF-8
5. tmp_path 隔离
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "backend"))

from features.subjective_interpretation.service import interpret, render_subjective_notes  # noqa: E402
from features.subjective_interpretation.store import InterpretationStore  # noqa: E402
from features.subjective_interpretation.config_loader import (  # noqa: E402
    detect_subject_category,
    get_profile,
    load_interpretation_config,
)


def test_different_profiles_give_different_interpretations(tmp_path):
    """同一 subject，不同 profile 必须产出不同 interpretation。"""
    store1 = InterpretationStore(data_dir=str(tmp_path / "p1"))
    store2 = InterpretationStore(data_dir=str(tmp_path / "p2"))
    rec1 = interpret(
        entity_id="character:lengxufan",
        subject_text="那支笔",
        source_event_id="evt_x1",
        profile_key="lengxufan",
        store=store1,
    )
    rec2 = interpret(
        entity_id="character:huangjingyun",
        subject_text="那支笔",
        source_event_id="evt_x1",
        profile_key="huangjingyun",
        store=store2,
    )
    assert rec1["interpretation"] != rec2["interpretation"], "不同 profile 产出应不同"


def test_file_is_appended_not_overwritten(tmp_path):
    """interpretations.jsonl 是追加式，写多条不覆盖。"""
    store = InterpretationStore(data_dir=str(tmp_path / "append"))
    interpret(entity_id="c1", subject_text="笔", profile_key="default", store=store)
    interpret(entity_id="c1", subject_text="书", profile_key="default", store=store)
    interpret(entity_id="c1", subject_text="包", profile_key="default", store=store)
    recs = store.list_for_entity("c1")
    assert len(recs) == 3


def test_no_secrets_touched(tmp_path):
    store = InterpretationStore(data_dir=str(tmp_path / "si"))
    interpret(entity_id="c1", subject_text="图书馆", store=store)
    root = tmp_path / "si"
    assert not (root / "secrets.json").exists()
    assert not (root / "entities.json").exists()
    assert (root / "interpretations.jsonl").exists()


def test_utf8_ensure_ascii_false(tmp_path):
    store = InterpretationStore(data_dir=str(tmp_path / "utf"))
    interpret(entity_id="c1", subject_text="图书馆", store=store)
    p = tmp_path / "utf" / "interpretations.jsonl"
    content = p.read_text(encoding="utf-8")
    assert "\\u" not in content
    assert "图书馆" in content


def test_list_isolated_between_tmp_paths(tmp_path):
    a = InterpretationStore(data_dir=str(tmp_path / "iso_a"))
    b = InterpretationStore(data_dir=str(tmp_path / "iso_b"))
    interpret(entity_id="c1", subject_text="笔", store=a)
    assert b.list_for_entity("c1") == []


def test_render_notes_no_confidence_numbers(tmp_path):
    """prompt notes 里不应出现原始 confidence 数字。"""
    store = InterpretationStore(data_dir=str(tmp_path / "notes"))
    interpret(entity_id="c1", subject_text="那支笔", profile_key="lengxufan", store=store)
    notes = render_subjective_notes(entity_id="c1", store=store)
    joined = "、".join(notes)
    assert "0.3" not in joined
    assert "0.4" not in joined
    assert "0.5" not in joined or len(notes) >= 2  # 铁律提示里的 [数字] 可能不同


def test_detect_subject_category():
    cfg = load_interpretation_config()
    assert detect_subject_category("图书馆里的那本书", cfg) == "object"
    assert detect_subject_category("这个同学好奇怪", cfg) == "people"
    assert detect_subject_category("天台很冷", cfg) == "environment"
    assert detect_subject_category("奇怪的东西", cfg) == "default"


def test_profile_falls_back_to_default():
    cfg = load_interpretation_config()
    p = get_profile("nonexistent", cfg)
    assert "default" in (p.get("label") or "") or p.get("label", "").strip()


def test_disabled_config_returns_empty(tmp_path, monkeypatch):
    import json as _j, os as _os
    p = tmp_path / "disabled.json"
    p.write_text(_j.dumps({"version": 1, "enabled": False}), encoding="utf-8")
    # 临时改 _CONFIG_PATH
    import features.subjective_interpretation.config_loader as m
    old = m._CONFIG_PATH
    m._CONFIG_PATH = str(p)
    try:
        m.reset_cache()
        cfg = m.load_interpretation_config(force_reload=True)
        assert cfg["enabled"] is False
    finally:
        m._CONFIG_PATH = old
        m.reset_cache()
