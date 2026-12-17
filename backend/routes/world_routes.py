"""世界目录配置、文件树、目录操作与反向扫描路由。"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from orchestrator import OrchestrationError, get_orchestrator

world_bp = Blueprint("world_archive", __name__)


def _error(message: str, status_code: int = 400):
    return jsonify({"error": message}), status_code


def _orchestration_error(exc: OrchestrationError):
    payload = {"error": str(exc)}
    payload.update(getattr(exc, "payload", None) or {})
    return jsonify(payload), exc.status_code


@world_bp.route("/world/config", methods=["GET"])
def get_world_config():
    try:
        return jsonify(get_orchestrator().world_config()), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/config", methods=["POST"])
def update_world_config():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        result = get_orchestrator().set_world_dir(body.get("world_dir"))
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)
    return jsonify(result), 200


@world_bp.route("/world/rescan", methods=["POST"])
def rescan_world():
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    full = bool(body.get("full", False))
    try:
        return jsonify(get_orchestrator().rescan_world(full=full)), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/file", methods=["GET"])
def world_file():
    """读取世界树节点正文（相对 World 路径或白名单内的绝对路径）。"""
    path = request.args.get("path") or request.args.get("p") or ""
    try:
        return jsonify(get_orchestrator().read_world_file(path)), 200
    except OrchestrationError as exc:
        return _orchestration_error(exc)


@world_bp.route("/world/sync", methods=["POST"])
def world_sync():
    """按 SHA-256 增量同步工作区；未变更文件不重写。"""
    try:
        return jsonify(get_orchestrator().world_sync()), 200
    except OrchestrationError as exc:
        return _orchestration_error(exc)


@world_bp.route("/world/tree", methods=["GET"])
def world_tree():
    try:
        return jsonify(get_orchestrator().world_tree()), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/mkdir", methods=["POST"])
def world_mkdir():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().world_mkdir(path=body.get("path"))), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/move", methods=["POST"])
def world_move():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().world_move(
            source=body.get("source"),
            target_dir=body.get("target_dir"),
        )), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/delete", methods=["POST"])
def world_delete():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().world_delete(
            path=body.get("path"),
            recursive=bool(body.get("recursive", False)),
        )), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/entity/<entity_id>", methods=["GET"])
def world_entity(entity_id: str):
    try:
        return jsonify(get_orchestrator().world_entity(entity_id)), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/entity/<entity_id>/body", methods=["PUT"])
def world_entity_body(entity_id: str):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().update_entity_body(
            entity_id,
            content=body.get("content"),
            expected_hash=body.get("expected_hash"),
            mode=body.get("mode", "replace"),
            base_mtime=body.get("base_mtime"),
        )), 200
    except OrchestrationError as exc:
        return _orchestration_error(exc)


@world_bp.route("/world/rename", methods=["POST"])
def world_rename():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().world_rename(
            path=body.get("path"),
            new_name=body.get("new_name"),
        )), 200
    except OrchestrationError as exc:
        return _orchestration_error(exc)


@world_bp.route("/world/changes", methods=["GET"])
def world_changes():
    since = request.args.get("since")
    try:
        return jsonify(get_orchestrator().world_changes(since)), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/decompose", methods=["POST"])
def world_decompose():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().decompose_world(
            keyword=body.get("keyword"),
            entity_type=body.get("entity_type", "all"),
            use_llm=body.get("use_llm", True),
            depth=body.get("depth", 2),
            limit=body.get("limit", 6),
        )), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)


@world_bp.route("/world/open_folder", methods=["POST"])
def world_open_folder():
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        return jsonify(get_orchestrator().world_open_folder(path=body.get("path"))), 200
    except OrchestrationError as exc:
        return _error(str(exc), exc.status_code)
