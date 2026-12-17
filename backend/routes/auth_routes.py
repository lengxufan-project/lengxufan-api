from flask import Blueprint, request, jsonify, session
import uuid
from models import db, User
from config import Config

# [V1 内联] UserService 从已归档的 services.user_service 迁入，
# 因为 auth_routes 是 V2 路由，不应再依赖 V1 user_service。
class UserService:
    @staticmethod
    def get_by_id(user_id):
        return User.query.get(user_id)

    @staticmethod
    def register(username, password):
        if User.query.filter_by(username=username).first():
            raise ValueError("用户名已存在")
        role = 'developer' if username == Config.DEV_USERNAME else 'user'
        user = User(username=username, is_guest=False, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    @staticmethod
    def login(username, password):
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            raise ValueError("用户名或密码错误")
        if username == Config.DEV_USERNAME and user.role != 'developer':
            user.role = 'developer'
            db.session.commit()
        return user

    @staticmethod
    def create_guest():
        guest_name = f"游客_{uuid.uuid4().hex[:6]}"
        user = User(username=guest_name, is_guest=True, role='user')
        db.session.add(user)
        db.session.commit()
        return user

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    if not username or len(username) < 2:
        return jsonify({"error": "用户名至少2个字符"}), 400
    if not password or len(password) < 3:
        return jsonify({"error": "密码至少3个字符"}), 400
    try:
        user = UserService.register(username, password)
        session['user_id'] = user.id
        session['username'] = user.username
        return jsonify({"message": "注册成功", "user_id": user.id, "username": user.username, "role": user.role})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    try:
        user = UserService.login(username, password)
        session['user_id'] = user.id
        session['username'] = user.username
        return jsonify({"message": "登录成功", "user_id": user.id, "username": user.username, "role": user.role})
    except ValueError as e:
        return jsonify({"error": str(e)}), 401

@auth_bp.route('/guest', methods=['POST'])
def guest():
    user = UserService.create_guest()
    session['user_id'] = user.id
    session['username'] = user.username
    return jsonify({"message": "游客登录成功", "user_id": user.id, "username": user.username, "role": user.role})

@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"message": "已退出"})

@auth_bp.route('/me', methods=['GET'])
def me():
    if 'user_id' not in session:
        return jsonify({"error": "未登录"}), 401
    user = UserService.get_by_id(session['user_id'])
    return jsonify({"user_id": user.id, "username": user.username, "role": user.role})
