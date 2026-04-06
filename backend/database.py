"""数据库管理模块"""
import os
import sqlite3
import logging
import threading
from werkzeug.security import generate_password_hash
from config import DB_PATH

logger = logging.getLogger(__name__)

# ==================== 线程安全连接池 ====================
_local = threading.local()


def get_connection():
    """获取当前线程的数据库连接（线程级复用）"""
    conn = getattr(_local, "conn", None)
    if conn is None:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        _local.conn = conn
    return conn


def close_connection():
    """关闭当前线程的数据库连接"""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
        _local.conn = None


def init_db():
    """初始化数据库表结构"""
    conn = get_connection()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS user (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                is_admin INTEGER NOT NULL DEFAULT 0,
                password_changed INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS access_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                file_path TEXT,
                ip_address TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS login_attempt (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ip_address TEXT NOT NULL,
                attempted_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS share_link (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT NOT NULL UNIQUE,
                file_path TEXT NOT NULL,
                is_dir INTEGER NOT NULL DEFAULT 0,
                expires_at REAL,
                password_hash TEXT,
                access_count INTEGER NOT NULL DEFAULT 0,
                max_accesses INTEGER,
                created_by INTEGER,
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                FOREIGN KEY (created_by) REFERENCES user(id) ON DELETE SET NULL
            );
            CREATE INDEX IF NOT EXISTS idx_access_log_user ON access_log(user_id);
            CREATE INDEX IF NOT EXISTS idx_access_log_time ON access_log(created_at);
            CREATE INDEX IF NOT EXISTS idx_login_attempt_ip ON login_attempt(ip_address, attempted_at);
            CREATE INDEX IF NOT EXISTS idx_share_link_token ON share_link(token);
            CREATE INDEX IF NOT EXISTS idx_share_link_expires ON share_link(expires_at);
        """)
        conn.commit()

        # 兼容旧数据库：添加 password_changed 列（如果不存在）
        try:
            conn.execute("SELECT password_changed FROM user LIMIT 1")
        except sqlite3.OperationalError:
            conn.execute("ALTER TABLE user ADD COLUMN password_changed INTEGER NOT NULL DEFAULT 1")
            conn.commit()

        # 创建默认管理员账号（如果不存在），password_changed=0 表示需要强制修改
        admin = conn.execute("SELECT id FROM user WHERE username='admin'").fetchone()
        if not admin:
            pw_hash = generate_password_hash("admin123", method="pbkdf2:sha256")
            conn.execute(
                "INSERT INTO user (username, password_hash, is_admin, password_changed) VALUES (?, ?, 1, 0)",
                ("admin", pw_hash),
            )
            conn.commit()
            logger.info("已创建默认管理员账号: admin / admin123（首次登录需修改密码）")
    except Exception as e:
        logger.error("数据库初始化失败: %s", e)
        raise
