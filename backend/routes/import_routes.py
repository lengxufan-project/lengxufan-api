"""极简文本导入接口。"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from infra.logger import error
from orchestrator import OrchestrationError, get_orchestrator

import_bp = Blueprint("import_text", __name__)


def _as_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@import_bp.route("/import/from_path", methods=["POST"])
def import_from_path():
    """静默导入绝对路径（白名单校验，越界 403），不经过浏览器弹窗。"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400
    if "path" not in data and "paths" not in data:
        return jsonify({"error": "必须提供 path 或 paths"}), 400

    try:
        return jsonify(get_orchestrator().import_from_path(data)), 200
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[Import] 路径导入异常: {exc}")
        return jsonify({"error": "内部路径导入异常"}), 500


@import_bp.route("/import/parse_text", methods=["POST"])
def parse_text():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400

    try:
        return jsonify(
            get_orchestrator().parse_text_import(
                files=data.get("files"),
                use_llm=_as_bool(data.get("use_llm"), True),
                batch_note=str(data.get("batch_note") or ""),
                dry_run=_as_bool(data.get("dry_run"), False),
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[Import] 文本导入异常: {exc}")
        return jsonify({"error": "内部文本导入异常"}), 500
