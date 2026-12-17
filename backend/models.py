"""数据模型 - SQLAlchemy ORM"""
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=True)
    is_guest = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(20), default='user')
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    conversations = db.relationship('Conversation', backref='user', lazy=True)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        if self.password_hash is None: return False
        return check_password_hash(self.password_hash, password)

class Conversation(db.Model):
    __tablename__ = 'conversations'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    content = db.Column(db.Text, nullable=False)
    annotation = db.Column(db.Text, nullable=True)
    state_snapshot = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class TurnAnnotation(db.Model):
    """按轮次保存前端「心智推演中台」的用户意图标注。

    新前端不一定登录，因此使用 session 中的匿名 client_id 隔离浏览器。
    同一 client_id + turn_id 只保留最新一份标注。
    """
    __tablename__ = 'turn_annotations'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    client_id = db.Column(db.String(64), nullable=False, index=True)
    turn_id = db.Column(db.String(64), nullable=False, index=True)
    surface = db.Column(db.Text, default='')
    motive = db.Column(db.Text, default='')
    inference = db.Column(db.Text, default='')
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint('client_id', 'turn_id', name='uq_annotation_client_turn'),
    )
