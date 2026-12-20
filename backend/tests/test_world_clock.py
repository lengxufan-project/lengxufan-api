# -*- coding: utf-8 -*-
"""Phase 12A：world_clock 世界时钟 + 8 人 307 宿舍同场。"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND = os.path.dirname(_HERE)
_ROOT = os.path.dirname(_BACKEND)
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from orchestrator import build_orchestrator  # noqa: E402
from events.models import SceneState  # noqa: E402


ALL_CHARS = [
    "character:lengxufan",
    "character:huangjingyun",
    "character:luhuawang",
    "character:luhuaxi",
    "character:qinhuxi",
    "character:ranzhaoran",
    "character:xiangyunzhou",
    "character:yeqingci",
]

_CHAR_IDS = [e.split(":", 1)[1] for e in ALL_CHARS]


def _build(tmp_path):
    orch = build_orchestrator(data_dir=str(tmp_path))
    orch.seed_defaults()
    return orch


def _svc(orch):
    return orch._events


def _scene(orch):
    return _svc(orch).scene()


def _save(orch, scene):
    _svc(orch).save_scene(scene)


def _scene_file(orch):
    return _svc(orch)._repository.scene_file


def _char_life_map():
    from features.character_life.config_loader import load_character_life
    return {f"character:{cid}": load_character_life(cid) for cid in _CHAR_IDS}


def _event_whitelist():
    import paths
    p = os.path.join(paths.CONFIG_DIR, "event_action_types.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f).get("known_action_types", [])


# ======================================================================
# 1) is_awake 纯函数
# ======================================================================


def test_is_awake_normal_daytime():
    from features.world_clock.service import is_awake
    assert is_awake("2026-09-01T08:00:00", "06:30", "22:30") is True


def test_is_awake_normal_night():
    from features.world_clock.service import is_awake
    assert is_awake("2026-09-01T23:00:00", "06:30", "22:30") is False


def test_is_awake_before_wake():
    from features.world_clock.service import is_awake
    assert is_awake("2026-09-01T05:30:00", "06:30", "22:30") is False


def test_is_awake_lengxufan_early_rise():
    from features.world_clock.service import is_awake
    assert is_awake("2026-09-01T05:05:00", "05:00", "22:30") is True


def test_is_awake_crossday_sleep():
    from features.world_clock.service import is_awake
    assert is_awake("2026-09-01T00:30:00", "23:00", "06:00") is True
    assert is_awake("2026-09-01T08:00:00", "23:00", "06:00") is False


def test_is_awake_boundary_edge():
    from features.world_clock.service import is_awake
    assert is_awake("2026-09-01T06:30:00", "06:30", "22:30") is True
    assert is_awake("2026-09-01T22:30:00", "06:30", "22:30") is False


# ======================================================================
# 2) 8 个 character_life 含 wake_time / sleep_time
# ======================================================================


def test_all_eight_have_wake_sleep_times():
    lives = _char_life_map()
    assert len(lives) == 8
    for eid, life in lives.items():
        assert "wake_time" in life, f"{eid} missing wake_time"
        assert "sleep_time" in life, f"{eid} missing sleep_time"
        assert ":" in life["wake_time"], f"{eid} wake_time bad"
        assert ":" in life["sleep_time"], f"{eid} sleep_time bad"


def test_lengxufan_wakes_at_five():
    lives = _char_life_map()
    assert lives["character:lengxufan"]["wake_time"] == "05:00"
    assert lives["character:lengxufan"]["sleep_time"] == "22:30"


def test_ranzhaoran_late_sleeper():
    lives = _char_life_map()
    assert lives["character:ranzhaoran"]["wake_time"] == "07:00"
    assert lives["character:ranzhaoran"]["sleep_time"] == "23:00"


def test_default_life_has_wake_sleep():
    from features.character_life.config_loader import load_character_life
    d = load_character_life("__default_probe_nonexistent__")
    assert d.get("wake_time") == "06:30"
    assert d.get("sleep_time") == "22:30"


# ======================================================================
# 3) start / stop / tick 基本流
# ======================================================================


def test_start_world_sets_flag():
    from features.world_clock.service import start_world
    scene = SceneState()
    assert scene.world_started is False
    start_world(scene)
    assert scene.world_started is True


def test_stop_world_clears_flag():
    from features.world_clock.service import start_world, stop_world
    scene = SceneState()
    start_world(scene)
    stop_world(scene)
    assert scene.world_started is False
    assert scene.world_sleeping is False


def test_tick_advances_narrative_time(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    assert scene.narrative_time == "2026-09-01T08:00:00"
    from features.world_clock.service import tick
    char_life_map = _char_life_map()
    result = tick(
        scene, minutes=10,
        events_service=_svc(orch),
        char_life_map=char_life_map,
        source="test",
    )
    assert result["effective_minutes"] == 10
    assert scene.narrative_time == "2026-09-01T08:10:00"


def test_tick_crosses_wake_boundary(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    scene.narrative_time = "2026-09-01T05:45:00"
    scene.tick = 0
    char_life_map = _char_life_map()
    from features.world_clock.service import tick
    result = tick(
        scene, minutes=75,
        events_service=_svc(orch),
        char_life_map=char_life_map,
        source="test",
    )
    assert scene.narrative_time == "2026-09-01T07:00:00"
    woke_ids = set(result["woke_up"])
    assert "character:lengxufan" not in woke_ids
    assert len(woke_ids) == 7
    _save(orch, scene)
    assert _svc(orch).verify_integrity() is True


def test_tick_crosses_sleep_boundary(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    scene.narrative_time = "2026-09-01T22:15:00"
    scene.tick = 0
    char_life_map = _char_life_map()
    from features.world_clock.service import tick
    result = tick(
        scene, minutes=45,
        events_service=_svc(orch),
        char_life_map=char_life_map,
        source="test",
    )
    assert scene.narrative_time == "2026-09-01T23:00:00"
    assert len(set(result["fell_asleep"])) == 8
    assert scene.world_sleeping is True


def test_sleep_speed_multiplier_applied(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    scene.narrative_time = "2026-09-01T23:00:00"
    scene.tick = 0
    char_life_map = _char_life_map()
    from features.world_clock.service import tick
    result = tick(
        scene, minutes=5,
        events_service=_svc(orch),
        char_life_map=char_life_map,
        source="test",
    )
    assert result["effective_minutes"] == 60
    assert scene.narrative_time == "2026-09-02T00:00:00"
    assert result["was_sleeping_before"] is True


def test_get_awake_and_sleeping_chars(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    from features.world_clock import get_awake_chars, get_sleeping_chars
    char_life_map = _char_life_map()
    awake = get_awake_chars(scene.narrative_time, char_life_map)
    sleeping = get_sleeping_chars(scene.narrative_time, char_life_map)
    assert len(awake) == 8
    assert len(sleeping) == 0
    scene.narrative_time = "2026-09-01T23:30:00"
    awake = get_awake_chars(scene.narrative_time, char_life_map)
    sleeping = get_sleeping_chars(scene.narrative_time, char_life_map)
    assert len(sleeping) == 8
    assert len(awake) == 0


# ======================================================================
# 4) co_presence scene_members
# ======================================================================


def test_co_presence_has_eight_members():
    import paths
    p = os.path.join(paths.CONFIG_DIR, "co_presence.json")
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    members = data.get("scene_members", {})
    for scene in ("307室", "食堂", "图书馆", "操场"):
        assert scene in members, f"{scene} not in scene_members"
        assert len(members[scene]) == 8, f"{scene} has {len(members[scene])} not 8"
        for eid in ALL_CHARS:
            assert eid in members[scene], f"{eid} missing from {scene}"


# ======================================================================
# 5) 4 个新事件白名单
# ======================================================================


def test_four_new_event_types_in_whitelist():
    wh = _event_whitelist()
    for t in ("world_started", "world_stopped", "character_woke_up", "character_fell_asleep"):
        assert t in wh, f"{t} not in whitelist"


# ======================================================================
# 6) SceneState 兼容旧 scene.json
# ======================================================================


def test_scenestate_from_dict_compat_old_format():
    old = {"scene_id": "default", "location": "307室", "narrative_time": "2026-09-01T08:00:00"}
    s = SceneState.from_dict(old)
    assert s.world_started is False
    assert s.world_sleeping is False


def test_scenestate_roundtrip_with_new_fields():
    s = SceneState(narrative_time="2026-09-01T10:00:00", world_started=True, world_sleeping=True)
    d = s.to_dict()
    s2 = SceneState.from_dict(d)
    assert s2.world_started is True
    assert s2.world_sleeping is True
    assert s2.narrative_time == "2026-09-01T10:00:00"


# ======================================================================
# 7) UTF-8 ensure_ascii=False
# ======================================================================


def test_scene_file_written_utf8(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    scene.mainline_goal = "八人一起活下去"
    _save(orch, scene)
    scene_file = _scene_file(orch)
    with open(scene_file, encoding="utf-8") as f:
        raw = f.read()
    assert "八人" in raw


def test_event_action_types_utf8():
    wh = _event_whitelist()
    assert isinstance(wh, list)


# ======================================================================
# 8) verify_integrity after tick with events
# ======================================================================


def test_verify_integrity_after_wake_events(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    scene.narrative_time = "2026-09-01T05:45:00"
    scene.tick = 0
    char_life_map = _char_life_map()
    from features.world_clock.service import tick
    tick(scene, minutes=75, events_service=_svc(orch), char_life_map=char_life_map, source="test")
    _save(orch, scene)
    assert _svc(orch).verify_integrity() is True


def test_verify_integrity_after_sleep_events(tmp_path):
    orch = _build(tmp_path)
    scene = _scene(orch)
    scene.narrative_time = "2026-09-01T22:15:00"
    scene.tick = 0
    char_life_map = _char_life_map()
    from features.world_clock.service import tick
    tick(scene, minutes=45, events_service=_svc(orch), char_life_map=char_life_map, source="test")
    _save(orch, scene)
    assert _svc(orch).verify_integrity() is True


# ======================================================================
# 9) world_clock 不读 secrets
# ======================================================================


def test_world_clock_does_not_import_secrets():
    """确认 world_clock.service 与 config_loader 的 import 里没有 secrets 相关模块。"""
    import ast
    from features.world_clock import service, config_loader
    for mod in (service, config_loader):
        src = open(mod.__file__, encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.name
                    assert "secret" not in name.lower(), f"{mod.__name__} imports {name}"
            elif isinstance(node, ast.ImportFrom):
                assert node.module is None or "secret" not in node.module.lower(), (
                    f"{mod.__name__} imports from {node.module}"
                )
