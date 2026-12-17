"""Flask v2 接口：/api/v2/chat。

路由层只依赖 orchestrator，不直接触碰四个领域模块的存储。
"""
from __future__ import annotations

import os

from flask import Blueprint, jsonify, request, session

from infra.logger import error
from orchestrator import OrchestrationError, get_orchestrator

chat_v2_bp = Blueprint("chat_v2", __name__)


def _as_bool(value, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", ""}


@chat_v2_bp.route("/v2/chat", methods=["POST"])
def chat_v2():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "message 不能为空"}), 400
    if len(message) > 2000:
        return jsonify({"error": "message 过长（最多 2000 字）"}), 413

    user_id = str(data.get("user_id") or session.get("user_id") or "demo")
    char_id = str(data.get("char_id") or "lengxufan")
    session_id = data.get("session_id")
    thread_id = str(data.get("thread_id") or "main")
    location = data.get("location")

    use_llm = data.get("use_llm")
    if use_llm is None:
        use_llm = os.environ.get("VB_V2_USE_LLM", "1") != "0"
    use_llm = _as_bool(use_llm, True)

    reply_engine = None
    if use_llm:
        try:
            from services.v2_reply_engine import get_llm_reply_engine

            reply_engine = get_llm_reply_engine()
        except Exception as exc:
            # 模型路由不可用时退回 orchestrator 的确定性兜底，不影响事件/记忆链路。
            error(f"[ChatV2] LLM 引擎初始化失败，使用兜底回复: {exc}")

    try:
        result = get_orchestrator().handle_chat(
            user_id=user_id,
            char_id=char_id,
            message=message,
            session_id=session_id,
            thread_id=thread_id,
            location=location,
            reply_engine=reply_engine,
        )
        return jsonify(result)
    except OrchestrationError as exc:
        return jsonify({"error": str(exc), **exc.payload}), exc.status_code
    except Exception as exc:
        error(f"[ChatV2] 流水线异常: {exc}")
        return jsonify({"error": "内部流水线异常"}), 500
