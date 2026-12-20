from flask import Blueprint
# [V1 已归档] from .achievement_routes import achievement_bp
# [V1 已归档] from .dev_routes import dev_bp
from .auth_routes import auth_bp
# [V1 已归档] from .chat_routes import chat_bp
from .chat_v2_routes import chat_v2_bp
from .char_chat_routes import char_chat_bp
# [V1 已归档] from .state_routes import state_bp
from .state_v2_routes import state_v2_bp
from .export_routes import export_bp
from .import_routes import import_bp
from .rules_routes import rules_bp
from .matrix_routes import matrix_bp
from .world_routes import world_bp
from .world_clock_routes import world_clock_bp
# [V1 已归档] from .history_routes import history_bp
# [V1 已归档] from .character_routes import char_bp
# [V1 已归档] from .notification_routes import notif_bp
# [V1 已归档] from .events_routes import events_bp

def register_routes(app):
    # [V1 已归档] app.register_blueprint(achievement_bp, url_prefix='/api')
    # [V1 已归档] app.register_blueprint(dev_bp, url_prefix='/api')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    # [V1 已归档] app.register_blueprint(chat_bp, url_prefix='/api')
    app.register_blueprint(chat_v2_bp, url_prefix='/api')
    app.register_blueprint(char_chat_bp, url_prefix='/api')
    # [V1 已归档] app.register_blueprint(state_bp, url_prefix='/api')
    app.register_blueprint(state_v2_bp, url_prefix='/api')
    app.register_blueprint(export_bp, url_prefix='/api')
    app.register_blueprint(rules_bp, url_prefix='/api')
    app.register_blueprint(import_bp, url_prefix='/api')
    app.register_blueprint(matrix_bp, url_prefix='/api')
    app.register_blueprint(world_bp, url_prefix='/api')
    app.register_blueprint(world_clock_bp, url_prefix='/api')
    # [V1 已归档] app.register_blueprint(history_bp, url_prefix='/api')
    # [V1 已归档] app.register_blueprint(char_bp, url_prefix='/api')
    # [V1 已归档] app.register_blueprint(notif_bp, url_prefix='/api')
    # [V1 已归档] app.register_blueprint(events_bp, url_prefix='/api')
