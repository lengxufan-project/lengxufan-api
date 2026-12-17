"""规则推演与规则事件读取接口。

路由只依赖 orchestrator，不直接触碰实体或规则存储。
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from infra.logger import error
from orchestrator import OrchestrationError, get_orchestrator

rules_bp = Blueprint("rules", __name__)


@rules_bp.route("/rules/evaluate", methods=["POST"])
def evaluate_rules():
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400

    char_id = data.get("char_id")
    if char_id is not None:
        char_id = str(char_id).strip() or None

    try:
        return jsonify(get_orchestrator().evaluate_rules(char_id=char_id))
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[Rules] 规则推演异常: {exc}")
        return jsonify({"error": "内部规则推演异常"}), 500


@rules_bp.route("/world/events", methods=["GET"])
def world_events():
    raw_limit = request.args.get("limit", "50")
    try:
        limit = int(str(raw_limit).strip())
    except ValueError:
        return jsonify({"error": "limit 必须是整数"}), 400

    raw_offset = request.args.get("offset", "0")
    try:
        offset = int(str(raw_offset).strip())
    except ValueError:
        return jsonify({"error": "offset 必须是整数"}), 400

    rule_id = request.args.get("rule_id") or None

    try:
        return jsonify(
            get_orchestrator().list_rule_events(
                rule_id=rule_id,
                limit=limit,
                offset=offset,
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[Rules] 规则事件读取异常: {exc}")
        return jsonify({"error": "内部规则事件读取异常"}), 500
