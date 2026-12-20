"""Flask v2 接口：/api/v2/char_chat（10C-2 char-char 对话入口）。

路由层只依赖 orchestrator，不直接触碰四个领域模块的存储。
语义：角色 A 对角色 B 说话（char→char），不是 user→char。
"""
from __future__ import annotations

import os

from flask import Blueprint, jsonify, request

from infra.logger import error
from orchestrator import OrchestrationError, get_orchestrator

char_chat_bp = Blueprint("char_chat", __name__)


def _as_bool(value, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", ""}


@char_chat_bp.route("/v2/char_chat", methods=["POST"])
def char_chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message") or "").strip()
    speaker_char_id = str(data.get("speaker_char_id") or "").strip()
    target_char_id = str(data.get("target_char_id") or "").strip()

    # 调用方需显式传入 speaker / target；缺任一则 400。
    if not speaker_char_id:
        return jsonify({"error": "speaker_char_id 不能为空"}), 400
    if not target_char_id:
        return jsonify({"error": "target_char_id 不能为空"}), 400
    if not message:
        return jsonify({"error": "message 不能为空"}), 400
    if len(message) > 2000:
        return jsonify({"error": "message 过长（最多 2000 字）"}), 413

    session_id = data.get("session_id")
    thread_id = str(data.get("thread_id") or "main")
    location = data.get("location")
    channel = str(data.get("channel") or "public").strip().lower() or "public"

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
            error(f"[CharChat] LLM 引擎初始化失败，使用兜底回复: {exc}")

    try:
        result = get_orchestrator().handle_char_chat(
            speaker_char_id=speaker_char_id,
            target_char_id=target_char_id,
            message=message,
            session_id=session_id,
            thread_id=thread_id,
            location=location,
            reply_engine=reply_engine,
            channel=channel,
        )
        return jsonify(result)
    except OrchestrationError as exc:
        return jsonify({"error": str(exc), **exc.payload}), exc.status_code
    except Exception as exc:
        error(f"[CharChat] 流水线异常: {exc}")
        return jsonify({"error": "内部流水线异常"}), 500
