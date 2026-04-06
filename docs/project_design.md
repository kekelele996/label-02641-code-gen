# 局域网文件共享工具 - 项目设计文档

## 1. 系统架构

```mermaid
flowchart TD
    A[管理端 - Desktop GUI] -->|启动/停止服务| B[Flask Web Server]
    A -->|用户管理| C[SQLite Database]
    B -->|认证校验| C
    D[访问端 - Browser] -->|HTTP Request| B
    B -->|文件读写| E[共享文件夹]
    D -->|登录认证| B
    D -->|上传/下载| B
```

## 2. ER 图

```mermaid
erDiagram
    USER {
        int id PK
        string username UK
        string password_hash
        int is_admin
        string created_at
        string updated_at
    }
    ACCESS_LOG {
        int id PK
        int user_id FK
        string action
        string file_path
        string ip_address
        string created_at
    }
    USER ||--o{ ACCESS_LOG : "produces"
```

## 3. 功能模块

| 模块 | 描述 |
|------|------|
| GUI 管理端 | 选择共享文件夹、设置端口、启停服务、用户管理 |
| Web 服务端 | Flask 提供文件浏览/上传/下载 API |
| 用户认证 | 基于 Session 的登录认证，密码 PBKDF2-SHA256 加密 |
| 文件管理 | 浏览目录、上传文件、下载文件（不限大小） |
| 访问日志 | 记录用户的上传/下载操作 |

## 4. API 清单

| Method | Path | Description |
|--------|------|-------------|
| POST | /api/login | 用户登录 |
| POST | /api/logout | 用户登出 |
| GET | /api/files | 浏览文件列表 |
| GET | /api/files/download | 下载文件 |
| POST | /api/files/upload | 上传文件 |
| DELETE | /api/files/delete | 删除文件 |
| POST | /api/files/mkdir | 创建文件夹 |

## 5. UI/UX 规范

- 设计语言: 借鉴 Dropbox / Google Drive / Notion 等顶级平台
- 主色调: `#2563eb` (Tailwind Blue-600)
- 背景色: `#f9fafb` (Gray-50)
- 卡片圆角: `12px`
- 字体: `-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', sans-serif`
- 间距基准: `8px / 16px / 24px`
- 图标: Feather Icons (SVG inline)
- 动效: 150ms ease 微交互
- 组件风格: 扁平化 + 微阴影 + 圆角胶囊标签

## 6. 技术栈

- 管理端 GUI: Python + tkinter
- Web 服务: Flask + Flask-Login
- 数据库: SQLite3
- 密码加密: PBKDF2-SHA256 (via werkzeug)
- 前端页面: 内嵌 HTML/CSS/JS (Jinja2 模板)
- 打包: PyInstaller
