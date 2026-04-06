"""Flask Web 服务 - 提供文件共享的 Web 界面和 API"""
import os
import time
import logging
import mimetypes
import shutil
from functools import wraps
from flask import (
    Flask,
    request,
    jsonify,
    send_file,
    redirect,
    url_for,
    render_template,
    session,
    flash,
    Response,
)
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user,
)
import re as _re
import unicodedata as _ud
from urllib.parse import quote as _url_quote
from models import User, AccessLog, LoginAttempt, ShareLink
from database import close_connection
from config import SECRET_KEY, MAX_NAME_LENGTH, LOGIN_RATE_LIMIT


def _safe_filename(filename: str) -> str:
    """类似 secure_filename，但保留 Unicode（中文等）字符。

    处理逻辑：
    1. NFKC 标准化
    2. 将路径分隔符转为 ``/``，仅取最后一段（basename）
    3. 去除控制字符与 \\0
    4. 将连续空白替换为单个下划线
    5. 过滤掉仅由点组成的名称（如 ``.`` / ``..``）
    """
    filename = _ud.normalize("NFKC", filename)
    for sep in (os.sep, os.altsep):
        if sep:
            filename = filename.replace(sep, "/")
    filename = filename.rsplit("/", 1)[-1]
    filename = _re.sub(r"[\x00-\x1f\x7f]", "", filename)
    filename = _re.sub(r"\s+", "_", filename).strip("._")
    if _re.fullmatch(r"\.+", filename):
        return ""
    return filename

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = None  # 不限制上传大小

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login_page"


@app.teardown_appcontext
def shutdown_session(exception=None):
    """请求结束后关闭线程级数据库连接"""
    close_connection()

# 全局共享目录变量
SHARE_DIR = ""

# ==================== 登录速率限制（SQLite 持久化） ====================
_cleanup_counter = 0


def _check_rate_limit(ip):
    """检查登录速率，返回 True 表示允许，False 表示被限制"""
    global _cleanup_counter
    # 每 50 次检查清理一次过期记录
    _cleanup_counter += 1
    if _cleanup_counter >= 50:
        _cleanup_counter = 0
        LoginAttempt.cleanup()
    count = LoginAttempt.count_recent(ip, window=60)
    if count >= LOGIN_RATE_LIMIT:
        return False
    LoginAttempt.record(ip)
    return True


def set_share_dir(path):
    global SHARE_DIR
    SHARE_DIR = path


def get_share_dir():
    return SHARE_DIR


@login_manager.user_loader
def load_user(user_id):
    return User.find_by_id(int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith("/api/"):
        return jsonify({"error": "请先登录"}), 401
    return redirect(url_for("login_page"))


def admin_required(f):
    """管理员权限装饰器"""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            return jsonify({"error": "需要管理员权限"}), 403
        return f(*args, **kwargs)
    return decorated


def safe_path(relative_path):
    """安全路径校验，防止目录穿越"""
    if not relative_path:
        return SHARE_DIR
    # 直接用 realpath 解析所有符号链接和 .. 得到绝对路径
    share_abs = os.path.realpath(SHARE_DIR)
    full = os.path.realpath(os.path.join(share_abs, relative_path))
    # 必须在共享目录内（加 os.sep 防止 /share_dir_extra 匹配 /share_dir）
    if full != share_abs and not full.startswith(share_abs + os.sep):
        return None
    return full


# ==================== 强制修改默认密码 ====================

_CHANGE_PW_WHITELIST = {"/change-password", "/api/change-password", "/api/logout", "/login", "/api/login"}


@app.before_request
def force_password_change():
    """首次使用默认密码登录后，强制跳转修改密码页"""
    if not current_user.is_authenticated:
        return
    if request.path.startswith("/static"):
        return
    if request.path in _CHANGE_PW_WHITELIST:
        return
    if not current_user.password_changed:
        if request.path.startswith("/api/"):
            return jsonify({"error": "请先修改默认密码", "redirect": "/change-password"}), 403
        return redirect("/change-password")


@app.route("/change-password")
@login_required
def change_password_page():
    return render_template("change_password.html", username=current_user.username)


@app.route("/api/change-password", methods=["POST"])
@login_required
def api_change_password():
    data = request.get_json(silent=True) or {}
    old_password = (data.get("old_password") or "")[:128]
    new_password = (data.get("new_password") or "")[:128]
    if not old_password or not new_password:
        return jsonify({"error": "请填写完整"}), 400
    if len(new_password) < 6:
        return jsonify({"error": "新密码至少6个字符"}), 400
    if old_password == new_password:
        return jsonify({"error": "新密码不能与旧密码相同"}), 400
    # 验证旧密码
    user = User.verify_password(current_user.username, old_password)
    if not user:
        return jsonify({"error": "旧密码错误"}), 401
    if User.update_password(current_user.id, new_password):
        AccessLog.add(current_user.id, current_user.username, "修改密码", ip_address=request.remote_addr)
        return jsonify({"message": "密码修改成功"})
    return jsonify({"error": "修改失败"}), 500


# ==================== 全局异常处理 ====================

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "资源不存在"}), 404
    return render_template("error.html", code=404, message="页面不存在"), 404


@app.errorhandler(500)
def server_error(e):
    logger.error("服务器内部错误: %s", e)
    if request.path.startswith("/api/"):
        return jsonify({"error": "服务器内部错误"}), 500
    return render_template("error.html", code=500, message="服务器内部错误"), 500


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": "文件过大"}), 413


# ==================== 页面路由 ====================

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("files_page"))
    return redirect(url_for("login_page"))


@app.route("/login")
def login_page():
    return render_template("login.html")


@app.route("/files")
@app.route("/files/")
@login_required
def files_page():
    if current_user.is_admin:
        return render_template("admin.html", username=current_user.username)
    return render_template("files.html", username=current_user.username)


# ==================== 认证 API ====================

@app.route("/api/login", methods=["POST"])
def api_login():
    # 速率限制
    client_ip = request.remote_addr
    if not _check_rate_limit(client_ip):
        return jsonify({"error": "登录尝试过于频繁，请稍后再试"}), 429

    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()[:64]
    password = (data.get("password") or "")[:128]
    if not username or not password:
        return jsonify({"error": "用户名和密码不能为空"}), 400
    user = User.verify_password(username, password)
    if not user:
        logger.warning("登录失败: %s from %s", username, client_ip)
        return jsonify({"error": "用户名或密码错误"}), 401
    login_user(user, remember=True)
    AccessLog.add(user.id, user.username, "登录", ip_address=client_ip)
    logger.info("用户登录: %s from %s", username, client_ip)
    return jsonify({"message": "登录成功", "user": user.to_dict()})


@app.route("/api/logout", methods=["POST"])
@login_required
def api_logout():
    AccessLog.add(current_user.id, current_user.username, "登出", ip_address=request.remote_addr)
    logout_user()
    return jsonify({"message": "已登出"})


# ==================== 文件 API ====================

@app.route("/api/files", methods=["GET"])
@login_required
def api_list_files():
    rel_path = request.args.get("path", "")
    full_path = safe_path(rel_path)
    if full_path is None:
        return jsonify({"error": "非法路径"}), 400
    if not os.path.exists(full_path):
        return jsonify({"error": "路径不存在"}), 404
    if not os.path.isdir(full_path):
        return jsonify({"error": "不是目录"}), 400

    items = []
    try:
        for name in sorted(os.listdir(full_path)):
            if name.startswith("."):
                continue
            item_path = os.path.join(full_path, name)
            try:
                stat = os.stat(item_path)
                items.append({
                    "name": name,
                    "is_dir": os.path.isdir(item_path),
                    "size": stat.st_size if os.path.isfile(item_path) else 0,
                    "modified": int(stat.st_mtime),
                })
            except OSError:
                continue
    except PermissionError:
        return jsonify({"error": "没有权限访问此目录"}), 403

    return jsonify({"path": rel_path, "items": items})


@app.route("/api/files/download", methods=["GET"])
@login_required
def api_download():
    rel_path = request.args.get("path", "")
    if not rel_path:
        return jsonify({"error": "缺少文件路径"}), 400
    full_path = safe_path(rel_path)
    if full_path is None:
        return jsonify({"error": "非法路径"}), 400
    if not os.path.isfile(full_path):
        return jsonify({"error": "文件不存在"}), 404

    AccessLog.add(
        current_user.id, current_user.username, "下载",
        file_path=rel_path, ip_address=request.remote_addr,
    )
    logger.info("文件下载: %s by %s", rel_path, current_user.username)

    # 流式发送，支持大文件
    mime_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"
    filename = os.path.basename(full_path)

    def generate():
        with open(full_path, "rb") as f:
            while True:
                chunk = f.read(8192)
                if not chunk:
                    break
                yield chunk

    response = Response(generate(), mimetype=mime_type)
    # RFC 5987: filename* 支持 UTF-8 编码的文件名（中文等）
    ascii_name = filename.encode("ascii", "replace").decode()
    utf8_name = _url_quote(filename, safe="")
    response.headers["Content-Disposition"] = (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{utf8_name}"
    )
    file_size = os.path.getsize(full_path)
    response.headers["Content-Length"] = str(file_size)
    return response


@app.route("/api/files/upload", methods=["POST"])
@login_required
def api_upload():
    rel_path = request.form.get("path", "")
    full_path = safe_path(rel_path)
    if full_path is None:
        return jsonify({"error": "非法路径"}), 400
    if not os.path.isdir(full_path):
        return jsonify({"error": "目标目录不存在"}), 400

    files = request.files.getlist("files")
    if not files:
        return jsonify({"error": "没有选择文件"}), 400

    uploaded = []
    for f in files:
        if not f.filename:
            continue
        filename = _safe_filename(f.filename)
        if not filename:
            continue
        if len(filename) > MAX_NAME_LENGTH:
            filename = filename[:MAX_NAME_LENGTH]
        dest = os.path.join(full_path, filename)
        # 如果文件已存在，添加序号
        base, ext = os.path.splitext(filename)
        counter = 1
        while os.path.exists(dest):
            dest = os.path.join(full_path, f"{base}_{counter}{ext}")
            counter += 1
        f.save(dest)
        uploaded.append(os.path.basename(dest))
        AccessLog.add(
            current_user.id, current_user.username, "上传",
            file_path=os.path.join(rel_path, os.path.basename(dest)),
            ip_address=request.remote_addr,
        )
        logger.info("文件上传: %s by %s", filename, current_user.username)

    return jsonify({"message": f"成功上传 {len(uploaded)} 个文件", "files": uploaded})


@app.route("/api/files/delete", methods=["DELETE"])
@login_required
def api_delete():
    data = request.get_json(silent=True) or {}
    rel_path = data.get("path", "")
    if not rel_path:
        return jsonify({"error": "缺少路径"}), 400
    full_path = safe_path(rel_path)
    if full_path is None:
        return jsonify({"error": "非法路径"}), 400
    if not os.path.exists(full_path):
        return jsonify({"error": "文件不存在"}), 404
    # 不允许删除共享根目录
    if os.path.abspath(full_path) == os.path.abspath(SHARE_DIR):
        return jsonify({"error": "不能删除根目录"}), 400

    try:
        if os.path.isdir(full_path):
            shutil.rmtree(full_path)
        else:
            os.remove(full_path)
        AccessLog.add(
            current_user.id, current_user.username, "删除",
            file_path=rel_path, ip_address=request.remote_addr,
        )
        logger.info("文件删除: %s by %s", rel_path, current_user.username)
        return jsonify({"message": "删除成功"})
    except Exception as e:
        logger.error("删除失败: %s", e)
        return jsonify({"error": f"删除失败: {str(e)}"}), 500


@app.route("/api/files/mkdir", methods=["POST"])
@login_required
def api_mkdir():
    data = request.get_json(silent=True) or {}
    rel_path = data.get("path", "")
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "文件夹名不能为空"}), 400
    if len(name) > MAX_NAME_LENGTH:
        return jsonify({"error": f"文件夹名不能超过 {MAX_NAME_LENGTH} 个字符"}), 400
    name = _safe_filename(name)
    if not name:
        return jsonify({"error": "文件夹名不合法"}), 400

    parent = safe_path(rel_path)
    if parent is None:
        return jsonify({"error": "非法路径"}), 400
    new_dir = os.path.join(parent, name)
    if os.path.exists(new_dir):
        return jsonify({"error": "文件夹已存在"}), 400
    try:
        os.makedirs(new_dir)
        AccessLog.add(
            current_user.id, current_user.username, "创建文件夹",
            file_path=os.path.join(rel_path, name), ip_address=request.remote_addr,
        )
        return jsonify({"message": "创建成功"})
    except Exception as e:
        return jsonify({"error": f"创建失败: {str(e)}"}), 500


# ==================== 用户管理 API (仅管理员) ====================

@app.route("/api/users", methods=["GET"])
@login_required
@admin_required
def api_list_users():
    return jsonify({"users": User.list_all()})


@app.route("/api/users", methods=["POST"])
@login_required
@admin_required
def api_create_user():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    is_admin = bool(data.get("is_admin", False))
    if not username or len(username) < 2:
        return jsonify({"error": "用户名至少2个字符"}), 400
    if len(username) > 32:
        return jsonify({"error": "用户名不能超过32个字符"}), 400
    if not password or len(password) < 6:
        return jsonify({"error": "密码至少6个字符"}), 400
    if len(password) > 128:
        return jsonify({"error": "密码不能超过128个字符"}), 400
    if User.find_by_username(username):
        return jsonify({"error": "用户名已存在"}), 400
    if User.create(username, password, is_admin):
        AccessLog.add(
            current_user.id, current_user.username, "创建用户",
            file_path=username, ip_address=request.remote_addr,
        )
        return jsonify({"message": f"用户 {username} 创建成功"})
    return jsonify({"error": "创建失败"}), 500


@app.route("/api/users/<int:user_id>", methods=["PUT"])
@login_required
@admin_required
def api_update_user(user_id):
    data = request.get_json(silent=True) or {}
    password = data.get("password") or ""
    if not password or len(password) < 6:
        return jsonify({"error": "密码至少6个字符"}), 400
    target = User.find_by_id(user_id)
    if not target:
        return jsonify({"error": "用户不存在"}), 404
    if User.update_password(user_id, password):
        return jsonify({"message": "密码更新成功"})
    return jsonify({"error": "更新失败"}), 500


@app.route("/api/users/<int:user_id>", methods=["DELETE"])
@login_required
@admin_required
def api_delete_user(user_id):
    target = User.find_by_id(user_id)
    if not target:
        return jsonify({"error": "用户不存在"}), 404
    if target.is_admin:
        return jsonify({"error": "不能删除管理员账号"}), 400
    if User.delete(user_id):
        AccessLog.add(
            current_user.id, current_user.username, "删除用户",
            file_path=target.username, ip_address=request.remote_addr,
        )
        return jsonify({"message": "删除成功"})
    return jsonify({"error": "删除失败"}), 500


@app.route("/api/logs", methods=["GET"])
@login_required
@admin_required
def api_logs():
    return jsonify({"logs": AccessLog.list_recent(200)})


# ==================== 分享链接 API ====================

@app.route("/api/share/create", methods=["POST"])
@login_required
def api_create_share():
    """创建分享链接"""
    data = request.get_json(silent=True) or {}
    path = data.get("path", "")
    duration = data.get("duration", "permanent")
    password = data.get("password")
    if password:
        password = password.strip()
        if not password:
            password = None

    if not path:
        return jsonify({"error": "缺少文件路径"}), 400

    full_path = safe_path(path)
    if full_path is None:
        return jsonify({"error": "非法路径"}), 400
    if not os.path.exists(full_path):
        return jsonify({"error": "路径不存在"}), 404

    is_dir = os.path.isdir(full_path)

    if duration not in ShareLink.DURATION_OPTIONS:
        return jsonify({"error": "无效的有效期选项"}), 400

    token = ShareLink.create(
        file_path=path,
        is_dir=is_dir,
        duration=duration,
        password=password,
        created_by=current_user.id,
    )

    if token:
        AccessLog.add(
            current_user.id, current_user.username, "创建分享",
            file_path=path, ip_address=request.remote_addr,
        )
        logger.info("分享链接创建: %s -> %s by %s", token, path, current_user.username)
        return jsonify({
            "message": "分享链接创建成功",
            "token": token,
            "url": f"/share/{token}",
        })
    return jsonify({"error": "创建分享链接失败"}), 500


@app.route("/api/share/<token>", methods=["GET"])
def api_get_share(token):
    """获取分享链接信息（用于验证密码前）"""
    share = ShareLink.find_by_token(token)
    if not share:
        return jsonify({"error": "分享链接不存在"}), 404
    if share.is_expired():
        return jsonify({"error": "分享链接已过期"}), 410

    return jsonify({
        "token": share.token,
        "file_path": share.file_path,
        "is_dir": share.is_dir,
        "has_password": share.password_hash is not None,
        "expires_at": share.expires_at,
    })


@app.route("/api/share/<token>/access", methods=["POST"])
def api_access_share(token):
    """访问分享链接（验证密码后获取文件列表或下载）"""
    share = ShareLink.find_by_token(token)
    if not share:
        return jsonify({"error": "分享链接不存在"}), 404
    if share.is_expired():
        return jsonify({"error": "分享链接已过期"}), 410

    data = request.get_json(silent=True) or {}
    password = data.get("password", "")

    if not share.check_password(password):
        return jsonify({"error": "密码错误"}), 401

    full_path = safe_path(share.file_path)
    if full_path is None or not os.path.exists(full_path):
        return jsonify({"error": "分享的文件已不存在"}), 404

    ShareLink.increment_access(token)

    if share.is_dir:
        sub_path = data.get("sub_path", "")
        if sub_path:
            sub_full = os.path.join(full_path, sub_path)
            sub_full = os.path.normpath(sub_full)
            share_abs = os.path.realpath(full_path)
            if not sub_full.startswith(share_abs + os.sep) and sub_full != share_abs:
                return jsonify({"error": "非法路径"}), 400
            full_path = sub_full

        if os.path.isfile(full_path):
            return _serve_shared_file(full_path, share.token)

        items = []
        try:
            for name in sorted(os.listdir(full_path)):
                if name.startswith("."):
                    continue
                item_path = os.path.join(full_path, name)
                try:
                    stat = os.stat(item_path)
                    items.append({
                        "name": name,
                        "is_dir": os.path.isdir(item_path),
                        "size": stat.st_size if os.path.isfile(item_path) else 0,
                        "modified": int(stat.st_mtime),
                    })
                except OSError:
                    continue
        except PermissionError:
            return jsonify({"error": "没有权限访问此目录"}), 403

        return jsonify({
            "is_dir": True,
            "path": sub_path,
            "items": items,
            "share_path": share.file_path,
        })
    else:
        return _serve_shared_file(full_path, share.token)


def _serve_shared_file(full_path, token):
    """服务分享的文件下载"""
    if not os.path.isfile(full_path):
        return jsonify({"error": "不是文件"}), 400

    logger.info("分享文件下载: %s (token=%s)", full_path, token)

    mime_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"
    filename = os.path.basename(full_path)

    def generate():
        with open(full_path, "rb") as f:
            while True:
                chunk = f.read(8192)
                if not chunk:
                    break
                yield chunk

    response = Response(generate(), mimetype=mime_type)
    ascii_name = filename.encode("ascii", "replace").decode()
    utf8_name = _url_quote(filename, safe="")
    response.headers["Content-Disposition"] = (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{utf8_name}"
    )
    file_size = os.path.getsize(full_path)
    response.headers["Content-Length"] = str(file_size)
    return response


@app.route("/api/share/<token>/delete", methods=["DELETE"])
@login_required
def api_delete_share(token):
    """删除分享链接（仅创建者可删除）"""
    share = ShareLink.find_by_token(token)
    if not share:
        return jsonify({"error": "分享链接不存在"}), 404

    if share.created_by != current_user.id and not current_user.is_admin:
        return jsonify({"error": "无权限删除此分享链接"}), 403

    if ShareLink.delete(token):
        AccessLog.add(
            current_user.id, current_user.username, "删除分享",
            file_path=share.file_path, ip_address=request.remote_addr,
        )
        return jsonify({"message": "分享链接已删除"})
    return jsonify({"error": "删除失败"}), 500


@app.route("/api/shares", methods=["GET"])
@login_required
def api_list_shares():
    """列出当前用户的所有分享链接"""
    shares = ShareLink.list_by_user(current_user.id)
    return jsonify({"shares": shares})


# ==================== 分享链接页面路由 ====================

@app.route("/share/<token>")
def share_page(token):
    """分享链接访问页面"""
    share = ShareLink.find_by_token(token)
    if not share:
        return render_template("error.html", code=404, message="分享链接不存在"), 404
    if share.is_expired():
        return render_template("error.html", code=410, message="分享链接已过期"), 410

    return render_template(
        "share.html",
        token=token,
        has_password=share.password_hash is not None,
        is_dir=share.is_dir,
        file_name=os.path.basename(share.file_path),
    )
