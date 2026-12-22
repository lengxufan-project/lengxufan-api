import os, sys
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from config import Config
from models import db
from routes import register_routes

# 将 backend/ 和项目根目录加入 sys.path
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _BACKEND_DIR)
_ROOT = os.path.dirname(_BACKEND_DIR)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from paths import SAVE_DIR, LOGS_DIR

# 前端构建产物目录：优先 frontend/dist（vite 产物），不再直接吐源码版 index.html。
_DIST_DIR = os.path.join(_ROOT, 'frontend', 'dist')

_BUILD_HINT_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>前端尚未构建</title></head>
<body style="font-family:system-ui;background:#0f1115;color:#e6e6e6;padding:48px">
<h1>前端构建产物不存在</h1>
<p>请先在 <code>frontend/</code> 目录执行 <code>npm run build</code>，生成 <code>frontend/dist/index.html</code> 后刷新本页。</p>
<p>为避免白屏，服务器不会回退到源码版 <code>index.html</code>（其中的 <code>/src/main.jsx</code> 浏览器无法解析）。</p>
</body></html>"""


def _active_frontend_dir():
    """有 dist/index.html 就用 dist；否则返回 None（明确提示，不吐源码版）。"""
    if os.path.isfile(os.path.join(_DIST_DIR, 'index.html')):
        return _DIST_DIR
    return None


def _no_store(response):
    """index.html / sw.js / manifest.json 禁止缓存，避免拿到旧版本。"""
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    return response

def create_app():
    app = Flask(__name__,
                static_folder=None)  # 前端文件通过 send_from_directory 显式路由
    app.config.from_object(Config)
    app.json.ensure_ascii = False

    CORS(app, supports_credentials=True)
    db.init_app(app)

    # 确保 runtime 目录存在
    os.makedirs(SAVE_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)

    with app.app_context():
        db.create_all()

    # 注册 API 路由
    register_routes(app)

    # [V1 已归档] serve_character_data 路由已移除（characters 文件夹已归档至 _archived_v1）

    # 未匹配的 /api/* 一律 JSON 404，避免被 SPA fallback / 405 吞掉
    @app.route('/api/<path:subpath>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
    def api_route_not_found(subpath):
        return jsonify({"error": "未知 API 路由", "path": f"/api/{subpath}"}), 404

    # 前端页面路由：只服务 dist 构建产物；dist 缺失时给明确提示页
    @app.route('/')
    def index():
        active = _active_frontend_dir()
        if not active:
            return _BUILD_HINT_HTML, 200, {'Content-Type': 'text/html; charset=utf-8'}
        return _no_store(send_from_directory(active, 'index.html'))

    # 静态资源 + SPA history fallback — 放在最后，避免干扰 API 路由
    @app.route('/<path:filename>')
    def serve_frontend_static(filename):
        # /api/* 绝不能进入前端 fallback
        if filename.startswith('api/'):
            return jsonify({"error": "未知 API 路由", "path": f"/{filename}"}), 404

        active = _active_frontend_dir()
        if not active:
            return _BUILD_HINT_HTML, 200, {'Content-Type': 'text/html; charset=utf-8'}

        active_root = os.path.abspath(active)
        target = os.path.abspath(os.path.join(active_root, filename))
        try:
            inside = os.path.commonpath([target, active_root]) == active_root
        except ValueError:
            inside = False

        if inside and os.path.isfile(target):
            response = send_from_directory(active, filename)
            if filename in {'index.html', 'sw.js', 'manifest.json'}:
                _no_store(response)
            return response

        # 带扩展名的静态资源缺失：直接 404，不能用 index.html 冒充
        if os.path.splitext(filename)[1]:
            return 'Not Found', 404

        # 其余无扩展名路径按 SPA history fallback 回 index.html（刷新深层路由不 404）
        return _no_store(send_from_directory(active, 'index.html'))

    return app