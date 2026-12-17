import os, sys, argparse

# 将项目根目录加入 sys.path，确保能导入 paths.py
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app import create_app
from infra.logger import info

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="冷旭帆 V2 微内核启动器")
    parser.add_argument("--cli", action="store_true", help="该功能已在 V2 重构中废弃")
    args = parser.parse_args()

    if args.cli:
        print("⚠️ 警告：V1 的 CLI 调试模式已随架构升级废弃。")
        print("请直接启动 Web 模式：python run.py，通过前端进行交互。")
        sys.exit(0)

    # ==========================================
    # 纯血 V2 Web 模式启动
    # ==========================================
    info("正在初始化 V2 微内核...")
    app = create_app()

    port = int(os.environ.get('PORT', 5000))
    info(f"V2 引擎启动成功，Web 服务运行于 http://127.0.0.1:{port}")

    # 启动 Flask
    app.run(host='0.0.0.0', port=port, debug=False)