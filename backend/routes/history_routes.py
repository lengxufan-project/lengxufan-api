from flask import Blueprint, request, jsonify, session
from models import db
from models import Conversation, TurnAnnotation
import json
import uuid

history_bp = Blueprint('history', __name__)

@history_bp.route('/conversations', methods=['GET'])
def get_conversations():
    if 'user_id' not in session:
        return jsonify({"error": "未登录"}), 401
    conversations = Conversation.query.filter_by(user_id=session['user_id']).order_by(Conversation.created_at.asc()).all()
    return jsonify([{
        "id": c.id, "role": c.role, "content": c.content,
        "annotation": c.annotation,
        "state_snapshot": json.loads(c.state_snapshot) if c.state_snapshot else None,
        "created_at": c.created_at.isoformat()
    } for c in conversations])

@history_bp.route('/conversations/<int:msg_id>/annotate', methods=['PUT'])
def annotate_message(msg_id):
    if 'user_id' not in session:
        return jsonify({"error": "未登录"}), 401
    conv = Conversation.query.filter_by(id=msg_id, user_id=session['user_id']).first()
    if not conv:
        return jsonify({"error": "消息不存在"}), 404
    data = request.get_json()
    conv.annotation = data.get('annotation', '')
    db.session.commit()
    return jsonify({"message": "标注已保存"})


@history_bp.route('/annotate', methods=['POST'])
def annotate_turn():
    """心智推演中台：保存某一轮的结构化用户意图标注。

    请求：{"turn_id": "turn-3", "user_intent": {"surface": "", "motive": "", "inference": ""}}
    响应：{"message": "标注已保存", "turn_id": "...", "user_intent": {...}}
    """
    data = request.get_json(silent=True) or {}
    turn_id = str(data.get('turn_id') or '').strip()
    if not turn_id:
        return jsonify({"error": "turn_id 不能为空"}), 400

    intent = data.get('user_intent', data.get('intent', {}))
    if isinstance(intent, str):
        intent = {"surface": intent, "motive": "", "inference": ""}
    if not isinstance(intent, dict):
        return jsonify({"error": "user_intent 必须是对象"}), 400

    client_id = session.get('client_id')
    if not client_id:
        client_id = uuid.uuid4().hex
        session['client_id'] = client_id

    annotation = TurnAnnotation.query.filter_by(
        client_id=client_id, turn_id=turn_id
    ).first()
    if not annotation:
        annotation = TurnAnnotation(client_id=client_id, turn_id=turn_id)
        db.session.add(annotation)

    annotation.surface = str(intent.get('surface') or '')
    annotation.motive = str(intent.get('motive') or '')
    annotation.inference = str(intent.get('inference') or '')
    db.session.commit()

    return jsonify({
        "message": "标注已保存",
        "turn_id": turn_id,
        "user_intent": {
            "surface": annotation.surface,
            "motive": annotation.motive,
            "inference": annotation.inference,
        },
    })