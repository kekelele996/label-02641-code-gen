"""数据模型"""
import time
import logging
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection

logger = logging.getLogger(__name__)


class User:
    """用户模型"""

    def __init__(self, row=None):
        if row:
            self.id = row["id"]
            self.username = row["username"]
            self.password_hash = row["password_hash"]
            self.is_admin = bool(row["is_admin"])
            self.password_changed = bool(row["password_changed"])
            self.created_at = row["created_at"]
            self.updated_at = row["updated_at"]
        else:
            self.id = None
            self.username = ""
            self.password_hash = ""
            self.is_admin = False
            self.password_changed = True
            self.created_at = ""
            self.updated_at = ""

    # Flask-Login 所需属性
    @property
    def is_authenticated(self):
        return True

    @property
    def is_active(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "is_admin": self.is_admin,
            "password_changed": self.password_changed,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @staticmethod
    def find_by_id(user_id):
        conn = get_connection()
        row = conn.execute("SELECT * FROM user WHERE id=?", (user_id,)).fetchone()
        return User(row) if row else None

    @staticmethod
    def find_by_username(username):
        conn = get_connection()
        row = conn.execute("SELECT * FROM user WHERE username=?", (username,)).fetchone()
        return User(row) if row else None

    @staticmethod
    def verify_password(username, password):
        user = User.find_by_username(username)
        if user and check_password_hash(user.password_hash, password):
            return user
        return None

    @staticmethod
    def create(username, password, is_admin=False):
        conn = get_connection()
        try:
            pw_hash = generate_password_hash(password, method="pbkdf2:sha256")
            conn.execute(
                "INSERT INTO user (username, password_hash, is_admin) VALUES (?, ?, ?)",
                (username, pw_hash, int(is_admin)),
            )
            conn.commit()
            logger.info("创建用户: %s (admin=%s)", username, is_admin)
            return True
        except Exception as e:
            logger.error("创建用户失败: %s", e)
            return False

    @staticmethod
    def update_password(user_id, new_password):
        conn = get_connection()
        try:
            pw_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
            cursor = conn.execute(
                "UPDATE user SET password_hash=?, password_changed=1, updated_at=datetime('now','localtime') WHERE id=?",
                (pw_hash, user_id),
            )
            conn.commit()
            if cursor.rowcount == 0:
                logger.warning("更新密码失败: user_id=%s 不存在", user_id)
                return False
            logger.info("更新用户密码: user_id=%s", user_id)
            return True
        except Exception as e:
            logger.error("更新密码失败: %s", e)
            return False

    @staticmethod
    def delete(user_id):
        conn = get_connection()
        try:
            cursor = conn.execute("DELETE FROM user WHERE id=? AND is_admin=0", (user_id,))
            conn.commit()
            if cursor.rowcount == 0:
                logger.warning("删除用户失败: user_id=%s 未匹配", user_id)
                return False
            logger.info("删除用户: user_id=%s", user_id)
            return True
        except Exception as e:
            logger.error("删除用户失败: %s", e)
            return False

    @staticmethod
    def list_all():
        conn = get_connection()
        rows = conn.execute("SELECT * FROM user ORDER BY created_at DESC").fetchall()
        return [User(r).to_dict() for r in rows]


class AccessLog:
    """访问日志模型"""

    @staticmethod
    def add(user_id, username, action, file_path="", ip_address=""):
        conn = get_connection()
        try:
            conn.execute(
                "INSERT INTO access_log (user_id, username, action, file_path, ip_address) VALUES (?, ?, ?, ?, ?)",
                (user_id, username, action, file_path, ip_address),
            )
            conn.commit()
        except Exception as e:
            logger.error("记录访问日志失败: %s", e)

    @staticmethod
    def list_recent(limit=100):
        conn = get_connection()
        rows = conn.execute(
            "SELECT * FROM access_log ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


class LoginAttempt:
    """登录尝试记录 — 持久化到 SQLite，支持重启和多实例"""

    @staticmethod
    def record(ip_address):
        """记录一次登录尝试"""
        conn = get_connection()
        try:
            conn.execute(
                "INSERT INTO login_attempt (ip_address, attempted_at) VALUES (?, ?)",
                (ip_address, time.time()),
            )
            conn.commit()
        except Exception as e:
            logger.error("记录登录尝试失败: %s", e)

    @staticmethod
    def count_recent(ip_address, window=60):
        """统计指定 IP 在时间窗口内的登录尝试次数"""
        conn = get_connection()
        cutoff = time.time() - window
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM login_attempt WHERE ip_address=? AND attempted_at>?",
            (ip_address, cutoff),
        ).fetchone()
        return row["cnt"] if row else 0

    @staticmethod
    def cleanup(max_age=300):
        """清理过期记录（默认 5 分钟前的）"""
        conn = get_connection()
        try:
            cutoff = time.time() - max_age
            conn.execute("DELETE FROM login_attempt WHERE attempted_at<?", (cutoff,))
            conn.commit()
        except Exception as e:
            logger.error("清理登录尝试记录失败: %s", e)


class ShareLink:
    """分享链接模型"""

    DURATION_1H = 3600
    DURATION_1D = 86400
    DURATION_7D = 604800
    DURATION_PERMANENT = None

    DURATION_OPTIONS = {
        "1h": DURATION_1H,
        "1d": DURATION_1D,
        "7d": DURATION_7D,
        "permanent": DURATION_PERMANENT,
    }

    def __init__(self, row=None):
        if row:
            self.id = row["id"]
            self.token = row["token"]
            self.file_path = row["file_path"]
            self.is_dir = bool(row["is_dir"])
            self.expires_at = row["expires_at"]
            self.password_hash = row["password_hash"]
            self.access_count = row["access_count"]
            self.max_accesses = row["max_accesses"]
            self.created_by = row["created_by"]
            self.created_at = row["created_at"]
        else:
            self.id = None
            self.token = ""
            self.file_path = ""
            self.is_dir = False
            self.expires_at = None
            self.password_hash = None
            self.access_count = 0
            self.max_accesses = None
            self.created_by = None
            self.created_at = ""

    def to_dict(self):
        return {
            "id": self.id,
            "token": self.token,
            "file_path": self.file_path,
            "is_dir": self.is_dir,
            "expires_at": self.expires_at,
            "has_password": self.password_hash is not None,
            "access_count": self.access_count,
            "max_accesses": self.max_accesses,
            "created_by": self.created_by,
            "created_at": self.created_at,
            "is_expired": self.is_expired(),
        }

    def is_expired(self):
        """检查链接是否过期"""
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at

    def check_password(self, password):
        """验证密码"""
        if self.password_hash is None:
            return True
        return check_password_hash(self.password_hash, password)

    @staticmethod
    def generate_token():
        """生成随机 token"""
        import secrets
        return secrets.token_urlsafe(16)

    @staticmethod
    def create(file_path, is_dir, duration="permanent", password=None, max_accesses=None, created_by=None):
        """创建分享链接"""
        conn = get_connection()
        try:
            token = ShareLink.generate_token()
            expires_at = None
            if duration in ShareLink.DURATION_OPTIONS:
                seconds = ShareLink.DURATION_OPTIONS[duration]
                if seconds is not None:
                    expires_at = time.time() + seconds

            password_hash = None
            if password:
                password_hash = generate_password_hash(password, method="pbkdf2:sha256")

            conn.execute(
                """INSERT INTO share_link 
                   (token, file_path, is_dir, expires_at, password_hash, max_accesses, created_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (token, file_path, int(is_dir), expires_at, password_hash, max_accesses, created_by),
            )
            conn.commit()
            logger.info("创建分享链接: %s -> %s", token, file_path)
            return token
        except Exception as e:
            logger.error("创建分享链接失败: %s", e)
            return None

    @staticmethod
    def find_by_token(token):
        """通过 token 查找分享链接"""
        conn = get_connection()
        row = conn.execute("SELECT * FROM share_link WHERE token=?", (token,)).fetchone()
        return ShareLink(row) if row else None

    @staticmethod
    def increment_access(token):
        """增加访问计数"""
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE share_link SET access_count = access_count + 1 WHERE token=?",
                (token,),
            )
            conn.commit()
            return True
        except Exception as e:
            logger.error("更新访问计数失败: %s", e)
            return False

    @staticmethod
    def delete(token):
        """删除分享链接"""
        conn = get_connection()
        try:
            cursor = conn.execute("DELETE FROM share_link WHERE token=?", (token,))
            conn.commit()
            if cursor.rowcount == 0:
                return False
            logger.info("删除分享链接: %s", token)
            return True
        except Exception as e:
            logger.error("删除分享链接失败: %s", e)
            return False

    @staticmethod
    def list_by_user(user_id):
        """列出用户创建的所有分享链接"""
        conn = get_connection()
        rows = conn.execute(
            "SELECT * FROM share_link WHERE created_by=? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [ShareLink(r).to_dict() for r in rows]

    @staticmethod
    def cleanup_expired():
        """清理过期的分享链接"""
        conn = get_connection()
        try:
            now = time.time()
            cursor = conn.execute(
                "DELETE FROM share_link WHERE expires_at IS NOT NULL AND expires_at < ?",
                (now,),
            )
            conn.commit()
            if cursor.rowcount > 0:
                logger.info("清理过期分享链接: %d 个", cursor.rowcount)
            return cursor.rowcount
        except Exception as e:
            logger.error("清理过期分享链接失败: %s", e)
            return 0
