# Docker 打包问题记录

## 2026-06-11: OpenCV 缺少 libGL.so.1

### 现象

镜像构建完成后容器无法启动，`uvicorn` 导入 `main.py` 时一路加载到 `routejs.py -> import cv2`，随后报错：

```text
ImportError: libGL.so.1: cannot open shared object file: No such file or directory
```

### 根因

基础镜像使用 `python:3.10-slim`，默认不包含 OpenCV 运行期需要的系统动态库。

虽然 Dockerfile 里安装过 `opencv-python-headless`，但当前项目通过 `paddleocr[all]` / `paddlex` 依赖链实际安装了 `opencv-contrib-python`，它在 Linux 容器里仍会加载 `libGL.so.1`。

### 已修复

`Dockerfile` 的 apt 依赖中增加：

```dockerfile
libgl1
```

同时将不必要的开发包：

```dockerfile
libxrender-dev
```

替换为运行期库：

```dockerfile
libxrender1
```

### 验证方式

```powershell
docker compose build --progress=plain
docker compose run --rm --no-deps write-board python -c "import cv2; print('cv2 ok', cv2.__version__)"
docker compose run --rm --no-deps write-board python -c "import main; print('main import ok')"
docker compose up -d
docker compose logs -f
```

已验证：

- `cv2` 可以正常导入。
- `main` 可以正常导入。
- 容器启动完成，日志出现 `Application startup complete`。
- `http://localhost:8000/` 返回 `200`。

### 后续优化方向

- 缩小镜像体积：评估是否真的需要 `paddleocr[all]`，当前 extra 会带入较多 LLM / LangChain / Office 文档相关依赖。
- 优化构建缓存：考虑使用 `uv.lock` 或 requirements 文件固定依赖，减少镜像和本地依赖漂移。
- 优化启动速度：OCR 模型预加载会阻塞 FastAPI startup，可以考虑懒加载或后台 warmup。
- 内置模型缓存：已改为在镜像构建阶段预置 PaddleOCR/PaddleX 模型，默认 compose 不再挂载 `/root/.paddlex`，避免空 volume 覆盖镜像内置模型。

## 2026-06-11: 镜像内置 PaddleOCR 模型

### 目标

发布镜像后，其他人 `docker pull` / `docker run` 即可启动服务，不需要首次运行时再下载 OCR 模型。

### 已调整

`Dockerfile` 增加构建期模型预加载：

```dockerfile
RUN python -c "from paddleocr import PaddleOCR; PaddleOCR(lang='ch', use_textline_orientation=False, use_doc_orientation_classify=False, use_doc_unwarping=False, device='cpu')"
```

并设置：

```dockerfile
PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True
```

减少启动时 PaddleX 模型源连通性检查等待。

`docker-compose.yml` 移除了 `/root/.paddleocr` 和 `/root/.paddlex` 的默认 volume 挂载。原因是：如果镜像里已经内置模型，空 volume 会覆盖镜像里的模型目录，反而导致容器首次启动重新下载。

### 影响

- 优点：发布出去的镜像启动更顺滑，用户不依赖首次运行时的模型下载网络。
- 代价：镜像体积会变大；构建阶段会变慢。
- 注意：如果后续确实要支持本地模型热更新，可以额外提供 override compose 文件，而不是默认挂载空模型目录。
