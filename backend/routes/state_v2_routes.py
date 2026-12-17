"""Flask v2 接口：/api/v2/state、/api/v2/entities 及实体档案读写。

GET 接口只读；POST/PUT 通过 orchestrator 的实体写服务完成 Markdown 双模同步。
"""
from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from infra.logger import error
from orchestrator import OrchestrationError, get_orchestrator

state_v2_bp = Blueprint("state_v2", __name__)


def _as_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@state_v2_bp.route("/v2/state", methods=["GET"])
def state_v2():
    char_id = str(request.args.get("char_id") or "lengxufan")
    user_id = request.args.get("user_id") or None
    session_id = request.args.get("session_id") or None
    thread_id = request.args.get("thread_id") or None

    try:
        return jsonify(
            get_orchestrator().state_view(
                char_id=char_id,
                user_id=user_id,
                session_id=session_id,
                thread_id=thread_id,
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc), **exc.payload}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] 快照读取异常: {exc}")
        return jsonify({"error": "内部快照读取异常"}), 500


@state_v2_bp.route("/v2/identity", methods=["POST"])
def init_identity_v2():
    """幂等建立玩家身份；返回后续 chat/state 应使用的 char_id 与 user_entity_id。"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400

    try:
        return jsonify(
            get_orchestrator().init_identity(
                user_id=str(data.get("user_id") or ""),
                char_id=str(data.get("char_id") or "lengxufan"),
                name=str(data.get("name") or ""),
                identity=str(data.get("identity") or ""),
                persona=str(data.get("persona") or ""),
                tags=data.get("tags"),
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc), **exc.payload}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] 身份初始化异常: {exc}")
        return jsonify({"error": "内部身份初始化异常"}), 500


@state_v2_bp.route("/v2/entities", methods=["GET"])
def entities_v2():
    entity_type = str(request.args.get("type") or "all")
    q = request.args.get("q") or ""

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

    try:
        return jsonify(
            get_orchestrator().list_entities(
                entity_type=entity_type,
                q=q,
                limit=limit,
                offset=offset,
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] 实体列表读取异常: {exc}")
        return jsonify({"error": "内部实体列表读取异常"}), 500


@state_v2_bp.route("/v2/entities", methods=["POST"])
def create_entity_v2():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400

    name = str(data.get("name") or "").strip()
    entity_type = str(data.get("entity_type") or "").strip().lower()
    public_attributes = data.get("public_attributes")
    overwrite = _as_bool(request.args.get("overwrite"), False)

    try:
        return jsonify(
            get_orchestrator().create_entity(
                name=name,
                entity_type=entity_type,
                public_attributes=public_attributes,
                overwrite=overwrite,
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] 实体创建异常: {exc}")
        return jsonify({"error": "内部实体创建异常"}), 500


@state_v2_bp.route("/v2/relations", methods=["GET"])
def relations_v2():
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

    try:
        return jsonify(
            get_orchestrator().list_relations(
                source=request.args.get("source") or None,
                relation_type=request.args.get("type") or None,
                limit=limit,
                offset=offset,
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] 关系列表读取异常: {exc}")
        return jsonify({"error": "内部关系列表读取异常"}), 500


@state_v2_bp.route("/v2/entities/<entity_id>/markdown", methods=["GET"])
def entity_markdown_v2(entity_id):
    try:
        text = get_orchestrator().entity_markdown(entity_id)
        return Response(text, content_type="text/markdown; charset=utf-8")
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] Markdown 读取异常: {exc}")
        return jsonify({"error": "内部 Markdown 读取异常"}), 500


@state_v2_bp.route("/v2/entities/<entity_id>", methods=["PUT"])
def update_entity_v2(entity_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "请求体必须是 JSON 对象"}), 400

    try:
        return jsonify(
            get_orchestrator().update_entity(
                entity_id,
                public_attributes=data.get("public_attributes"),
            )
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[StateV2] 实体更新异常: {exc}")
        return jsonify({"error": "内部实体更新异常"}), 500
