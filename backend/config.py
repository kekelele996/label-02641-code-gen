"""应用配置"""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# 数据库路径
DB_PATH = os.path.join(DATA_DIR, "app.db")

# Flask 密钥 — 持久化到文件，避免重启后 session 失效
_SECRET_KEY_PATH = os.path.join(DATA_DIR, ".secret_key")


def _load_or_create_secret_key():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(_SECRET_KEY_PATH):
        with open(_SECRET_KEY_PATH, "r") as f:
            key = f.read().strip()
            if key:
                return key
    key = secrets.token_hex(32)
    with open(_SECRET_KEY_PATH, "w") as f:
        f.write(key)
    return key


SECRET_KEY = os.environ.get("SECRET_KEY") or _load_or_create_secret_key()

# 默认端口
DEFAULT_PORT = 8080

# 默认共享目录
DEFAULT_SHARE_DIR = os.path.expanduser("~")

# 上传文件大小限制 (None = 不限制)
MAX_CONTENT_LENGTH = None

# 文件/文件夹名称最大长度
MAX_NAME_LENGTH = 255

# 登录速率限制（同一 IP 每分钟最大尝试次数）
LOGIN_RATE_LIMIT = 10

# 日志配置
LOG_DIR = os.path.join(DATA_DIR, "logs")
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
