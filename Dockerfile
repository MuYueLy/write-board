# =============================================================
# Dockerfile — write-board-js (PaddleOCR 手写识别服务)
# =============================================================
# 构建方式（在项目根目录执行）：
#   docker build -t write-board-js .
#
# 启动方式（推荐用 docker-compose）：
#   docker run -d -p 8000:8000 --name write-board write-board-js
#
# 浏览器访问 http://localhost:8000
# =============================================================

FROM python:3.10-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True

# ---- 系统依赖 ----
# PaddlePaddle / OpenCV / Pillow 在 Linux 上需要这些底层库
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    wget \
    && rm -rf /var/lib/apt/lists/*

# ---- Python 依赖 ----
# 注意：PaddlePaddle + PaddleOCR 体积较大（~3GB），首次构建较慢
# 这里分层安装：先装 paddle 系，再装其他，利用 Docker 缓存加速迭代
RUN pip install --no-cache-dir \
    paddlepaddle==3.2.0 \
    "paddleocr[all]>=3.6.0" \
    "fastapi>=0.136.3" \
    "uvicorn[standard]>=0.49.0"

# ---- 内置 OCR 模型 ----
# 构建阶段预加载模型，发布镜像后用户首次启动无需再下载 PaddleOCR 模型。
RUN python -c "from paddleocr import PaddleOCR; PaddleOCR(lang='ch', use_textline_orientation=False, use_doc_orientation_classify=False, use_doc_unwarping=False, device='cpu')"

# ---- 项目代码 ----
COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
