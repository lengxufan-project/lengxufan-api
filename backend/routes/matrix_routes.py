"""理念矩阵生成器路由。"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from orchestrator import OrchestrationError, get_orchestrator

matrix_bp = Blueprint("matrix", __name__)


def _error(message: str, status_code: int = 400):
    return jsonify({"error": message}), status_code


def _orchestrator_error(exc: OrchestrationError):
    return _error(str(exc), exc.status_code)


@matrix_bp.route("/world/matrix/compose", methods=["POST"])
def compose_matrix():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        result = get_orchestrator().compose_matrix(dimensions=body.get("dimensions"))
    except OrchestrationError as exc:
        return _orchestrator_error(exc)
    except Exception as exc:  # pragma: no cover - 兜底
        return _error(f"矩阵合成失败: {exc}", 500)
    return jsonify(result), 200


@matrix_bp.route("/world/generate_from_matrix", methods=["POST"])
def generate_from_matrix():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("请求体必须是 JSON 对象", 400)
    try:
        result = get_orchestrator().generate_from_matrix(
            slices=body.get("slices"),
            entity_type=body.get("entity_type"),
            seed=body.get("seed"),
            use_llm=bool(body.get("use_llm", True)),
            dry_run=bool(body.get("dry_run", False)),
            tension_key=body.get("tension_key"),
        )
    except OrchestrationError as exc:
        return _orchestrator_error(exc)
    except Exception as exc:  # pragma: no cover - 兜底
        return _error(f"矩阵生成失败: {exc}", 500)
    return jsonify(result), 200
