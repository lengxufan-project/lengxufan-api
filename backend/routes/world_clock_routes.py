"""world_clock 路由：start / stop / tick / state。

硬约束：不启动后台线程；不读 secrets；UTF-8 输出通过 Flask 默认配置。
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from features.world_autonomy import run_once as autonomy_run_once
from features.world_clock import start_world, stop_world, tick as world_tick
from features.character_life.config_loader import load_character_life
from orchestrator import get_orchestrator

world_clock_bp = Blueprint("world_clock", __name__)

# 8 人角色 entity_id 列表
_ALL_CHAR_ENTITY_IDS = [
    "character:lengxufan",
    "character:huangjingyun",
    "character:luhuawang",
    "character:luhuaxi",
    "character:qinhuxi",
    "character:ranzhaoran",
    "character:xiangyunzhou",
    "character:yeqingci",
]


def _build_char_life_map() -> dict:
    """构造 {entity_id: char_life} 映射，用于 world_clock tick 边界判断。"""
    result = {}
    for eid in _ALL_CHAR_ENTITY_IDS:
        char_id = eid.split(":", 1)[1] if ":" in eid else eid
        result[eid] = load_character_life(char_id)
    return result


def _svc(orch):
    svc = getattr(orch, "_events", None)
    if svc is None:
        raise RuntimeError("events_service_not_found")
    return svc


@world_clock_bp.route("/v2/world/start", methods=["POST"])
def world_start():
    try:
        orch = get_orchestrator()
        svc = _svc(orch)
        scene = svc.scene()
        start_world(scene)
        svc.save_scene(scene)
        return jsonify(scene.to_dict()), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@world_clock_bp.route("/v2/world/stop", methods=["POST"])
def world_stop():
    try:
        orch = get_orchestrator()
        svc = _svc(orch)
        scene = svc.scene()
        stop_world(scene)
        svc.save_scene(scene)
        return jsonify(scene.to_dict()), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@world_clock_bp.route("/v2/world/tick", methods=["POST"])
def world_tick_route():
    body = request.get_json(silent=True) or {}
    minutes = int(body.get("minutes") or 5)
    source = str(body.get("source") or "manual")
    try:
        orch = get_orchestrator()
        svc = _svc(orch)
        scene = svc.scene()
        char_life_map = _build_char_life_map()
        result = world_tick(
            scene,
            minutes=minutes,
            events_service=svc,
            char_life_map=char_life_map,
            source=source,
        )
        svc.save_scene(scene)

        # Phase 12B：tick 后触发 world_autonomy（try-except 隔离，不影响 tick 主流程）
        autonomy_result = {"triggered": False, "reason": "skipped"}
        try:
            autonomy_result = autonomy_run_once(orch)
        except Exception as exc:
            autonomy_result = {"triggered": False, "reason": f"error: {exc}"}

        integrity_ok = True
        try:
            integrity_ok = bool(svc.verify_integrity())
        except Exception:
            integrity_ok = False
        return jsonify({
            "effective_minutes": result["effective_minutes"],
            "was_sleeping_before": result["was_sleeping_before"],
            "is_sleeping_after": result["is_sleeping_after"],
            "awake_after": result["awake_after"],
            "sleeping_after": result["sleeping_after"],
            "woke_up": result["woke_up"],
            "fell_asleep": result["fell_asleep"],
            "autonomy": autonomy_result,
            "integrity": integrity_ok,
            "scene": scene.to_dict(),
        }), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@world_clock_bp.route("/v2/world/autonomy/run", methods=["POST"])
def world_autonomy_manual_run():
    """手动触发一次 world_autonomy（方便测试和调试）。"""
    try:
        orch = get_orchestrator()
        result = autonomy_run_once(orch)
        integrity_ok = True
        try:
            integrity_ok = bool(orch.verify_integrity())
        except Exception:
            integrity_ok = False
        return jsonify({
            "autonomy": result,
            "integrity": integrity_ok,
        }), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@world_clock_bp.route("/v2/world/state", methods=["GET"])
def world_state():
    try:
        orch = get_orchestrator()
        svc = _svc(orch)
        scene = svc.scene()
        char_life_map = _build_char_life_map()
        from features.world_clock import get_awake_chars, get_sleeping_chars
        awake = get_awake_chars(scene.narrative_time, char_life_map)
        sleeping = get_sleeping_chars(scene.narrative_time, char_life_map)
        return jsonify({
            "scene": scene.to_dict(),
            "awake_chars": awake,
            "sleeping_chars": sleeping,
        }), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
