# 局域网文件共享工具

基于 Python + Flask 的局域网文件共享工具，支持桌面 GUI 管理端和浏览器访问端。

## How to Run

```bash
# 克隆项目后，在根目录执行（使用默认端口 8081/8080）
docker-compose up --build -d

# 自定义端口和共享目录
BACKEND_PORT=9090 FRONTEND_PORT=9091 SHARE_DIR=/path/to/shared docker-compose up --build -d

# 查看服务状态
docker-compose ps

# 停止服务
docker-compose down
```

| 环境变量 | 说明 | 默认值 |
|---------|------|--------|
| `BACKEND_PORT` | 后端 API 端口 | 8080 |
| `FRONTEND_PORT` | 前端访问端口 | 8081 |
| `SHARE_DIR` | 宿主机共享目录挂载路径 | Docker Volume |

启动后访问：
- 用户访问端（Nginx 代理）：`http://<IP>:<FRONTEND_PORT>` （默认 8081）
- 后端 API 直连：`http://<IP>:<BACKEND_PORT>` （默认 8080）

### 本地运行（桌面 GUI 模式）

```bash
cd backend
pip3 install -r requirements.txt
python3 app.py
```

### 本地运行（无头服务模式）

```bash
cd backend
pip3 install -r requirements.txt
python3 server.py --port 8080 --dir ~/shared
```

### 打包为可执行文件

```bash
cd backend
# macOS / Linux
bash build.sh
# Windows
build_windows.bat
```

## Services

| 服务 | 容器名 | 端口映射 | 说明 |
|------|--------|----------|------|
| 后端服务 | fileshare-backend | `BACKEND_PORT`(默认 8080) → 8080 | Flask Web 服务，提供 API 和页面 |
| 前端代理 | fileshare-frontend | `FRONTEND_PORT`(默认 8081) → 80 | Nginx 反向代理，用户浏览器访问入口 |

## 测试账号

| 角色 | 用户名 | 密码 | 备注 |
|------|--------|------|------|
| 管理员 | admin | admin123 | 首次登录需修改密码 |

管理员登录后可在「用户管理」页面创建访问者账号。

## 题目内容

用 python 写一个局域网文件共享工具，功能：可以选择指定文件夹，有开启和结束按钮，可以更改端口，带用户管理，创建访问者账号和密码。访问者需要有账号和密码才能访问，直接在浏览器输入共享者的电脑 IP 和端口就可以下载和上传文件夹里的文件，不限制文件大小，并写好打包脚本。

## 功能特性

- 选择指定文件夹进行共享
- 一键启动/停止服务，自定义端口号
- 用户管理（创建/删除访问者账号）
- 登录认证（密码加密存储，首次登录强制改密）
- 文件上传（不限大小，支持拖拽）、下载（流式传输）
- 文件夹浏览、新建、删除
- 操作日志记录
- 登录速率限制（SQLite 持久化）
- 桌面 GUI 管理端（tkinter）
- Docker 一键部署（支持 ARM / x86）

## 项目结构

```
├── backend/                  # 后端服务
│   ├── app.py               # GUI 管理端入口
│   ├── server.py            # 无头服务模式入口（Docker 用）
│   ├── web_server.py        # Flask Web 服务
│   ├── models.py            # 数据模型
│   ├── database.py          # 数据库管理
│   ├── config.py            # 配置文件
│   ├── requirements.txt     # Python 依赖
│   ├── Dockerfile           # 后端容器构建
│   ├── build.sh             # macOS/Linux 打包脚本
│   ├── build_windows.bat    # Windows 打包脚本
│   ├── templates/           # HTML 模板
│   │   ├── login.html
│   │   ├── files.html
│   │   ├── admin.html
│   │   ├── change_password.html
│   │   └── error.html
│   └── static/              # 静态资源
│       ├── css/common.css
│       └── js/common.js
├── frontend-user/            # 前端 Nginx 代理
│   ├── Dockerfile
│   └── nginx.conf
├── docs/
│   └── project_design.md
├── docker-compose.yml
├── .gitignore
└── README.md
```
