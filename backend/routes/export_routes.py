"""导出接口：
- GET /api/export/novel_outline：剧情大纲；
- GET /api/export/world_bundle：整库导出（单 Markdown / 自包含 HTML 单文件）；
- GET /api/export/conversation：对话 Markdown 导出（纯只读）。

纯只读：不推进场景钟，不写事件/记忆/认知；整库导出默认排除旧数据草稿层。
"""
from __future__ import annotations

import re

from flask import Blueprint, Response, jsonify, request

from features.conversation_export import export_conversation_markdown
from infra.logger import error
from orchestrator import OrchestrationError, get_orchestrator

export_bp = Blueprint("export", __name__)


@export_bp.route("/export/novel_outline", methods=["GET"])
def novel_outline():
    char_id = str(request.args.get("char_id") or "lengxufan")
    user_id = request.args.get("user_id") or None
    session_id = request.args.get("session_id") or None
    thread_id = str(request.args.get("thread_id") or "main")

    raw_limit = request.args.get("limit", "20")
    try:
        limit = int(str(raw_limit).strip())
    except ValueError:
        return jsonify({"error": "limit 必须是整数"}), 400

    fmt = str(request.args.get("format") or "markdown").strip().lower()
    if fmt not in {"markdown", "md", "json"}:
        return jsonify({"error": "format 只支持 markdown 或 json"}), 400

    try:
        result = get_orchestrator().novel_outline(
            char_id=char_id,
            user_id=user_id,
            session_id=session_id,
            thread_id=thread_id,
            limit=limit,
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[ExportOutline] 生成剧情大纲异常: {exc}")
        return jsonify({"error": "内部大纲导出异常"}), 500

    if fmt == "json":
        payload = dict(result["meta"])
        payload["markdown"] = result["markdown"]
        return jsonify(payload)

    safe_char = re.sub(r"[^a-zA-Z0-9_-]", "_", char_id) or "character"
    response = Response(result["markdown"], mimetype="text/markdown")
    # inline：直接打开可预览，前端仍可自行改为下载；filename 供“另存为”使用。
    response.headers["Content-Disposition"] = (
        f'inline; filename="novel_outline_{safe_char}.md"'
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@export_bp.route("/export/world_bundle", methods=["GET"])
def world_bundle():
    fmt = str(request.args.get("format") or "markdown").strip().lower()
    if fmt not in {"markdown", "md", "html", "json"}:
        return jsonify({"error": "format 只支持 markdown、html 或 json"}), 400

    try:
        result = get_orchestrator().world_bundle(
            fmt="html" if fmt == "html" else "markdown"
        )
    except OrchestrationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception as exc:
        error(f"[ExportBundle] 整库导出异常: {exc}")
        return jsonify({"error": "内部整库导出异常"}), 500

    if fmt == "json":
        return jsonify(result)

    if fmt == "html":
        response = Response(result["html"], content_type="text/html; charset=utf-8")
        filename = "world_bundle.html"
    else:
        response = Response(result["markdown"], content_type="text/markdown; charset=utf-8")
        filename = "world_bundle.md"
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.headers["Cache-Control"] = "no-store"
    return response


@export_bp.route("/export/conversation", methods=["GET"])
def conversation_export():
    """对话 Markdown 导出（只读）。

    query 可选：char_id / thread_id / session_id / include_memories /
    include_cognition / out_dir
    """
    char_id = request.args.get("char_id") or None
    thread_id = request.args.get("thread_id") or None
    session_id = request.args.get("session_id") or None

    def _bool_arg(name: str):
        raw = request.args.get(name)
        if raw is None:
            return None
        return str(raw).strip().lower() in {"1", "true", "yes", "on"}

    include_memories = _bool_arg("include_memories")
    include_cognition = _bool_arg("include_cognition")
    out_dir = request.args.get("out_dir") or None

    try:
        result = export_conversation_markdown(
            thread_id=thread_id,
            session_id=session_id,
            include_memories=include_memories,
            include_cognition=include_cognition,
            char_id=char_id,
            out_dir=out_dir,
        )
    except Exception as exc:  # noqa: BLE001 - 导出只读，500 统一返回
        error(f"[ConversationExport] 导出异常: {exc}")
        return jsonify({"error": f"导出异常: {exc}"}), 500

    preview = result["markdown"][:500]
    return jsonify({
        "file_path": result["file_path"],
        "event_count": result["event_count"],
        "memory_count": result["memory_count"],
        "included_memories": result["included_memories"],
        "included_cognition": result["included_cognition"],
        "preview": preview,
    }), 200
