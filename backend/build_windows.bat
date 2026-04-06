@echo off
REM 打包脚本 (Windows) - 使用 PyInstaller 将应用打包为可执行文件
REM 用法: build_windows.bat

echo =========================================
echo   局域网文件共享工具 - 打包脚本 (Windows)
echo =========================================

REM 安装依赖
echo 📦 安装依赖...
pip install -r requirements.txt
pip install pyinstaller

REM 清理旧的构建
echo 🧹 清理旧构建...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

REM 打包
echo 🔨 开始打包...
pyinstaller ^
    --name "FileShare" ^
    --onefile ^
    --windowed ^
    --add-data "templates;templates" ^
    --add-data "static;static" ^
    --hidden-import werkzeug.serving ^
    --hidden-import flask_login ^
    app.py

echo.
echo =========================================
echo   ✅ 打包完成！
echo   可执行文件: dist\FileShare.exe
echo =========================================
pause
