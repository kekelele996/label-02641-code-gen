#!/bin/bash
# 打包脚本 - 使用 PyInstaller 将应用打包为可执行文件
# 用法: bash build.sh

set -e

echo "========================================="
echo "  局域网文件共享工具 - 打包脚本"
echo "========================================="

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "❌ 未找到 python3，请先安装 Python 3.8+"
    exit 1
fi

# 安装依赖
echo "📦 安装依赖..."
pip3 install -r requirements.txt
pip3 install pyinstaller

# 清理旧的构建
echo "🧹 清理旧构建..."
rm -rf build dist *.spec

# 打包
echo "🔨 开始打包..."
pyinstaller \
    --name "FileShare" \
    --onefile \
    --windowed \
    --add-data "templates:templates" \
    --add-data "static:static" \
    --hidden-import werkzeug.serving \
    --hidden-import flask_login \
    app.py

echo ""
echo "========================================="
echo "  ✅ 打包完成！"
echo "  可执行文件: dist/FileShare"
echo "========================================="
