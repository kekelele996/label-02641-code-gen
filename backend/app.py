"""
局域网文件共享工具 - 主程序
管理端 GUI + Web 服务
"""
import os
import sys
import logging
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import socket
import webbrowser

from config import DEFAULT_PORT, DEFAULT_SHARE_DIR, LOG_DIR, LOG_FORMAT
from database import init_db
from web_server import app as flask_app, set_share_dir
from werkzeug.serving import make_server

# ==================== 日志配置 ====================
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "app.log"), encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def get_local_ip():
    """获取本机局域网 IP"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class FileShareApp:
    """主应用 GUI"""

    def __init__(self):
        self.server = None
        self.server_thread = None
        self.is_running = False

        self.root = tk.Tk()
        self.root.title("局域网文件共享工具")
        self.root.geometry("580x480")
        self.root.resizable(False, False)
        self.root.configure(bg="#f5f7fa")

        # 尝试设置图标（跨平台兼容）
        try:
            self.root.iconname("FileShare")
        except Exception:
            pass

        self._build_ui()
        self._init_db()

    def _init_db(self):
        """初始化数据库"""
        try:
            init_db()
            self._log("数据库初始化完成")
        except Exception as e:
            self._log(f"数据库初始化失败: {e}")
            messagebox.showerror("错误", f"数据库初始化失败: {e}")

    def _build_ui(self):
        """构建界面"""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Title.TLabel", font=("system-ui", 16, "bold"), background="#f5f7fa", foreground="#303133")
        style.configure("Info.TLabel", font=("system-ui", 11), background="#f5f7fa", foreground="#606266")
        style.configure("Status.TLabel", font=("system-ui", 11, "bold"), background="#f5f7fa")
        style.configure("Card.TFrame", background="#ffffff", relief="solid", borderwidth=1)
        style.configure("TButton", font=("system-ui", 11), padding=(16, 8))
        style.configure("Start.TButton", font=("system-ui", 12, "bold"))

        main = ttk.Frame(self.root, padding=24, style="TFrame")
        main.pack(fill=tk.BOTH, expand=True)

        # 标题
        ttk.Label(main, text="📁 局域网文件共享工具", style="Title.TLabel").pack(pady=(0, 16))

        # 设置区域
        settings_frame = ttk.LabelFrame(main, text="  服务设置  ", padding=16)
        settings_frame.pack(fill=tk.X, pady=(0, 12))

        # 共享目录
        dir_frame = ttk.Frame(settings_frame)
        dir_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(dir_frame, text="共享目录:", width=10).pack(side=tk.LEFT)
        self.dir_var = tk.StringVar(value=DEFAULT_SHARE_DIR)
        dir_entry = ttk.Entry(dir_frame, textvariable=self.dir_var, width=36)
        dir_entry.pack(side=tk.LEFT, padx=(0, 8), fill=tk.X, expand=True)
        ttk.Button(dir_frame, text="浏览", command=self._browse_dir, width=6).pack(side=tk.RIGHT)

        # 端口
        port_frame = ttk.Frame(settings_frame)
        port_frame.pack(fill=tk.X)
        ttk.Label(port_frame, text="服务端口:", width=10).pack(side=tk.LEFT)
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))
        port_entry = ttk.Entry(port_frame, textvariable=self.port_var, width=10)
        port_entry.pack(side=tk.LEFT)
        self.ip_label = ttk.Label(port_frame, text=f"  本机IP: {get_local_ip()}", style="Info.TLabel")
        self.ip_label.pack(side=tk.LEFT, padx=(16, 0))

        # 控制按钮
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X, pady=(0, 12))

        self.start_btn = ttk.Button(btn_frame, text="▶ 启动服务", command=self._start_server, style="Start.TButton")
        self.start_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_btn = ttk.Button(btn_frame, text="⏹ 停止服务", command=self._stop_server, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.open_btn = ttk.Button(btn_frame, text="🌐 打开浏览器", command=self._open_browser, state=tk.DISABLED)
        self.open_btn.pack(side=tk.LEFT)

        # 状态
        status_frame = ttk.Frame(main)
        status_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(status_frame, text="状态:", style="Info.TLabel").pack(side=tk.LEFT)
        self.status_var = tk.StringVar(value="未启动")
        self.status_label = ttk.Label(status_frame, textvariable=self.status_var, style="Status.TLabel", foreground="#909399")
        self.status_label.pack(side=tk.LEFT, padx=(4, 0))

        # 访问地址
        self.url_var = tk.StringVar(value="")
        self.url_label = ttk.Label(main, textvariable=self.url_var, style="Info.TLabel", foreground="#409eff")
        self.url_label.pack(fill=tk.X, pady=(0, 8))

        # 日志
        log_frame = ttk.LabelFrame(main, text="  运行日志  ", padding=8)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_frame, height=8, font=("Courier", 10), bg="#fafafa", fg="#606266",
                                relief=tk.FLAT, wrap=tk.WORD, state=tk.DISABLED)
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 底部信息
        ttk.Label(main, text="默认管理员: admin / admin123（首次登录需修改密码）", style="Info.TLabel", foreground="#c0c4cc").pack(pady=(8, 0))

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _browse_dir(self):
        d = filedialog.askdirectory(initialdir=self.dir_var.get())
        if d:
            self.dir_var.set(d)

    def _log(self, msg):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _start_server(self):
        share_dir = self.dir_var.get().strip()
        if not share_dir or not os.path.isdir(share_dir):
            messagebox.showwarning("提示", "请选择有效的共享目录")
            return

        try:
            port = int(self.port_var.get().strip())
            if port < 1 or port > 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("提示", "请输入有效的端口号 (1-65535)")
            return

        set_share_dir(share_dir)
        local_ip = get_local_ip()

        try:
            self.server = make_server("0.0.0.0", port, flask_app, threaded=True)
            self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.server_thread.start()
            self.is_running = True

            self.start_btn.configure(state=tk.DISABLED)
            self.stop_btn.configure(state=tk.NORMAL)
            self.open_btn.configure(state=tk.NORMAL)
            self.status_var.set("运行中")
            self.status_label.configure(foreground="#67c23a")
            self.url_var.set(f"🔗 访问地址: http://{local_ip}:{port}")

            self._log(f"服务已启动 - http://{local_ip}:{port}")
            self._log(f"共享目录: {share_dir}")
            logger.info("服务启动: %s:%d -> %s", local_ip, port, share_dir)

        except OSError as e:
            if "Address already in use" in str(e) or "address already in use" in str(e).lower():
                messagebox.showerror("错误", f"端口 {port} 已被占用，请更换端口")
            else:
                messagebox.showerror("错误", f"启动失败: {e}")
            self._log(f"启动失败: {e}")
            logger.error("启动失败: %s", e)

    def _stop_server(self):
        try:
            if self.server:
                self.server.shutdown()
        except Exception as e:
            logger.error("停止服务时出错: %s", e)
        finally:
            self.server = None
            self.server_thread = None
            self.is_running = False

            self.start_btn.configure(state=tk.NORMAL)
            self.stop_btn.configure(state=tk.DISABLED)
            self.open_btn.configure(state=tk.DISABLED)
            self.status_var.set("已停止")
            self.status_label.configure(foreground="#f56c6c")
            self.url_var.set("")

            self._log("服务已停止")
            logger.info("服务已停止")

    def _open_browser(self):
        port = self.port_var.get().strip()
        webbrowser.open(f"http://{get_local_ip()}:{port}")

    def _on_close(self):
        if self.is_running:
            if messagebox.askyesno("确认", "服务正在运行，确定退出吗？"):
                self._stop_server()
                self.root.destroy()
        else:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    app = FileShareApp()
    app.run()


if __name__ == "__main__":
    main()
