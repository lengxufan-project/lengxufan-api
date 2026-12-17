import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
DATA_DIR = os.path.join(BASE_DIR, "data")
RUNTIME_DIR = os.path.join(DATA_DIR, "runtime")

# ---------- V2 运行时 ----------
# v2 虚拟生命体的实际数据根（实体库 / 事件链 / world 世界树）。
V2_DATA_DIR = os.path.join(BACKEND_DIR, "data", "runtime", "virtual_being_v2")

# ---------- 配置 ----------
# 业务模块统一从这里读 JSON 配置文件。注意 backend/config.py 与本目录同名，
# 不要给 backend/config/ 加 __init__.py，避免 Python 把目录当成包吃掉 config.py。
CONFIG_DIR = os.path.join(BACKEND_DIR, "config")

# ---------- 测试 fixtures ----------
TEST_FIXTURES_DIR = os.path.join(BACKEND_DIR, "tests", "fixtures")

# ---------- 归档 / 备份 ----------
# 旧版本数据与 V1 代码资产统一归档在此；迁移 / 升级脚本也放这里。
ARCHIVED_DIR = os.path.join(BACKEND_DIR, "_archived_v1")
# 运行时数据 / world 世界树的手动备份
BACKUP_DIR = os.path.join(BACKEND_DIR, "data", "backup")
# 只读导出输出目录（对话导出、大纲导出等一律写到这里，不碰主数据）
EXPORT_DIR = os.path.join(BACKUP_DIR, "exports")
# Prompt 模板根目录（系统模板 / 角色片段等从这里加载）
PROMPTS_DIR = os.path.join(CONFIG_DIR, "prompts")

# ---------- 其它 ----------
CHARACTERS_DIR = os.path.join(BACKEND_DIR, "characters")
SAVE_DIR = os.path.join(RUNTIME_DIR, "save")
CHROMA_DIR = os.path.join(RUNTIME_DIR, "chroma_db")
LOGS_DIR = os.path.join(RUNTIME_DIR, "logs")
MEMORY_FILE = os.path.join(DATA_DIR, "memory.json")
