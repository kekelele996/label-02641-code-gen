"""
局域网文件共享工具 - 无头服务模式 (用于 Docker / 服务器部署)
不依赖 tkinter GUI，直接启动 Flask Web 服务
"""
import os
import sys
import logging
import argparse

from config import DEFAULT_PORT, DEFAULT_SHARE_DIR, LOG_DIR, LOG_FORMAT
from database import init_db
from web_server import app as flask_app, set_share_dir

# 日志配置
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


def main():
    parser = argparse.ArgumentParser(description="局域网文件共享工具 - 服务模式")
    parser.add_argument("-p", "--port", type=int, default=int(os.environ.get("PORT", DEFAULT_PORT)),
                        help=f"服务端口 (默认: {DEFAULT_PORT})")
    parser.add_argument("-d", "--dir", type=str, default=os.environ.get("SHARE_DIR", DEFAULT_SHARE_DIR),
                        help=f"共享目录 (默认: {DEFAULT_SHARE_DIR})")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="监听地址 (默认: 0.0.0.0)")
    args = parser.parse_args()

    share_dir = args.dir
    if not os.path.isdir(share_dir):
        os.makedirs(share_dir, exist_ok=True)
        logger.info("创建共享目录: %s", share_dir)

    # 初始化
    init_db()
    set_share_dir(share_dir)

    logger.info("=" * 50)
    logger.info("局域网文件共享工具 - 服务启动")
    logger.info("监听地址: %s:%d", args.host, args.port)
    logger.info("共享目录: %s", share_dir)
    logger.info("默认管理员: admin / admin123")
    logger.info("=" * 50)

    flask_app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
