# ---- 构建阶段：安装 Python 依赖 ----
FROM python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- 运行阶段 ----
FROM python:3.11-slim

WORKDIR /app

# 从构建阶段复制已安装的依赖
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages

# 复制应用代码
COPY config.py database.py models.py web_server.py server.py ./
COPY templates/ ./templates/
COPY static/ ./static/

# 创建数据目录和共享目录
RUN mkdir -p /app/data/logs /shared

ENV PORT=8080
ENV SHARE_DIR=/shared
ENV PYTHONUNBUFFERED=1

CMD ["python", "server.py"]
